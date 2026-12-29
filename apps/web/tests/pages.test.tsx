import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { expect, test, vi } from "vitest";
import { AnomaliesView } from "@/app/anomalies/view";
import { ClassificationView } from "@/app/classification/view";
import { ExplainView } from "@/app/explain/view";
import { ForecastView } from "@/app/forecast/view";
import { HistoryView } from "@/app/history/view";
import { LiveView } from "@/app/live/view";
import { ModelsView } from "@/app/models/view";
import { SystemView } from "@/app/system/view";
import { TrafficView } from "@/app/traffic/view";
import { OverviewView } from "@/app/view";
import { Shell } from "@/components/shell";
import { failure, fakeApi, offline, recorded, verdict } from "./fake-api";

vi.mock("next/navigation", () => ({ usePathname: () => "/history" }));

const stored = (id: number, type: string | null) => ({
  ...verdict(type),
  id,
  created_at: "2026-12-29T10:00:00Z",
  origin: "replay",
  detector: "xgboost_no_ttl",
  proto: "tcp",
  service: "http",
  state: "fin",
  dur: 1,
  sbytes: 10,
  dbytes: 20,
});

test.each<[string, () => ReactNode]>([
  ["overview", OverviewView],
  ["live", LiveView],
  ["traffic", TrafficView],
  ["classification", ClassificationView],
  ["models", ModelsView],
  ["forecast", ForecastView],
  ["explain", ExplainView],
  ["history", HistoryView],
  ["system", SystemView],
])("%s says when the API is offline", async (_, View) => {
  offline();
  render(<View />);
  const [alert] = await screen.findAllByRole("alert");
  expect(alert.textContent).toContain("Cannot reach the API");
});

test("history filters, pages and reports problems", async () => {
  const user = userEvent.setup();
  const calls = fakeApi({
    "GET /detections": (url: URL) => {
      if (url.searchParams.get("origin") === "manual")
        return failure(422, [{ loc: ["query"], msg: "Not a valid origin" }]);
      return url.searchParams.has("before_id")
        ? { items: [stored(1, null)], next_before_id: null }
        : { items: [stored(2, "DoS")], next_before_id: 2 };
    },
  });
  render(<HistoryView />);
  await user.click(await screen.findByRole("button", { name: "Load more" }));
  await waitFor(() => expect(screen.getAllByRole("row")).toHaveLength(3));
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();

  await user.selectOptions(screen.getByLabelText("Verdict"), "DoS");
  await waitFor(() => expect(screen.getAllByRole("row")).toHaveLength(2));
  await user.selectOptions(screen.getByLabelText("Origin"), "manual");
  expect((await screen.findByRole("alert")).textContent).toBe("Not a valid origin");
  expect(calls).toEqual([
    "GET /detections?limit=50",
    "GET /detections?limit=50&before_id=2",
    "GET /detections?limit=50&attack_type=DoS",
    "GET /detections?limit=50&attack_type=DoS&origin=manual",
  ]);
});

test("a scan matches every score to its own flow", async () => {
  const user = userEvent.setup();
  fakeApi({
    "GET /replay/flows": {
      flows: [recorded(0, null), recorded(1, "Worms"), recorded(2, "DoS")],
      next_start: null,
    },
    "POST /anomalies": {
      detector: "isolation_forest",
      threshold: 0.5,
      flows: 3,
      anomalies: 1,
      results: [
        { is_anomaly: false, score: 0.3 },
        { is_anomaly: true, score: 0.8 },
        { is_anomaly: false, score: 0.4 },
      ],
      note: "",
    },
  });
  render(<AnomaliesView />);
  await user.click(screen.getByRole("button", { name: "Scan 200 recorded flows" }));
  const table = await screen.findByRole("table");
  const rows = within(table).getAllByRole("row").slice(1);
  expect(rows.map((row) => within(row).getAllByRole("cell")[3].textContent?.trim()))
    .toEqual(["Worms", "DoS", "Normal"]);
  expect(rows[0].textContent).toContain("0.800");
  expect(rows[0].textContent).toContain("Yes, unusual");
});

test("an explanation shows the sign and the remainder", async () => {
  fakeApi({
    "GET /replay/flows": { flows: [recorded(0, "Fuzzers")], next_start: null },
    "GET /explain/summary": {
      model: "xgboost_no_ttl",
      flows_per_group: 10,
      mean_absolute_shap_by_class: { Fuzzers: { dload: 0.75 } },
    },
    "POST /explain": {
      prediction: verdict("Fuzzers"),
      explained_class: "Fuzzers",
      base_score: 0.5,
      raw_score: 1.75,
      contributions: [
        { feature: "dmeansz", value: 44, shap: 1.5 },
        { feature: "dload", value: 0, shap: -0.5 },
      ],
      other_features_shap: 0.25,
      note: "Synthetic note",
    },
  });
  render(<ExplainView />);
  expect(await screen.findByText("+1.50")).toBeTruthy();
  expect(screen.getByText("−0.50")).toBeTruthy();
  expect(screen.getByText("+0.25")).toBeTruthy();
  expect(screen.getByText("97.3%")).toBeTruthy();
});

test("only CSV files are sent, with the chosen date order", async () => {
  // The browser's own file filter is switched off, as when a file is dropped.
  const user = userEvent.setup({ applyAccept: false });
  const calls = fakeApi({
    "GET /dataset": failure(503, "No dataset report."),
    "POST /process/csv": failure(422, "Dates are ambiguous."),
  });
  render(<TrafficView />);
  const input = screen.getByLabelText("CSV file");
  const analyse = screen.getByRole("button", { name: "Analyse traffic" });
  await user.upload(input, new File(["x"], "flows.txt"));
  expect(screen.getByText("Choose a CSV file.")).toBeTruthy();
  expect((analyse as HTMLButtonElement).disabled).toBe(true);

  await user.upload(input, new File(["a,b"], "flows.csv"));
  await user.selectOptions(screen.getByLabelText("Dates"), "dmy");
  await user.click(analyse);
  expect(await screen.findByText("Dates are ambiguous.")).toBeTruthy();
  expect(calls.filter((call) => call.startsWith("POST"))).toEqual([
    "POST /process/csv?date_order=dmy",
  ]);
});

test("the menu marks the current page, and the header shows the API status", async () => {
  fakeApi({ "GET /health": { version: "9.9.9" } });
  render(<Shell>content</Shell>);
  const menu = screen.getByRole("navigation", { name: "Main" });
  expect(within(menu).getAllByRole("link")).toHaveLength(10);
  const current = within(menu).getByRole("link", { current: "page" });
  expect(current.textContent).toContain("Detection History");
  expect(await screen.findByText("API online, v9.9.9")).toBeTruthy();
});
