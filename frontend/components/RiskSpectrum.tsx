"use client";

const BANDS = [
  { label: "APPROVE", from: 0, to: 30, color: "var(--signal-safe)" },
  { label: "MONITOR", from: 30, to: 60, color: "var(--signal-caution)" },
  { label: "VERIFY", from: 60, to: 80, color: "var(--signal-amber)" },
  { label: "REVIEW", from: 80, to: 100, color: "var(--signal-danger)" },
];

export function RiskSpectrum({ score, compact = false }: { score: number; compact?: boolean }) {
  const clamped = Math.max(0, Math.min(100, score));
  return (
    <div className="w-full select-none">
      <div className={`relative w-full ${compact ? "h-1.5" : "h-2.5"} rounded-full overflow-hidden flex`}>
        {BANDS.map((b) => (
          <div
            key={b.label}
            style={{ width: `${b.to - b.from}%`, background: b.color, opacity: 0.28 }}
            className="h-full"
          />
        ))}
        <div
          className="absolute top-0 h-full rounded-full"
          style={{
            left: `calc(${clamped}% - 1.5px)`,
            width: "3px",
            background: "var(--text-primary)",
            boxShadow: "0 0 6px rgba(255,255,255,0.6)",
          }}
        />
      </div>
      {!compact && (
        <div className="flex justify-between mt-1 text-[9px] font-mono text-[var(--text-muted)] tracking-wide">
          <span>0</span>
          <span>30</span>
          <span>60</span>
          <span>80</span>
          <span>100</span>
        </div>
      )}
    </div>
  );
}

export function ActionBadge({ action }: { action: string }) {
  const band = BANDS.find((b) => b.label === action);
  const color = band?.color ?? "var(--text-muted)";
  return (
    <span
      className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[11px] font-mono font-medium tracking-wide"
      style={{ color, background: `${color}1A`, border: `1px solid ${color}40` }}
    >
      <span className="h-1.5 w-1.5 rounded-full" style={{ background: color }} />
      {action}
    </span>
  );
}
