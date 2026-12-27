"use client";

import Link from "next/link";
import { useState } from "react";
import {
  BarList,
  Card,
  Empty,
  Notice,
  PageTitle,
  Select,
  Stat,
  Stats,
  Table,
  Verdict,
} from "@/components/ui";
import { useApi } from "@/lib/api";
import { count, localTime, percent } from "@/lib/format";
import type { DetectionPage, DetectionSummary, ModelComparison, ModelSummary } from "@/lib/types";

type Scope = "all" | "manual" | "replay";

export function OverviewView() {
  const [scope, setScope] = useState<Scope>("all");
  const origin = scope === "all" ? "" : `origin=${scope}`;
  const summary = useApi<DetectionSummary>(`/detections/summary?${origin}`);
  const latest = useApi<DetectionPage>(
    `/detections?attacks_only=true&limit=6&${origin}`,
  );
  const models = useApi<ModelSummary[]>("/models");
  const comparison = useApi<ModelComparison>("/models/comparison");

  const detector = models.data?.find((model) => model.role === "detector");
  const scores = comparison.data?.detectors.find((row) => row.name === detector?.name);
  const totals = summary.data;
  const types = Object.entries(totals?.attacks_by_type ?? {});
  const error = summary.error ?? latest.error ?? models.error ?? comparison.error;

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <PageTitle title="Security overview">
          What the detector has decided so far, and how far to trust it.
        </PageTitle>
        <Select
          label="Traffic"
          value={scope}
          onChange={setScope}
          options={[
            { value: "all", label: "All" },
            { value: "replay", label: "Replayed dataset" },
            { value: "manual", label: "Sent to the API" },
          ]}
        />
      </div>

      {error && <Notice kind="error">{error}</Notice>}
      {totals?.flows === 0 && (
        <Notice>
          No {scope === "all" ? "" : "matching "}flows have been judged yet.{" "}
          <Link href="/live" className="underline">
            Replay recorded traffic
          </Link>{" "}
          to see the detector at work.
        </Notice>
      )}

      <Stats>
        <Stat
          label="Flows judged"
          value={totals ? count(totals.flows) : "–"}
          note={totals?.last_at ? `Last: ${localTime(totals.last_at)}` : "Stored verdicts"}
        />
        <Stat
          label="Attacks flagged"
          value={totals ? count(totals.attacks) : "–"}
          note={
            totals?.flows
              ? `${percent(totals.attacks / totals.flows)} of judged flows`
              : undefined
          }
        />
        <Stat
          label="Attacks caught in testing"
          value={scores ? percent(scores.recall) : "–"}
          note={detector && `Recall of ${detector.title} on unseen test data`}
        />
        <Stat
          label="Alerts that were right in testing"
          value={scores ? percent(scores.precision) : "–"}
          note="Precision on the same test data"
        />
      </Stats>

      <div className="grid gap-6 xl:grid-cols-3">
        <Card
          title="Flagged attack types"
          subtitle="Stored verdicts by predicted type"
          loading={summary.loading}
        >
          {types.length ? (
            <BarList items={types.map(([label, value]) => ({ label, value }))} />
          ) : (
            <Empty>No attacks flagged.</Empty>
          )}
        </Card>
        <div className="min-w-0 xl:col-span-2">
          <Card
            title="Latest alerts"
            loading={latest.loading}
            action={
              <Link href="/history" className="text-sm underline">
                Full history
              </Link>
            }
          >
            {latest.data?.items.length ? (
              <Table
                caption="Latest alerts"
                head={[
                  { label: "Judged at" },
                  { label: "Attack type" },
                  { label: "Probability", numeric: true },
                  { label: "Protocol" },
                  { label: "Origin" },
                ]}
              >
                {latest.data.items.map((item) => (
                  <tr key={item.id}>
                    <td className="whitespace-nowrap">{localTime(item.created_at)}</td>
                    <td>
                      <Verdict type={item.attack_type} />
                    </td>
                    <td className="text-right">{percent(item.attack_probability)}</td>
                    <td>{item.proto}</td>
                    <td>{item.origin}</td>
                  </tr>
                ))}
              </Table>
            ) : (
              <Empty>No alerts stored.</Empty>
            )}
          </Card>
        </div>
      </div>
      {scores?.host_check && (
        <Notice kind="warning">
          Test scores are flattered by the lab setup: on normal traffic from the four
          attacker machines, {percent(scores.host_check.attacker_machines)} of flows
          raise a false alarm, against {percent(scores.host_check.other_machines, 2)} on
          other machines.
        </Notice>
      )}
    </>
  );
}
