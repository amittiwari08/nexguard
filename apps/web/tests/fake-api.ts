import { vi } from "vitest";
import type { Prediction, RecordedFlow } from "@/lib/types";

type Answer = unknown | ((url: URL, init?: RequestInit) => unknown);

export const failure = (status: number, detail: unknown) =>
  new Response(JSON.stringify({ detail }), { status });

/**
 * Replace the network. Keys look like "GET /replay"; a request that a test did not
 * expect is reported like an API failure. Returns the list of requests made.
 */
export function fakeApi(routes: Record<string, Answer>) {
  const calls: string[] = [];
  vi.stubGlobal("fetch", async (input: string, init?: RequestInit) => {
    const url = new URL(input);
    const path = url.pathname.replace("/api/v1", "");
    const route = `${init?.method ?? "GET"} ${path}`;
    calls.push(route + url.search);
    if (!(route in routes)) return failure(500, `Unexpected request: ${route}`);
    const answer = routes[route];
    const body = await (typeof answer === "function" ? answer(url, init) : answer);
    return body instanceof Response ? body : new Response(JSON.stringify(body));
  });
  return calls;
}

export function offline() {
  vi.stubGlobal("fetch", async () => {
    throw new TypeError("Failed to fetch");
  });
}

export const verdict = (type: string | null): Prediction => ({
  is_attack: type !== null,
  attack_type: type,
  attack_probability: type ? 0.973 : 0.012,
});

/** A synthetic recorded flow. */
export const recorded = (position: number, actual: string | null): RecordedFlow => ({
  position,
  recorded_at: "2015-02-18T10:00:05Z",
  actual_type: actual,
  features: { proto: "tcp", service: "http", state: "fin", sbytes: 1234 },
});
