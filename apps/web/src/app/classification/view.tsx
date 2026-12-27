"use client";

import { useState } from "react";
import {
  Card,
  Empty,
  Notice,
  PageTitle,
  Select,
  Stat,
  Stats,
  Table,
} from "@/components/ui";
import { useApi } from "@/lib/api";
import { count, percent } from "@/lib/format";
import type { ModelDetail } from "@/lib/types";

const MODELS = [
  { value: "xgboost_no_ttl", label: "XGBoost, no TTL" },
  { value: "xgboost", label: "XGBoost" },
  { value: "random_forest_no_ttl", label: "Random Forest, no TTL" },
  { value: "random_forest", label: "Random Forest" },
  { value: "ann", label: "Neural network (ANN)" },
  { value: "cnn", label: "1D CNN" },
];

export function ClassificationView() {
  const [name, setName] = useState(MODELS[0].value);
  const { data, error, loading } = useApi<ModelDetail>(`/models/${name}`);
  const test = data?.test;
  const perClass = Object.entries(test?.per_class ?? {});
  const matrix = test?.confusion_matrix;

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <PageTitle title="Attack classification">
          How well a model names each attack type, on test traffic it never saw.
        </PageTitle>
        <Select label="Model" value={name} onChange={setName} options={MODELS} />
      </div>
      {error && <Notice kind="error">{error}</Notice>}
      {data?.role === "detector" && (
        <Notice>The API currently uses this model for its verdicts.</Notice>
      )}
      <Stats>
        <Stat
          label="Attacks caught"
          value={test ? percent(test.detection.recall) : "–"}
          note={test && `${count(test.detection.false_negatives)} missed`}
        />
        <Stat
          label="Alerts that are right"
          value={test ? percent(test.detection.precision) : "–"}
          note={test && `${count(test.detection.false_positives)} false alarms`}
        />
        <Stat
          label="Average F1 over all types"
          value={test?.macro_f1 != null ? test.macro_f1.toFixed(3) : "–"}
          note="Macro F1: rare attacks count as much as common ones"
        />
        <Stat
          label="Calibration error"
          value={
            test?.calibration_error != null ? percent(test.calibration_error, 2) : "–"
          }
          note={
            test && test.calibration_error === null
              ? "Not measured for this model"
              : "Gap between claimed and actual certainty"
          }
        />
      </Stats>

      <Card
        title="Scores by type"
        subtitle="Recall: how many flows of this type got the right name. Precision: how many flows with this name really were."
        loading={loading}
      >
        {perClass.length ? (
          <Table
            caption="Scores for each traffic type"
            head={[
              { label: "Type" },
              { label: "Recall" },
              { label: "Precision", numeric: true },
              { label: "F1", numeric: true },
              { label: "Test flows", numeric: true },
            ]}
          >
            {perClass.map(([type, scores]) => (
              <tr key={type}>
                <td>{type}</td>
                <td>
                  <span className="flex items-center gap-3">
                    <span className="w-14 text-right">{percent(scores.recall)}</span>
                    <span aria-hidden className="h-2.5 w-32 sm:w-48">
                      <span
                        className="block h-full rounded-r bg-series-1"
                        style={{ width: `${scores.recall * 100}%` }}
                      />
                    </span>
                  </span>
                </td>
                <td className="text-right">{percent(scores.precision)}</td>
                <td className="text-right">{scores.f1.toFixed(3)}</td>
                <td className="text-right">{count(scores.flows)}</td>
              </tr>
            ))}
          </Table>
        ) : (
          <Empty>{loading ? "Loading." : "No scores."}</Empty>
        )}
      </Card>

      {matrix && (
        <Card
          title="What gets confused with what"
          subtitle="Each row is a true type and shows how its flows were named. Brighter means a larger share of the row."
          loading={loading}
        >
          <Table
            caption="Confusion matrix: true types in rows, predicted types in columns"
            head={[
              { label: "True type" },
              ...matrix.classes.map((label) => ({ label, numeric: true })),
            ]}
          >
            {matrix.rows_actual_columns_predicted.map((row, index) => {
              const total = row.reduce((sum, value) => sum + value, 0) || 1;
              return (
                <tr key={matrix.classes[index]}>
                  <th scope="row" className="px-3 text-left font-normal">
                    {matrix.classes[index]}
                  </th>
                  {row.map((value, column) => (
                    <td
                      key={matrix.classes[column]}
                      title={`${percent(value / total)} of ${matrix.classes[index]} named ${matrix.classes[column]}`}
                      className="text-right"
                      style={{
                        backgroundColor: `rgb(27 100 190 / ${value / total})`,
                      }}
                    >
                      {count(value)}
                    </td>
                  ))}
                </tr>
              );
            })}
          </Table>
        </Card>
      )}
    </>
  );
}
