"use client";

import { useRef, useState } from "react";
import { fmtMs } from "@/lib/format";
import type { SessionRun } from "@/lib/types";

const EXAMPLES = [
  "Analyse this dataset for suspicious activity",
  "Find structuring patterns in the last 30 days",
  "Which customers made 10+ transactions under $10,000?",
  "Is customer 4521 suspicious?",
];

const GHOST_STEPS = [
  { title: "Parse intent", detail: "filters, entities, AML pattern" },
  { title: "Plan tools", detail: "only what the question needs" },
  { title: "Run analysis", detail: "rules + anomaly models" },
  { title: "Explain & escalate", detail: "monitor / review / report" },
];

function SectionLabel({ children }: { children: React.ReactNode }) {
  return (
    <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-gray-400">
      {children}
    </p>
  );
}

export default function AgentRail({
  runs,
  activeRunId,
  loading,
  error,
  onSubmit,
  onSelectRun,
}: {
  runs: SessionRun[];
  activeRunId: string | null;
  loading: boolean;
  error: string | null;
  onSubmit: (query: string) => void;
  onSelectRun: (id: string) => void;
}) {
  const [query, setQuery] = useState("");
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const active = runs.find((r) => r.id === activeRunId) ?? null;

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const q = query.trim();
    if (!q || loading) return;
    onSubmit(q);
  };

  return (
    <aside
      aria-label="Agent"
      className="flex flex-col gap-7 border-b border-gray-200/80 bg-[#FBFBFC] px-4 py-5 lg:h-full lg:overflow-y-auto lg:border-b-0 lg:border-r"
    >
      {/* composer */}
      <section>
        <SectionLabel>New analysis</SectionLabel>
        <form
          onSubmit={submit}
          className="mt-2.5 rounded-xl border border-gray-200/90 bg-white shadow-[0_1px_2px_rgba(15,23,42,0.04),0_8px_16px_-8px_rgba(15,23,42,0.04)] transition-[border-color,box-shadow] duration-150 focus-within:border-indigo-300 focus-within:shadow-[0_0_0_4px_rgba(79,70,229,0.07)]"
        >
          <textarea
            ref={inputRef}
            value={query}
            rows={3}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                e.currentTarget.form?.requestSubmit();
              }
            }}
            placeholder="Ask Argus anything about the transaction data…"
            aria-label="Ask Argus a question about the transaction data"
            autoFocus
            className="w-full resize-none bg-transparent px-3.5 pb-1 pt-3 text-[13.5px] leading-snug text-slate-900 placeholder:text-gray-400 focus:outline-none"
          />
          <div className="flex items-center justify-between gap-2 px-2 pb-2">
            <span className="inline-flex items-center gap-1.5 pl-1.5 text-[11.5px] text-gray-400">
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true">
                <path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1" />
              </svg>
              Agent picks the tools
            </span>
            <button
              type="submit"
              disabled={loading}
              className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-indigo-600 px-3 text-[12.5px] font-medium text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.16)] transition-[background-color,transform,opacity] duration-150 hover:bg-indigo-500 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-60"
            >
              {loading ? (
                <>
                  <svg className="animate-spin" width="13" height="13" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                    <circle cx="12" cy="12" r="9" stroke="currentColor" strokeOpacity="0.3" strokeWidth="3" />
                    <path d="M21 12a9 9 0 0 0-9-9" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
                  </svg>
                  Analysing…
                </>
              ) : (
                <>
                  Analyse
                  <kbd className="rounded bg-white/15 px-1 font-sans text-[10px] leading-4">↵</kbd>
                </>
              )}
            </button>
          </div>
        </form>

        {error && (
          <p
            role="alert"
            className="mt-2.5 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-[12.5px] leading-snug text-red-700"
          >
            {error}
          </p>
        )}

        <div className="mt-3.5 space-y-1.5">
          {EXAMPLES.map((text) => (
            <button
              key={text}
              type="button"
              disabled={loading}
              onClick={() => {
                setQuery(text);
                inputRef.current?.focus();
              }}
              className="block w-full rounded-lg border border-gray-200/70 bg-white px-3 py-2 text-left text-[12.5px] leading-snug text-slate-600 shadow-[0_1px_1px_rgba(15,23,42,0.03)] transition-colors duration-150 hover:border-indigo-200 hover:bg-indigo-50/40 hover:text-indigo-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600 disabled:opacity-50"
            >
              {text}
            </button>
          ))}
        </div>
      </section>

      {/* session history */}
      <section>
        <SectionLabel>Session</SectionLabel>
        {runs.length === 0 ? (
          <div className="mt-2.5 rounded-xl border border-dashed border-gray-300/70 bg-white/60 px-3.5 py-3.5">
            <p className="text-[12.5px] leading-snug text-gray-400">
              No queries yet. Every run lands here so you can flip between
              them and compare how the agent planned each one.
            </p>
          </div>
        ) : (
          <div className="mt-2.5 space-y-1.5">
            {runs.map((run) => {
              const isActive = run.id === activeRunId;
              return (
                <button
                  key={run.id}
                  type="button"
                  onClick={() => onSelectRun(run.id)}
                  className={`block w-full rounded-lg border px-3 py-2 text-left transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600 ${
                    isActive
                      ? "border-indigo-300 bg-indigo-50/60"
                      : "border-gray-200/70 bg-white hover:border-gray-300"
                  }`}
                >
                  <p className={`truncate text-[12.5px] font-medium ${isActive ? "text-indigo-900" : "text-slate-700"}`}>
                    {run.query}
                  </p>
                  <p className="mt-0.5 flex items-center gap-2 text-[11px] text-gray-400">
                    <span className="font-medium text-indigo-500/80">{run.result.plan.intent}</span>
                    <span>{run.result.kpis.flags_raised} flags</span>
                    <span>{fmtMs(run.result.kpis.elapsed_ms)}</span>
                  </p>
                </button>
              );
            })}
          </div>
        )}
      </section>

      {/* execution plan */}
      <section className="flex-1">
        <div className="flex items-center justify-between">
          <SectionLabel>Execution plan</SectionLabel>
          <span
            className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10.5px] font-medium ${
              loading
                ? "border-indigo-200 bg-indigo-50 text-indigo-600"
                : active
                  ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                  : "border-gray-200/80 bg-white text-gray-400"
            }`}
          >
            <span
              className={`h-1 w-1 rounded-full ${
                loading ? "animate-pulse bg-indigo-500" : active ? "bg-emerald-500" : "bg-gray-300"
              }`}
            />
            {loading ? "Planning" : active ? active.result.plan.intent : "Idle"}
          </span>
        </div>

        {loading ? (
          <div className="mt-3.5 space-y-3">
            {["Parsing intent…", "Building the plan…", "Running tools…"].map((t, i) => (
              <div key={t} className="flex items-center gap-3" style={{ opacity: 1 - i * 0.25 }}>
                <span className="h-6 w-6 animate-pulse rounded-full bg-indigo-100" />
                <span className="text-[12.5px] text-gray-400">{t}</span>
              </div>
            ))}
          </div>
        ) : active ? (
          <ol className="relative mt-3.5 space-y-3">
            <span
              aria-hidden="true"
              className="absolute bottom-3 left-[11px] top-3 w-px bg-gradient-to-b from-transparent via-gray-200 to-transparent"
            />
            {active.result.plan.steps.map((step) => {
              const invoked = step.action === "invoked";
              return (
                <li key={step.tool} className="relative flex gap-3">
                  <span
                    className={`z-10 flex h-6 w-6 shrink-0 items-center justify-center rounded-full border text-[11px] ${
                      invoked
                        ? "border-indigo-200 bg-indigo-50 text-indigo-600"
                        : "border-dashed border-gray-300 bg-[#FBFBFC] text-gray-400"
                    }`}
                  >
                    {invoked ? (
                      <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                        <path d="m5 13 4 4L19 7" />
                      </svg>
                    ) : (
                      "–"
                    )}
                  </span>
                  <div className="min-w-0 pt-0.5">
                    <p className="flex items-baseline gap-2 text-[12.5px] font-medium leading-tight">
                      <span className={invoked ? "text-slate-700" : "text-gray-400"}>
                        {step.tool}
                      </span>
                      {invoked && step.duration_ms !== null && (
                        <span className="text-[10.5px] font-normal tabular-nums text-gray-400">
                          {fmtMs(step.duration_ms)}
                        </span>
                      )}
                      {!invoked && (
                        <span className="text-[10.5px] font-normal text-gray-400">skipped</span>
                      )}
                    </p>
                    <p className="mt-0.5 text-[11.5px] leading-snug text-gray-400/90">
                      {step.reason}
                    </p>
                  </div>
                </li>
              );
            })}
          </ol>
        ) : (
          <>
            <ol className="relative mt-3.5 space-y-4">
              <span
                aria-hidden="true"
                className="absolute bottom-3 left-[11px] top-3 w-px bg-gradient-to-b from-transparent via-gray-200 to-transparent"
              />
              {GHOST_STEPS.map((step, i) => (
                <li key={step.title} className="relative flex gap-3">
                  <span className="z-10 flex h-6 w-6 shrink-0 items-center justify-center rounded-full border border-dashed border-gray-300 bg-[#FBFBFC] text-[11px] font-medium text-gray-400">
                    {i + 1}
                  </span>
                  <div className="pt-0.5">
                    <p className="text-[12.5px] font-medium leading-tight text-gray-400">{step.title}</p>
                    <p className="mt-0.5 text-[11.5px] leading-snug text-gray-400/70">{step.detail}</p>
                  </div>
                </li>
              ))}
            </ol>
            <p className="mt-4 text-[11.5px] leading-snug text-gray-400">
              The real plan — tools invoked, tools skipped, and why — replaces
              this when a query runs.
            </p>
          </>
        )}
      </section>
    </aside>
  );
}
