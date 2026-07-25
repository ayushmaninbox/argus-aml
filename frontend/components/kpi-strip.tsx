/**
 * KPI row of stat tiles.
 * Tile contract: sentence-case label (no trailing colon), semibold value in
 * proportional figures. Values are em-dash placeholders until a run completes.
 */
const TILES: { label: string; icon: React.ReactNode }[] = [
  {
    label: "Transactions scanned",
    icon: (
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true">
        <ellipse cx="12" cy="6" rx="7" ry="2.5" />
        <path d="M5 6v6c0 1.4 3.1 2.5 7 2.5s7-1.1 7-2.5V6" />
        <path d="M5 12v6c0 1.4 3.1 2.5 7 2.5s7-1.1 7-2.5v-6" />
      </svg>
    ),
  },
  {
    label: "Flags raised",
    icon: (
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M5 21V4.5C8.5 2.7 11.5 6 17 4.2V14c-5.5 1.8-8.5-1.5-12 .3" />
      </svg>
    ),
  },
  {
    label: "High risk",
    icon: (
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="m12 4.5 8.5 15h-17l8.5-15Z" />
        <path d="M12 10.5v3.5M12 17h.01" />
      </svg>
    ),
  },
  {
    label: "Analysis time",
    icon: (
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <circle cx="12" cy="12" r="8" />
        <path d="M12 8v4l2.5 2.5" />
      </svg>
    ),
  },
];

export default function KpiStrip() {
  return (
    <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
      {TILES.map((t, i) => (
        <div
          key={t.label}
          className="fade-up rounded-xl border border-gray-200/80 bg-white px-4 py-3.5 shadow-[0_1px_2px_rgba(15,23,42,0.04),0_8px_16px_-8px_rgba(15,23,42,0.04)]"
          style={{ animationDelay: `${i * 50}ms` }}
        >
          <div className="flex items-center justify-between gap-2">
            <p className="truncate text-xs font-medium text-gray-500">
              {t.label}
            </p>
            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md border border-gray-100 bg-gray-50 text-gray-400">
              {t.icon}
            </span>
          </div>
          <p className="mt-1.5 text-[26px] font-semibold leading-none tracking-tight text-gray-300">
            —
          </p>
        </div>
      ))}
    </div>
  );
}
