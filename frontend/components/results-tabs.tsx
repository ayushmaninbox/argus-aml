"use client";

import { useState } from "react";

const TABS = ["Flags", "Charts", "Trace"] as const;
type Tab = (typeof TABS)[number];

const EMPTY: Record<Tab, { title: string; detail: string }> = {
  Flags: {
    title: "No flags yet",
    detail:
      "Flagged transactions and customers appear here with a risk level, a plain-English reason, and an escalation call — monitor, review or report.",
  },
  Charts: {
    title: "No charts yet",
    detail:
      "Supporting visuals — amount distributions, risk breakdown, detection metrics — render here after the first analysis.",
  },
  Trace: {
    title: "No trace yet",
    detail:
      "The agent's raw execution trace (intent, filters, every tool call and its timing) will be inspectable here as structured JSON.",
  },
};

/** Ghost previews — clearly skeletal, they sketch what each tab will hold. */
function GhostFlags() {
  const rows = [
    { dot: "bg-red-300", w1: "w-28", w2: "w-44", opacity: "opacity-70" },
    { dot: "bg-amber-300", w1: "w-24", w2: "w-36", opacity: "opacity-45" },
    { dot: "bg-gray-300", w1: "w-32", w2: "w-40", opacity: "opacity-25" },
  ];
  return (
    <div aria-hidden="true" className="w-full max-w-md space-y-2">
      {rows.map((r, i) => (
        <div
          key={i}
          className={`flex items-center gap-3 rounded-xl border border-gray-200/70 bg-white px-4 py-3 ${r.opacity}`}
        >
          <span className={`h-2 w-2 shrink-0 rounded-full ${r.dot}`} />
          <div className="flex-1">
            <div className={`h-2 ${r.w1} rounded-full bg-gray-200`} />
            <div className={`mt-1.5 h-2 ${r.w2} rounded-full bg-gray-100`} />
          </div>
          <span className="h-5 w-16 shrink-0 rounded-full border border-gray-200 bg-gray-50" />
        </div>
      ))}
    </div>
  );
}

function GhostCharts() {
  const bars = ["h-7", "h-12", "h-9", "h-14", "h-6", "h-10"];
  return (
    <div aria-hidden="true" className="flex items-end gap-2 opacity-60">
      {bars.map((h, i) => (
        <span
          key={i}
          className={`w-5 rounded-t-md bg-gray-200 ${h} ${i === 3 ? "bg-indigo-200" : ""}`}
        />
      ))}
    </div>
  );
}

function GhostTrace() {
  return (
    <div aria-hidden="true" className="w-full max-w-xs space-y-2 opacity-60">
      <div className="h-2 w-3/4 rounded-full bg-gray-200" />
      <div className="ml-5 h-2 w-1/2 rounded-full bg-gray-100" />
      <div className="ml-5 h-2 w-2/3 rounded-full bg-gray-100" />
      <div className="h-2 w-1/3 rounded-full bg-gray-200" />
    </div>
  );
}

const GHOSTS: Record<Tab, () => React.ReactNode> = {
  Flags: GhostFlags,
  Charts: GhostCharts,
  Trace: GhostTrace,
};

export default function ResultsTabs() {
  const [tab, setTab] = useState<Tab>("Flags");
  const empty = EMPTY[tab];
  const Ghost = GHOSTS[tab];

  return (
    <section
      aria-label="Results"
      className="fade-up flex min-h-0 flex-1 flex-col rounded-xl border border-gray-200/80 bg-white shadow-[0_1px_2px_rgba(15,23,42,0.04),0_8px_16px_-8px_rgba(15,23,42,0.04)]"
      style={{ animationDelay: "150ms" }}
    >
      <div className="flex items-center justify-between gap-3 border-b border-gray-100 px-3 py-2.5">
        <div
          role="tablist"
          aria-label="Result views"
          className="inline-flex items-center gap-0.5 rounded-lg bg-gray-100/90 p-0.5"
        >
          {TABS.map((t) => {
            const active = t === tab;
            return (
              <button
                key={t}
                role="tab"
                aria-selected={active}
                onClick={() => setTab(t)}
                className={`rounded-md px-3.5 py-1.5 text-[12.5px] font-medium transition-[background-color,color,box-shadow] duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600 ${
                  active
                    ? "bg-white text-slate-900 shadow-[0_1px_2px_rgba(15,23,42,0.08)]"
                    : "text-gray-500 hover:text-slate-700"
                }`}
              >
                {t}
              </button>
            );
          })}
        </div>
        <span className="rounded-full border border-gray-200/80 bg-gray-50 px-2.5 py-0.5 text-[11px] font-medium text-gray-400">
          0 flags
        </span>
      </div>

      <div
        role="tabpanel"
        className="flex flex-1 flex-col items-center justify-center gap-6 px-6 py-14"
      >
        <div className="[mask-image:linear-gradient(to_bottom,black_55%,transparent)]">
          <Ghost />
        </div>
        <div className="max-w-md text-center">
          <p className="text-sm font-medium text-slate-700">{empty.title}</p>
          <p className="mt-1.5 text-[13px] leading-relaxed text-gray-400">
            {empty.detail}
          </p>
        </div>
      </div>
    </section>
  );
}
