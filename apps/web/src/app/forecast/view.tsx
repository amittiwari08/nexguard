"use client";

import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card, Empty, Notice, PageTitle, Stat, Stats, Table } from "@/components/ui";
import { useApi } from "@/lib/api";
import { count, percent, recordedMinute } from "@/lib/format";
import type { ForecastReplay, ModelComparison } from "@/lib/types";

const METHODS: Record<string, string> = {
  persistence: "Same as the last 5 minutes",
  moving_average_30: "30-minute average",
  seasonal_repeat: "Same as one cycle ago",
  boosting: "Gradient boosting",
  boosting_with_schedule: "Gradient boosting with schedule",
  lstm: "LSTM (used here)",
};

export function ForecastView() {
  const replay = useApi<ForecastReplay>("/replay/forecast");
  const comparison = useApi<ModelComparison>("/models/comparison");
  const points = replay.data?.points ?? [];
  const methods = comparison.data?.forecasting.models ?? [];
  const lstm = methods.find((method) => method.name === "lstm");
  const simple = methods.find((method) => method.name === "persistence");
  const threshold = replay.data?.high_risk_threshold;
  const error = replay.error ?? comparison.error;

  return (
    <>
      <PageTitle title="Threat forecast">
        An LSTM reads 30 minutes of traffic counts and estimates how many attacks the
        next 5 minutes will bring. It estimates volume; it does not predict individual
        attacks.
      </PageTitle>
      {error && <Notice kind="error">{error}</Notice>}
      <Stats>
        <Stat
          label="Average error"
          value={lstm ? lstm.mae.toFixed(1) : "–"}
          note="Attacks per 5 minutes, on test data"
        />
        <Stat
          label="Error of the simplest method"
          value={simple ? simple.mae.toFixed(1) : "–"}
          note="Assumes the next 5 minutes repeat the last 5"
        />
        <Stat
          label="Busy periods caught"
          value={lstm ? percent(lstm.high_risk_recall, 0) : "–"}
          note={threshold && `Busy: at least ${Math.ceil(threshold)} attacks`}
        />
        <Stat
          label="Forecasts tested"
          value={points.length ? count(points.length) : "–"}
          note="One per minute, so neighbours overlap"
        />
      </Stats>

      <Card
        title="Forecast against what happened"
        subtitle="Attacks in the 5 minutes after each forecast. Recorded test period, 18 February 2015, UTC."
        loading={replay.loading}
      >
        {points.length ? (
          <>
            <ul className="mb-3 flex flex-wrap gap-x-6 gap-y-2 text-sm">
              <li className="flex items-center gap-2">
                <span aria-hidden className="w-5 border-t-2 border-series-1" />
                What happened
              </li>
              <li className="flex items-center gap-2">
                <span aria-hidden className="w-5 border-t-2 border-series-2" />
                Forecast
              </li>
              <li className="flex items-center gap-2">
                <span aria-hidden className="w-5 border-t-2 border-dashed border-muted" />
                Busy: {Math.ceil(threshold ?? 0)} or more
              </li>
            </ul>
            <div className="h-80">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart
                  data={points}
                  margin={{ top: 8, right: 12, bottom: 4, left: 0 }}
                  accessibilityLayer
                >
                  <CartesianGrid vertical={false} stroke="rgb(255 255 255 / 0.09)" />
                  <XAxis
                    dataKey="made_at"
                    tickFormatter={recordedMinute}
                    minTickGap={48}
                    stroke="rgb(255 255 255 / 0.25)"
                    tick={{ fill: "#a9b5c6", fontSize: 12 }}
                  />
                  <YAxis
                    tickFormatter={count}
                    axisLine={false}
                    tickLine={false}
                    width={52}
                    tick={{ fill: "#a9b5c6", fontSize: 12 }}
                  />
                  <Tooltip
                    isAnimationActive={false}
                    labelFormatter={(value) => `Made at ${recordedMinute(String(value))}`}
                    formatter={(value) => count(Math.round(Number(value)))}
                    contentStyle={{
                      background: "#0a1b33",
                      border: "1px solid rgb(255 255 255 / 0.15)",
                      borderRadius: 8,
                    }}
                    itemStyle={{ color: "#f5f1e8" }}
                    cursor={{ stroke: "#a9b5c6" }}
                  />
                  <ReferenceLine
                    y={threshold}
                    stroke="#a9b5c6"
                    strokeWidth={1.5}
                    strokeDasharray="6 4"
                  />
                  <Line
                    dataKey="actual"
                    name="What happened"
                    stroke="var(--color-series-1)"
                    strokeWidth={2}
                    dot={false}
                    isAnimationActive={false}
                  />
                  <Line
                    dataKey="forecast"
                    name="Forecast"
                    stroke="var(--color-series-2)"
                    strokeWidth={2}
                    dot={false}
                    isAnimationActive={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
            <details className="mt-4 text-sm">
              <summary className="cursor-pointer text-muted">Show as a table</summary>
              <div className="mt-3 max-h-80 overflow-y-auto">
                <Table
                  caption="Forecasts and outcomes"
                  head={[
                    { label: "Made at (UTC)" },
                    { label: "Forecast", numeric: true },
                    { label: "What happened", numeric: true },
                    { label: "Last 5 minutes", numeric: true },
                  ]}
                >
                  {points.map((point) => (
                    <tr key={point.made_at}>
                      <td>{recordedMinute(point.made_at)}</td>
                      <td className="text-right">{count(Math.round(point.forecast))}</td>
                      <td className="text-right">{count(point.actual)}</td>
                      <td className="text-right">{count(point.last_period)}</td>
                    </tr>
                  ))}
                </Table>
              </div>
            </details>
          </>
        ) : (
          <Empty>{replay.loading ? "Calculating forecasts." : "No forecasts."}</Empty>
        )}
      </Card>

      <Card
        title="Compared with simpler methods"
        subtitle="Average error in attacks per 5 minutes; lower is better."
        loading={comparison.loading}
      >
        <Table
          caption="Forecasting methods on the test set"
          head={[
            { label: "Method" },
            { label: "Average error", numeric: true },
            { label: "Busy alerts that were right", numeric: true },
            { label: "Busy periods caught", numeric: true },
          ]}
        >
          {methods.map((method) => (
            <tr key={method.name}>
              <td>{METHODS[method.name] ?? method.name}</td>
              <td className="text-right">{method.mae.toFixed(1)}</td>
              <td className="text-right">{percent(method.high_risk_precision, 0)}</td>
              <td className="text-right">{percent(method.high_risk_recall, 0)}</td>
            </tr>
          ))}
        </Table>
      </Card>
      <Notice kind="warning">
        The lab repeats its attack script about every two hours, and the LSTM has
        probably learned that rhythm. Real attackers follow no script, so expect much
        larger errors on a real network.
      </Notice>
    </>
  );
}
