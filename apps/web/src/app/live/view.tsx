"use client";

import { useEffect, useRef, useState } from "react";
import { Pause, Play, RotateCcw } from "lucide-react";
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
import { messageOf, post, useApi } from "@/lib/api";
import { count, percent, recordedTime } from "@/lib/format";
import type { ReplayInfo, ReplayStep } from "@/lib/types";

const FLOWS_PER_STEP = 25;
const PAUSE_MS = 1500;
const ROWS_SHOWN = 25;

const START = {
  next: 0 as number | null,
  judged: 0,
  caught: 0,
  missed: 0,
  falseAlarms: 0,
  recent: [] as ReplayStep["judged"],
};

export function LiveView() {
  const info = useApi<ReplayInfo>("/replay");
  const [state, setState] = useState(START);
  const [playing, setPlaying] = useState(false);
  const [alertsOnly, setAlertsOnly] = useState(false);
  const [error, setError] = useState<string>();
  const [unsaved, setUnsaved] = useState(false);
  const [busy, setBusy] = useState(false);
  const inFlight = useRef(false);

  useEffect(() => {
    if (!playing || state.next === null) return;
    // The first step starts at once; later ones wait, so the feed can be read.
    const timer = setTimeout(
      async () => {
        // The server stores each step, so a step is never asked for twice, and a
        // result that arrives after "Pause" still counts.
        if (inFlight.current) return;
        inFlight.current = true;
        setBusy(true);
        try {
          const step = await post<ReplayStep>(
            `/replay/step?start=${state.next}&count=${FLOWS_PER_STEP}`,
          );
          setUnsaved(!step.stored);
          setState((old) => {
            const tally = { ...old };
            for (const { flow, prediction } of step.judged) {
              if (flow.actual_type && prediction.is_attack) tally.caught += 1;
              else if (flow.actual_type) tally.missed += 1;
              else if (prediction.is_attack) tally.falseAlarms += 1;
            }
            return {
              ...tally,
              next: step.next_start,
              judged: old.judged + step.judged.length,
              // Keep plenty, so that the alerts filter has rows to show.
              recent: [...step.judged.toReversed(), ...old.recent].slice(0, 500),
            };
          });
          if (step.next_start === null) setPlaying(false);
        } catch (problem) {
          setError(messageOf(problem));
          setPlaying(false);
        } finally {
          inFlight.current = false;
          setBusy(false);
        }
      },
      state.next === 0 ? 0 : PAUSE_MS,
    );
    return () => clearTimeout(timer);
  }, [playing, state.next]);

  const finished = state.next === null;
  const rows = state.recent
    .filter((item) => !alertsOnly || item.prediction.is_attack)
    .slice(0, ROWS_SHOWN);
  const attacks = state.caught + state.missed;

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <PageTitle title="Threat monitor">
          Recorded traffic is sent through the real detector, step by step. This is a
          replay, not a live network. Every verdict is stored in the history as
          “replay”.
        </PageTitle>
        <div className="flex gap-3">
          <Button
            primary
            disabled={!info.data?.available || finished}
            onClick={() => {
              setError(undefined);
              setPlaying(!playing);
            }}
          >
            {playing ? <Pause size={16} /> : <Play size={16} />}
            {playing ? "Pause" : state.judged ? "Continue" : "Start replay"}
          </Button>
          <Button
            disabled={playing || busy || !state.judged}
            onClick={() => {
              setState(START);
              setError(undefined);
            }}
          >
            <RotateCcw size={16} /> Reset
          </Button>
        </div>
      </div>

      {(error ?? info.error) && <Notice kind="error">{error ?? info.error}</Notice>}
      {info.data && !info.data.available && (
        <Notice kind="warning">
          There is no recorded traffic. Prepare the dataset first; see the README.
        </Notice>
      )}
      {unsaved && (
        <Notice kind="warning">The verdicts could not be saved in the history.</Notice>
      )}
      {finished && <Notice>The recording is finished. Reset to play it again.</Notice>}

      <Stats>
        <Stat
          label="Flows judged"
          value={count(state.judged)}
          note={info.data?.available && `of ${count(info.data.flows)} recorded flows`}
        />
        <Stat
          label="Attacks caught"
          value={attacks ? `${count(state.caught)} of ${count(attacks)}` : "–"}
          note="Compared with the dataset’s true labels"
        />
        <Stat label="Attacks missed" value={count(state.missed)} note="Judged normal" />
        <Stat
          label="False alarms"
          value={count(state.falseAlarms)}
          note="Normal flows judged as attacks"
        />
      </Stats>

      <Card
        title="Verdicts"
        subtitle={info.data?.source}
        action={
          <label className="flex items-center gap-2 text-sm text-muted">
            <input
              type="checkbox"
              checked={alertsOnly}
              onChange={(event) => setAlertsOnly(event.target.checked)}
            />
            Alerts only
          </label>
        }
      >
        {rows.length ? (
          <Table
            caption="Latest verdicts, newest first"
            head={[
              { label: "Recorded (UTC)" },
              { label: "Verdict" },
              { label: "True label" },
              { label: "Attack probability", numeric: true },
              { label: "Protocol" },
              { label: "Service" },
              { label: "Bytes sent", numeric: true },
            ]}
          >
            {rows.map(({ flow, prediction }) => (
              <tr key={flow.position}>
                <td>{recordedTime(flow.recorded_at)}</td>
                <td>
                  <Verdict type={prediction.attack_type} />
                </td>
                <td>{flow.actual_type ?? "Normal"}</td>
                <td className="text-right">{percent(prediction.attack_probability)}</td>
                <td>{flow.features.proto}</td>
                <td>{flow.features.service}</td>
                <td className="text-right">{count(Number(flow.features.sbytes))}</td>
              </tr>
            ))}
          </Table>
        ) : (
          <Empty>
            {state.judged ? "No alerts so far." : "Start the replay to see verdicts."}
          </Empty>
        )}
      </Card>
    </>
  );
}
