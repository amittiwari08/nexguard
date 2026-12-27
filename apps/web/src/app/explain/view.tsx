"use client";

import { useEffect, useState } from "react";
import {
  BarList,
  Card,
  Empty,
  Notice,
  PageTitle,
  Select,
  Stat,
  Stats,
} from "@/components/ui";
import { messageOf, post, useApi } from "@/lib/api";
import { meaningOf } from "@/lib/features";
import { percent, recordedTime } from "@/lib/format";
import type {
  Explanation,
  GlobalExplanation,
  RecordedFlow,
  RecordedFlows,
} from "@/lib/types";

const show = (value: string | number) =>
  typeof value === "string"
    ? value
    : value.toLocaleString("en-US", { maximumSignificantDigits: 4 });

/** Bars leave a centre line: right supports the verdict, left argues against it. */
function Contributions({ result }: { result: Explanation }) {
  const rows = [
    ...result.contributions.map((item) => ({
      name: item.feature,
      note: `${meaningOf(item.feature)}: ${show(item.value)}`,
      shap: item.shap,
    })),
    { name: "All other features", note: "Combined", shap: result.other_features_shap },
  ];
  const largest = Math.max(...rows.map((row) => Math.abs(row.shap)), Number.EPSILON);
  return (
    <>
      <div className="mb-4 flex flex-wrap gap-5 text-xs text-muted">
        <span className="flex items-center gap-2">
          <span aria-hidden className="h-2.5 w-4 rounded-sm bg-series-1" />
          Supports “{result.explained_class}”
        </span>
        <span className="flex items-center gap-2">
          <span aria-hidden className="h-2.5 w-4 rounded-sm bg-series-2" />
          Argues against it
        </span>
      </div>
      <ul className="space-y-3">
        {rows.map((row) => (
          <li
            key={row.name}
            className="grid grid-cols-[minmax(7rem,17rem)_1fr_3.5rem] items-center gap-3 text-sm"
          >
            <span>
              {row.name}
              <span className="block text-xs text-muted">{row.note}</span>
            </span>
            <span aria-hidden className="relative h-3">
              <span className="absolute -inset-y-2 left-1/2 w-px bg-white/25" />
              <span
                className={`absolute inset-y-0 ${
                  row.shap >= 0
                    ? "left-1/2 rounded-r bg-series-1"
                    : "right-1/2 rounded-l bg-series-2"
                }`}
                style={{ width: `${(Math.abs(row.shap) / largest) * 50}%` }}
              />
            </span>
            <span className="text-right tabular-nums">
              {row.shap >= 0 ? "+" : "−"}
              {Math.abs(row.shap).toFixed(2)}
            </span>
          </li>
        ))}
      </ul>
      <p className="mt-5 text-sm text-muted">
        Starting score {result.base_score.toFixed(2)} plus all contributions gives{" "}
        {result.raw_score.toFixed(2)}, which is then turned into a probability.
      </p>
    </>
  );
}

function FlowExplanation({ flows }: { flows: RecordedFlow[] }) {
  // Attacks first, then a few normal flows for contrast.
  const choices = [
    ...flows.filter((flow) => flow.actual_type),
    ...flows.filter((flow) => !flow.actual_type).slice(0, 5),
  ];
  const [chosen, setChosen] = useState(String(choices[0]?.position ?? ""));
  const [state, setState] = useState<{
    chosen: string;
    result?: Explanation;
    error?: string;
  }>({ chosen: "" });
  const flow = flows.find((item) => String(item.position) === chosen);

  useEffect(() => {
    if (!flow) return;
    let cancelled = false;
    post<Explanation>("/explain?top=8", flow.features).then(
      (result) => {
        if (!cancelled) setState({ chosen, result });
      },
      (problem) => {
        if (!cancelled) setState({ chosen, error: messageOf(problem) });
      },
    );
    return () => {
      cancelled = true;
    };
  }, [chosen, flow]);

  const { result, error } = state;
  return (
    <>
      <Select
        label="Recorded flow"
        value={chosen}
        onChange={setChosen}
        options={choices.map((item) => ({
          value: String(item.position),
          label: `${item.actual_type ?? "Normal"}, ${recordedTime(item.recorded_at)} (no. ${item.position + 1})`,
        }))}
      />
      {error && <Notice kind="error">{error}</Notice>}
      {result && (
        <Stats>
          <Stat
            label="Verdict"
            value={result.explained_class}
            note={result.prediction.is_attack ? "Alert raised" : "No alert"}
          />
          <Stat
            label="True label"
            value={flow?.actual_type ?? "Normal"}
            note="From the dataset"
          />
          <Stat
            label="Attack probability"
            value={percent(result.prediction.attack_probability)}
          />
        </Stats>
      )}
      <Card
        title="Why the detector decided this"
        subtitle="SHAP values share out the model’s score between the features."
        loading={state.chosen !== chosen}
      >
        {result ? (
          <Contributions result={result} />
        ) : (
          <Empty>{error ? "No explanation." : "Calculating."}</Empty>
        )}
      </Card>
      {result && <Notice>{result.note}</Notice>}
    </>
  );
}

export function ExplainView() {
  const recorded = useApi<RecordedFlows>("/replay/flows?count=200");
  const overall = useApi<GlobalExplanation>("/explain/summary");
  const [type, setType] = useState("Fuzzers");
  const classes = overall.data?.mean_absolute_shap_by_class ?? {};

  return (
    <>
      <PageTitle title="Explainable AI">
        See which features drove a verdict, and what the model looks at in general.
      </PageTitle>
      {recorded.error && <Notice kind="error">{recorded.error}</Notice>}
      {recorded.data && <FlowExplanation flows={recorded.data.flows} />}
      {overall.error && <Notice kind="error">{overall.error}</Notice>}
      <Card
        title="What matters most in general"
        subtitle={
          overall.data &&
          `Average size of each feature’s SHAP value, over up to ${overall.data.flows_per_group} test flows per type.`
        }
        loading={overall.loading}
        action={
          <Select
            label="Traffic type"
            value={type}
            onChange={setType}
            options={(overall.data ? Object.keys(classes) : [type]).map((name) => ({
              value: name,
              label: name,
            }))}
          />
        }
      >
        <BarList
          items={Object.entries(classes[type] ?? {}).map(([label, value]) => ({
            label,
            hint: meaningOf(label),
            value,
          }))}
          format={(value) => value.toFixed(2)}
        />
      </Card>
    </>
  );
}
