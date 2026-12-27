"use client";

import { useState } from "react";
import { Card, Empty, Notice, PageTitle, Select, Table } from "@/components/ui";
import { useApi } from "@/lib/api";
import { percent } from "@/lib/format";
import type { ModelComparison } from "@/lib/types";

type Group = "all" | "trees" | "deep_learning";

export function ModelsView() {
  const [group, setGroup] = useState<Group>("all");
  const { data, error, loading } = useApi<ModelComparison>("/models/comparison");
  const rows = (data?.detectors ?? []).filter(
    (row) => group === "all" || row.family === group || row.family === "baseline",
  );

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <PageTitle title="Model comparison">
          Every model on the same test traffic, with its alert threshold set for at most{" "}
          {data ? percent(data.max_false_positive_rate, 0) : "1%"} false alarms on
          validation data.
        </PageTitle>
        <Select
          label="Models"
          value={group}
          onChange={setGroup}
          options={[
            { value: "all", label: "All" },
            { value: "trees", label: "Tree models" },
            { value: "deep_learning", label: "Deep learning" },
          ]}
        />
      </div>
      {error && <Notice kind="error">{error}</Notice>}
      <Card
        title="Attack detection"
        subtitle="The last column shows how often a model raises a false alarm on normal traffic from the four attacker machines. A high value means it partly recognises the machine, not the attack."
        loading={loading}
      >
        {rows.length ? (
          <Table
            caption="Detection models on the test set"
            head={[
              { label: "Model" },
              { label: "Scored on" },
              { label: "Recall" },
              { label: "Precision", numeric: true },
              { label: "False alarms", numeric: true },
              { label: "PR-AUC", numeric: true },
              { label: "Macro F1", numeric: true },
              { label: "On attacker machines", numeric: true },
            ]}
          >
            {rows.map((row) => (
              <tr key={row.name}>
                <td className="whitespace-nowrap">{row.title}</td>
                <td>{row.scored_on === "windows" ? "10-flow windows" : "Flows"}</td>
                <td>
                  <span className="flex items-center gap-3">
                    <span className="w-14 text-right">{percent(row.recall)}</span>
                    <span aria-hidden className="h-2.5 w-28">
                      <span
                        className="block h-full rounded-r bg-series-1"
                        style={{ width: `${row.recall * 100}%` }}
                      />
                    </span>
                  </span>
                </td>
                <td className="text-right">{percent(row.precision)}</td>
                <td className="text-right">{percent(row.false_positive_rate, 2)}</td>
                <td className="text-right">{row.pr_auc.toFixed(3)}</td>
                <td className="text-right">{row.macro_f1?.toFixed(3) ?? "–"}</td>
                <td className="text-right">
                  {row.host_check ? percent(row.host_check.attacker_machines) : "–"}
                </td>
              </tr>
            ))}
          </Table>
        ) : (
          <Empty>{loading ? "Loading." : "No comparison available."}</Empty>
        )}
      </Card>
      {data?.notes.map((note) => (
        <Notice key={note} kind="warning">
          {note}
        </Notice>
      ))}
    </>
  );
}
