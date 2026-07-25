"use client";

import { useRef, useState } from "react";

const EXAMPLES: { text: string; icon: React.ReactNode }[] = [
  {
    text: "Analyse this dataset for suspicious activity",
    icon: (
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M3 12h4l2-6 4 12 2-6h6" />
      </svg>
    ),
  },
  {
    text: "Find structuring patterns in the last 30 days",
    icon: (
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <rect x="3.5" y="5" width="17" height="15.5" rx="2.5" />
        <path d="M3.5 10h17M8.5 3v4M15.5 3v4" />
      </svg>
    ),
  },
  {
    text: "Which customers made 10+ transactions under $10,000?",
    icon: (
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M4 6h16M7 12h10M10 18h4" />
      </svg>
    ),
  },
  {
    text: "Is customer 4521 suspicious?",
    icon: (
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <circle cx="12" cy="8" r="3.5" />
        <path d="M5.5 20c1.4-3.2 3.7-4.8 6.5-4.8s5.1 1.6 6.5 4.8" />
      </svg>
    ),
  },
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

export default function AgentRail() {
  const [query, setQuery] = useState("");
  const [notice, setNotice] = useState(false);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    // The /query endpoint arrives with the agent backend — until then, be honest.
    setNotice(true);
  };

  const useExample = (text: string) => {
    setQuery(text);
    setNotice(false);
    inputRef.current?.focus();
  };

  return (
    <aside
      aria-label="Agent"
      className="flex flex-col gap-7 border-b border-gray-200/80 bg-[#FBFBFC] px-4 py-5 lg:h-full lg:overflow-y-auto lg:border-b-0 lg:border-r"
    >
      {/* composer */}
      <section className="fade-up">
        <SectionLabel>New analysis</SectionLabel>
        <form
          onSubmit={submit}
          className="mt-2.5 rounded-xl border border-gray-200/90 bg-white shadow-[0_1px_2px_rgba(15,23,42,0.04),0_8px_16px_-8px_rgba(15,23,42,0.04)] transition-[border-color,box-shadow] duration-150 focus-within:border-indigo-300 focus-within:shadow-[0_0_0_4px_rgba(79,70,229,0.07),0_8px_16px_-8px_rgba(15,23,42,0.06)]"
        >
          <textarea
            ref={inputRef}
            value={query}
            rows={3}
            onChange={(e) => {
              setQuery(e.target.value);
              setNotice(false);
            }}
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
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1" />
              </svg>
              Agent picks the tools
            </span>
            <button
              type="submit"
              className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-indigo-600 px-3 text-[12.5px] font-medium text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.16),0_1px_2px_rgba(79,70,229,0.35)] transition-[background-color,transform] duration-150 hover:bg-indigo-500 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600 active:scale-[0.98] active:bg-indigo-700"
            >
              Analyse
              <kbd className="rounded bg-white/15 px-1 font-sans text-[10px] leading-4">
                ↵
              </kbd>
            </button>
          </div>
        </form>

        {notice && (
          <p
            role="status"
            className="fade-up mt-2.5 rounded-lg border border-amber-200/80 bg-amber-50 px-3 py-2 text-[12.5px] leading-snug text-amber-800"
          >
            The agent API isn&apos;t connected yet — it ships in the next
            phase. The interface is wired and waiting for it.
          </p>
        )}

        <div className="mt-3.5 space-y-1.5">
          {EXAMPLES.map((ex) => (
            <button
              key={ex.text}
              type="button"
              onClick={() => useExample(ex.text)}
              className="group flex w-full items-start gap-2.5 rounded-lg border border-gray-200/70 bg-white px-3 py-2 text-left shadow-[0_1px_1px_rgba(15,23,42,0.03)] transition-[border-color,background-color,transform] duration-150 hover:border-indigo-200 hover:bg-indigo-50/40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600 active:scale-[0.995]"
            >
              <span className="mt-px text-gray-400 transition-colors duration-150 group-hover:text-indigo-500">
                {ex.icon}
              </span>
              <span className="text-[12.5px] leading-snug text-slate-600 transition-colors duration-150 group-hover:text-indigo-800">
                {ex.text}
              </span>
            </button>
          ))}
        </div>
      </section>

      {/* session history */}
      <section className="fade-up" style={{ animationDelay: "60ms" }}>
        <SectionLabel>Session</SectionLabel>
        <div className="mt-2.5 rounded-xl border border-dashed border-gray-300/70 bg-white/60 px-3.5 py-3.5">
          <p className="text-[12.5px] leading-snug text-gray-400">
            No queries yet. Every run lands here so you can flip between them
            and compare how the agent planned each one.
          </p>
        </div>
      </section>

      {/* execution plan */}
      <section className="fade-up flex-1" style={{ animationDelay: "120ms" }}>
        <div className="flex items-center justify-between">
          <SectionLabel>Execution plan</SectionLabel>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-gray-200/80 bg-white px-2 py-0.5 text-[10.5px] font-medium text-gray-400">
            <span className="h-1 w-1 rounded-full bg-gray-300" />
            Idle
          </span>
        </div>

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
                <p className="text-[12.5px] font-medium leading-tight text-gray-400">
                  {step.title}
                </p>
                <p className="mt-0.5 text-[11.5px] leading-snug text-gray-400/70">
                  {step.detail}
                </p>
              </div>
            </li>
          ))}
        </ol>

        <p className="mt-4 text-[11.5px] leading-snug text-gray-400/90">
          The real plan — tools invoked, tools skipped, and why — replaces
          this when a query runs.
        </p>
      </section>
    </aside>
  );
}
