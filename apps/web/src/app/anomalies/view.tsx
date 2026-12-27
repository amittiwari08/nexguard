"use client";

import { useState } from "react";
import {
  Button,
  Card,
  Empty,
  Notice,
  PageTitle,
  Stat,
  Stats,
  Table,
  Verdict,
} from "@/components/ui";
import { messageOf, post, request } from "@/lib/api";
import { percent, recordedTime } from "@/lib/format";
import type { AnomalyResponse, RecordedFlow, RecordedFlows } from "@/lib/types";

const FLOWS = 200;

interface Scan {
  start: number;
  next: number | null;
  response: AnomalyResponse;
  rows: { flow: RecordedFlow; score: number; unusual: boolean }[];
}

export function AnomaliesView() {
  const [scan, setScan] = useState<Scan>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  async function run(start: number) {
    setBusy(true);
    setError(undefined);
    try {
      const recorded = await request<RecordedFlows>(
        `/replay/flows?start=${start}&count=${FLOWS}`,
      );
      const response = await post<AnomalyResponse>("/anomalies", {
        flows: recorded.flows.map((flow) => flow.features),
      });
      const rows = recorded.flows.map((flow, index) => ({
        flow,
        score: response.results[index].score,
        unusual: response.results[index].is_anomaly,
      }));
      rows.sort((a, b) => b.score - a.score);
      setScan({ start, next: recorded.next_start, response, rows });
    } catch (problem) {
      setError(messageOf(problem));
    } finally {
      setBusy(false);
    }
  }

  const attacks = scan?.rows.filter((row) => row.flow.actual_type) ?? [];
  const unusualAttacks = attacks.filter((row) => row.unusual).length;

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <PageTitle title="Anomaly detection">
          Isolation Forest learned only what normal traffic looks like, without seeing
          any attack. It scores how unusual each flow is.
        </PageTitle>
        <div className="flex gap-3">
          <Button primary disabled={busy} onClick={() => run(0)}>
            {scan ? "Scan from the beginning" : `Scan ${FLOWS} recorded flows`}
          </Button>
          {scan && (
            <Button
              disabled={busy || scan.next === null}
              onClick={() => scan.next !== null && run(scan.next)}
            >
              Next {FLOWS}
            </Button>
          )}
        </div>
      </div>
      <Notice>
        Unusual does not mean malicious, and many attacks look ordinary. Use this next
        to the detector, not in its place.
      </Notice>
      {error && <Notice kind="error">{error}</Notice>}
      <Stats>
        <Stat
          label="Unusual flows"
          value={scan ? scan.response.anomalies : "–"}
          note={scan && `of ${scan.response.flows} scanned`}
        />
        <Stat
          label="Unusual flows that are attacks"
          value={scan ? unusualAttacks : "–"}
          note="According to the dataset’s true labels"
        />
        <Stat
          label="Attacks that look ordinary"
          value={scan ? attacks.length - unusualAttacks : "–"}
          note={scan && `of ${attacks.length} attacks in this scan`}
        />
        <Stat
          label="Alert threshold"
          value={scan ? scan.response.threshold.toFixed(3) : "–"}
          note="Set for at most 1% false alarms on validation data"
        />
      </Stats>
      <Card
        title="Most unusual flows"
        subtitle={
          scan
            ? `Top 20 of recorded flows ${scan.start + 1} to ${scan.start + scan.rows.length}. The score is not a probability.`
            : undefined
        }
        loading={busy}
      >
        {scan ? (
          <Table
            caption="Most unusual flows, highest score first"
            head={[
              { label: "Recorded (UTC)" },
              { label: "Score", numeric: true },
              { label: "Above threshold" },
              { label: "True label" },
              { label: "Protocol" },
              { label: "Service" },
              { label: "State" },
            ]}
          >
            {scan.rows.slice(0, 20).map(({ flow, score, unusual }) => (
              <tr key={flow.position}>
                <td>{recordedTime(flow.recorded_at)}</td>
                <td className="text-right">{score.toFixed(3)}</td>
                <td>{unusual ? "Yes, unusual" : "No"}</td>
                <td>
                  <Verdict type={flow.actual_type} />
                </td>
                <td>{flow.features.proto}</td>
                <td>{flow.features.service}</td>
                <td>{flow.features.state}</td>
              </tr>
            ))}
          </Table>
        ) : (
          <Empty>{busy ? "Scanning." : "Start a scan to see scores."}</Empty>
        )}
        {scan && (
          <p className="mt-4 text-xs text-muted">
            {percent(scan.response.anomalies / scan.response.flows)} of these flows are
            above the threshold.
          </p>
        )}
      </Card>
    </>
  );
}
