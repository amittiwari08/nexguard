"use client";

import { useEffect, useState } from "react";
import {
  Button,
  Card,
  Empty,
  Notice,
  PageTitle,
  Select,
  Table,
  Verdict,
} from "@/components/ui";
import { messageOf, request } from "@/lib/api";
import { count, localTime, percent } from "@/lib/format";
import type { DetectionPage, DetectionRecord } from "@/lib/types";

const TYPES = [
  "Analysis",
  "Backdoor",
  "DoS",
  "Exploits",
  "Fuzzers",
  "Generic",
  "Reconnaissance",
  "Shellcode",
  "Worms",
];

export function HistoryView() {
  const [verdict, setVerdict] = useState("");
  const [origin, setOrigin] = useState("");
  const [version, setVersion] = useState(0);
  const [items, setItems] = useState<DetectionRecord[]>([]);
  const [next, setNext] = useState<number | null>(null);
  const [error, setError] = useState<string>();
  const [loadedKey, setLoadedKey] = useState("");
  const [loadingMore, setLoadingMore] = useState(false);

  const query = new URLSearchParams({ limit: "50" });
  if (verdict === "attacks") query.set("attacks_only", "true");
  else if (verdict) query.set("attack_type", verdict);
  if (origin) query.set("origin", origin);
  const filters = query.toString();
  const key = `${version} ${filters}`;
  const loading = loadedKey !== key;

  useEffect(() => {
    const controller = new AbortController();
    request<DetectionPage>(`/detections?${filters}`, { signal: controller.signal })
      .then(
        (page) => {
          setItems(page.items);
          setNext(page.next_before_id);
          setError(undefined);
        },
        (problem) => {
          if (!controller.signal.aborted) setError(messageOf(problem));
        },
      )
      .finally(() => {
        if (!controller.signal.aborted) setLoadedKey(key);
      });
    return () => controller.abort();
  }, [filters, key]);

  async function loadMore() {
    setLoadingMore(true);
    try {
      const page = await request<DetectionPage>(
        `/detections?${filters}&before_id=${next}`,
      );
      setItems((old) => [...old, ...page.items]);
      setNext(page.next_before_id);
      setError(undefined);
    } catch (problem) {
      setError(messageOf(problem));
    } finally {
      setLoadingMore(false);
    }
  }

  return (
    <>
      <PageTitle title="Detection history">
        Every verdict the API has stored, newest first. IP addresses are never stored.
      </PageTitle>
      <div className="flex flex-wrap items-center gap-4">
        <Select
          label="Verdict"
          value={verdict}
          onChange={setVerdict}
          options={[
            { value: "", label: "All" },
            { value: "attacks", label: "All attacks" },
            ...TYPES.map((type) => ({ value: type, label: type })),
          ]}
        />
        <Select
          label="Origin"
          value={origin}
          onChange={setOrigin}
          options={[
            { value: "", label: "All" },
            { value: "replay", label: "Replayed dataset" },
            { value: "manual", label: "Sent to the API" },
          ]}
        />
        <Button onClick={() => setVersion(version + 1)}>Refresh</Button>
      </div>
      {error && <Notice kind="error">{error}</Notice>}
      <Card title="Verdicts" loading={loading}>
        {items.length ? (
          <Table
            caption="Stored verdicts, newest first"
            head={[
              { label: "No.", numeric: true },
              { label: "Judged at" },
              { label: "Verdict" },
              { label: "Attack probability", numeric: true },
              { label: "Protocol" },
              { label: "Service" },
              { label: "Bytes sent", numeric: true },
              { label: "Bytes received", numeric: true },
              { label: "Origin" },
            ]}
          >
            {items.map((item) => (
              <tr key={item.id}>
                <td className="text-right">{item.id}</td>
                <td className="whitespace-nowrap">{localTime(item.created_at)}</td>
                <td>
                  <Verdict type={item.attack_type} />
                </td>
                <td className="text-right">{percent(item.attack_probability)}</td>
                <td>{item.proto}</td>
                <td>{item.service}</td>
                <td className="text-right">{count(item.sbytes)}</td>
                <td className="text-right">{count(item.dbytes)}</td>
                <td>{item.origin}</td>
              </tr>
            ))}
          </Table>
        ) : (
          <Empty>{loading ? "Loading." : "No verdicts match these filters."}</Empty>
        )}
        {next !== null && (
          <div className="mt-5 text-center">
            <Button disabled={loading || loadingMore} onClick={loadMore}>
              {loadingMore ? "Loading" : "Load more"}
            </Button>
          </div>
        )}
      </Card>
    </>
  );
}
