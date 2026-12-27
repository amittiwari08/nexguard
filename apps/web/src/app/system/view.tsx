"use client";

import { Button, Card, Empty, Notice, PageTitle, Table } from "@/components/ui";
import { API_URL, useApi } from "@/lib/api";
import { count } from "@/lib/format";
import type { DatasetSummary, ModelSummary, ReplayInfo } from "@/lib/types";

const ROLES = { detector: "Attack detector", anomaly_detector: "Anomaly detector" };

export function SystemView() {
  const health = useApi<{ status: string; version: string }>("/health");
  const models = useApi<ModelSummary[]>("/models");
  const replay = useApi<ReplayInfo>("/replay");
  const dataset = useApi<DatasetSummary>("/dataset");
  const stale = models.data?.filter((model) => model.matches_report === false) ?? [];

  const facts = [
    ["API address", API_URL],
    ["API version", health.data?.version],
    ["Dataset", dataset.data?.name],
    ["Model features", dataset.data && String(dataset.data.features.length)],
    [
      "Recorded flows for replay",
      replay.data && (replay.data.available ? count(replay.data.flows) : "Not available"),
    ],
  ];

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <PageTitle title="System">
          What is running, and which trained models the API has loaded.
        </PageTitle>
        <Button
          onClick={() => {
            health.reload();
            models.reload();
            replay.reload();
            dataset.reload();
          }}
        >
          Refresh
        </Button>
      </div>
      {health.error && <Notice kind="error">{health.error}</Notice>}
      {stale.length > 0 && (
        <Notice kind="warning">
          {stale.map((model) => model.title).join(", ")}: the loaded file comes from a
          different training run than the published scores. Retrain and restart the API.
        </Notice>
      )}
      <Card title="Setup">
        <dl className="grid gap-x-8 gap-y-3 text-sm sm:grid-cols-[14rem_1fr]">
          {facts.map(([label, value]) => (
            <div key={label} className="contents">
              <dt className="text-muted">{label}</dt>
              <dd className="break-all">{value ?? "–"}</dd>
            </div>
          ))}
        </dl>
      </Card>
      <Card
        title="Models"
        subtitle="Which models are served is set in the API’s environment variables."
        loading={models.loading}
      >
        {models.data ? (
          <Table
            caption="Trained models"
            head={[
              { label: "Model" },
              { label: "Trained file" },
              { label: "Loaded" },
              { label: "Used as" },
              { label: "Matches its report" },
            ]}
          >
            {models.data.map((model) => (
              <tr key={model.name}>
                <td>{model.title}</td>
                <td>{model.file_available ? "Available" : "Missing"}</td>
                <td>{model.loaded ? "Yes" : "No"}</td>
                <td>{model.role ? ROLES[model.role] : "–"}</td>
                <td>
                  {model.matches_report === null
                    ? "–"
                    : model.matches_report
                      ? "Yes"
                      : "No"}
                </td>
              </tr>
            ))}
          </Table>
        ) : (
          <Empty>{models.error ?? "Loading."}</Empty>
        )}
      </Card>
    </>
  );
}
