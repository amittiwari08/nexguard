"use client";

import { useState } from "react";
import {
  BarList,
  Button,
  Card,
  Empty,
  Notice,
  PageTitle,
  Select,
  Stat,
  Stats,
} from "@/components/ui";
import { messageOf, request, useApi } from "@/lib/api";
import { count, percent } from "@/lib/format";
import type { CsvAnalysis, CsvCheck, DatasetSummary } from "@/lib/types";

const MAX_MB = 25;

const bars = (values: Record<string, number>) =>
  Object.entries(values).map(([label, value]) => ({ label, value }));

function Upload() {
  const [file, setFile] = useState<File>();
  const [order, setOrder] = useState<"" | "dmy" | "mdy">("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const [check, setCheck] = useState<CsvCheck>();
  const [analysis, setAnalysis] = useState<CsvAnalysis>();

  function choose(chosen?: File) {
    setCheck(undefined);
    setAnalysis(undefined);
    const problem = !chosen
      ? undefined
      : !chosen.name.toLowerCase().endsWith(".csv")
        ? "Choose a CSV file."
        : chosen.size === 0
          ? "This file is empty."
          : chosen.size > MAX_MB * 1024 * 1024
            ? `This file is larger than ${MAX_MB} MB.`
            : undefined;
    setError(problem);
    setFile(problem ? undefined : chosen);
  }

  async function send<T>(path: string, show: (result: T) => void) {
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    setBusy(true);
    setError(undefined);
    try {
      show(await request<T>(path, { method: "POST", body: form }));
    } catch (problem) {
      setError(messageOf(problem));
    } finally {
      setBusy(false);
    }
  }

  const network = analysis?.network_summary;
  return (
    <Card
      title="Analyse a CSV file"
      subtitle="Up to 25 MB. The file is summarised and not stored. The attack models cannot judge it, because they need the 39 features of UNSW-NB15."
      loading={busy}
    >
      <div className="flex flex-wrap items-center gap-4">
        <input
          type="file"
          accept=".csv,text/csv"
          aria-label="CSV file"
          disabled={busy}
          onChange={(event) => choose(event.target.files?.[0])}
          className="max-w-full text-sm text-muted file:mr-3 file:rounded-lg file:border-0 file:bg-brand file:px-4 file:py-2 file:text-ink"
        />
        <Select
          label="Dates"
          value={order}
          onChange={setOrder}
          options={[
            { value: "", label: "Detect" },
            { value: "dmy", label: "Day first" },
            { value: "mdy", label: "Month first" },
          ]}
        />
        <Button
          disabled={!file || busy}
          onClick={() => send<CsvCheck>("/ingest/csv", setCheck)}
        >
          Check file
        </Button>
        <Button
          primary
          disabled={!file || busy}
          onClick={() =>
            send<CsvAnalysis>(
              `/process/csv${order && `?date_order=${order}`}`,
              setAnalysis,
            )
          }
        >
          Analyse traffic
        </Button>
      </div>

      <div className="mt-5 space-y-5">
        {error && <Notice kind="error">{error}</Notice>}
        {check && (
          <Notice>
            {check.filename} is readable: {count(check.row_count)} rows and{" "}
            {check.column_count} columns ({check.columns.join(", ")}).
          </Notice>
        )}
        {analysis && network && (
          <>
            <Stats>
              <Stat
                label="Valid flows"
                value={count(analysis.dataset.valid_rows)}
                note={`of ${count(analysis.dataset.total_rows)} rows`}
              />
              <Stat label="Source addresses" value={count(network.unique_source_ips)} />
              <Stat
                label="Destination addresses"
                value={count(network.unique_destination_ips)}
              />
              <Stat
                label="Total bytes"
                value={count(network.total_bytes)}
                note={`${count(network.total_packets)} packets`}
              />
            </Stats>
            <div className="grid gap-8 lg:grid-cols-2">
              <div>
                <h3 className="mb-4 text-sm font-medium">Flows by protocol</h3>
                <BarList items={bars(network.protocol_distribution)} />
              </div>
              <div>
                <h3 className="mb-4 text-sm font-medium">Top destination ports</h3>
                <BarList items={bars(network.top_destination_ports)} />
              </div>
            </div>
          </>
        )}
      </div>
    </Card>
  );
}

export function TrafficView() {
  const { data, error, loading } = useApi<DatasetSummary>("/dataset");
  const splits = Object.entries(data?.splits ?? {});
  const attacks = Object.entries(data?.splits.test.categories ?? {})
    .filter(([name]) => name !== "Normal")
    .map(([label, value]) => ({ label, value }))
    .sort((a, b) => b.value - a.value);

  return (
    <>
      <PageTitle title="Network traffic">
        The traffic the models learned from, and a summary of your own CSV files.
      </PageTitle>
      {error && <Notice kind="error">{error}</Notice>}
      {data && (
        <Stats>
          {splits.map(([name, split]) => (
            <Stat
              key={name}
              label={`${name[0].toUpperCase()}${name.slice(1)} flows`}
              value={count(split.rows)}
              note={`${percent(split.attack_rate)} are attacks`}
            />
          ))}
          <Stat
            label="Duplicates removed"
            value={count(data.exact_duplicates_removed)}
            note="Identical rows would flatter the results"
          />
        </Stats>
      )}
      <Card
        title="Attack types in the test data"
        subtitle="UNSW-NB15, a public lab dataset from 2015. The test period comes after the training period."
        loading={loading}
      >
        {attacks.length ? <BarList items={attacks} /> : <Empty>No dataset report.</Empty>}
      </Card>
      <Upload />
    </>
  );
}
