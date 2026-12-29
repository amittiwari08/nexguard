import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import { LiveView } from "@/app/live/view";
import { failure, fakeApi, recorded, verdict } from "./fake-api";

const info = { available: true, source: "Synthetic test recording", flows: 6 };
const firstStep = {
  judged: [
    { flow: recorded(0, "DoS"), prediction: verdict("DoS") },
    { flow: recorded(1, "Fuzzers"), prediction: verdict(null) },
    { flow: recorded(2, null), prediction: verdict("Exploits") },
    { flow: recorded(3, null), prediction: verdict(null) },
  ],
  next_start: 4,
  stored: true,
};
const lastStep = {
  judged: [{ flow: recorded(4, "Generic"), prediction: verdict("Generic") }],
  next_start: null,
  stored: true,
};

const wait = (ms = 0) => act(() => vi.advanceTimersByTimeAsync(ms));
const click = (name: string) =>
  fireEvent.click(screen.getByRole("button", { name }));
const stat = (label: string) =>
  screen.getByText(label).nextElementSibling?.textContent;
const steps = (calls: string[]) => calls.filter((call) => call.startsWith("POST"));

beforeEach(() => {
  vi.useFakeTimers();
});

test("verdicts are tallied against the true labels until the recording ends", async () => {
  const calls = fakeApi({
    "GET /replay": info,
    "POST /replay/step": (url: URL) =>
      url.searchParams.get("start") === "0" ? firstStep : lastStep,
  });
  render(<LiveView />);
  await wait();
  click("Start replay");
  await wait();
  expect(stat("Flows judged")).toBe("4");
  expect(stat("Attacks caught")).toBe("1 of 2");
  expect(stat("Attacks missed")).toBe("1");
  expect(stat("False alarms")).toBe("1");

  await wait(1500);
  expect(stat("Attacks caught")).toBe("2 of 3");
  expect(screen.getByText(/recording is finished/)).toBeTruthy();
  await wait(10_000);
  expect(steps(calls)).toEqual([
    "POST /replay/step?start=0&count=25",
    "POST /replay/step?start=4&count=25",
  ]);
});

test("pausing during a step keeps its result and never repeats it", async () => {
  let answer: (body: unknown) => void = () => {};
  const calls = fakeApi({
    "GET /replay": info,
    "POST /replay/step": (url: URL) =>
      url.searchParams.get("start") === "0"
        ? new Promise((resolve) => (answer = resolve))
        : lastStep,
  });
  render(<LiveView />);
  await wait();
  click("Start replay");
  await wait();
  click("Pause");
  click("Start replay");
  await wait(5000);
  expect(steps(calls)).toHaveLength(1);

  click("Pause");
  answer(firstStep);
  await wait(5000);
  expect(stat("Flows judged")).toBe("4");
  expect(steps(calls)).toHaveLength(1);

  click("Continue");
  await wait(1500);
  expect(steps(calls)[1]).toContain("start=4");
});

test("alerts can be shown alone", async () => {
  fakeApi({ "GET /replay": info, "POST /replay/step": firstStep });
  render(<LiveView />);
  await wait();
  click("Start replay");
  await wait();
  click("Pause");
  const rows = () => within(screen.getByRole("table")).getAllByRole("row").length - 1;
  expect(rows()).toBe(4);
  fireEvent.click(screen.getByLabelText("Alerts only"));
  expect(rows()).toBe(2);
});

test("an error stops the replay, and unsaved verdicts are reported", async () => {
  const calls = fakeApi({
    "GET /replay": info,
    "POST /replay/step": (url: URL) =>
      url.searchParams.get("start") === "0"
        ? { ...firstStep, stored: false }
        : failure(503, "The detector is not loaded."),
  });
  render(<LiveView />);
  await wait();
  click("Start replay");
  await wait();
  expect(screen.getByText(/could not be saved/)).toBeTruthy();
  await wait(1500);
  expect(screen.getByRole("alert").textContent).toBe("The detector is not loaded.");
  await wait(10_000);
  expect(steps(calls)).toHaveLength(2);
});

test("without a recording the replay cannot start", async () => {
  fakeApi({ "GET /replay": { ...info, available: false } });
  render(<LiveView />);
  await wait();
  expect(screen.getByText(/no recorded traffic/)).toBeTruthy();
  const start = screen.getByRole("button", { name: "Start replay" });
  expect((start as HTMLButtonElement).disabled).toBe(true);
});
