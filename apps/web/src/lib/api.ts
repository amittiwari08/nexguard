"use client";

import { useCallback, useEffect, useState } from "react";

export const API_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

function describe(detail: unknown): string {
  if (typeof detail === "string") return detail;
  // FastAPI lists invalid fields as [{ loc, msg }].
  if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg);
  return "The API could not process this request.";
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/api/v1${path}`, init);
  } catch (error) {
    if (init?.signal?.aborted) throw error;
    throw new Error(`Cannot reach the API at ${API_URL}. Is it running?`);
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) throw new Error(describe(body?.detail));
  return body as T;
}

export function post<T>(path: string, body?: unknown): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

export function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong.";
}

/** Load data from the API. Earlier data stays visible while new data loads. */
export function useApi<T>(path: string) {
  const [version, setVersion] = useState(0);
  const key = `${version} ${path}`;
  const [state, setState] = useState<{ key: string; data?: T; error?: string }>({
    key: "",
  });

  useEffect(() => {
    const controller = new AbortController();
    request<T>(path, { signal: controller.signal }).then(
      (data) => setState({ key, data }),
      (error) => {
        if (controller.signal.aborted) return;
        setState((old) => ({ key, data: old.data, error: messageOf(error) }));
      },
    );
    return () => controller.abort();
  }, [path, key]);

  const reload = useCallback(() => setVersion((value) => value + 1), []);
  return {
    data: state.data,
    error: state.key === key ? state.error : undefined,
    loading: state.key !== key,
    reload,
  };
}
