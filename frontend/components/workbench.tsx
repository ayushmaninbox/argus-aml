"use client";

import { useState } from "react";
import { ApiError, postQuery } from "@/lib/api";
import type { SessionRun } from "@/lib/types";
import AgentRail from "./agent-rail";
import KpiStrip from "./kpi-strip";
import ResultsTabs from "./results-tabs";
import SummaryCard from "./summary-card";

export default function Workbench() {
  const [runs, setRuns] = useState<SessionRun[]>([]);
  const [activeRunId, setActiveRunId] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const active = runs.find((r) => r.id === activeRunId) ?? null;

  const submit = async (query: string) => {
    setLoading(true);
    setError(null);
    try {
      const result = await postQuery(query);
      const run: SessionRun = {
        id: result.run_id,
        query,
        startedAt: Date.now(),
        result,
      };
      setRuns((prev) => [run, ...prev]);
      setActiveRunId(run.id);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Unexpected error — see console.");
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="grid flex-1 lg:min-h-0 lg:grid-cols-[340px_1fr]">
      <AgentRail
        runs={runs}
        activeRunId={activeRunId}
        loading={loading}
        error={error}
        onSubmit={submit}
        onSelectRun={setActiveRunId}
      />

      <main className="flex flex-col gap-4 px-4 py-4 sm:px-5 lg:min-h-0 lg:overflow-y-auto">
        <KpiStrip kpis={active?.result.kpis ?? null} />
        {active && <SummaryCard result={active.result} />}
        <ResultsTabs result={active?.result ?? null} />
      </main>
    </div>
  );
}
