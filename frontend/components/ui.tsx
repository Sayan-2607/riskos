export function Panel({
  children,
  className = "",
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={`rounded-xl border border-[var(--border)] bg-[var(--surface)] ${className}`}
    >
      {children}
    </div>
  );
}

export function StatCard({
  label,
  value,
  sub,
  accent,
}: {
  label: string;
  value: string;
  sub?: string;
  accent?: string;
}) {
  return (
    <Panel className="p-4 flex flex-col gap-1.5">
      <span className="text-[11px] font-mono uppercase tracking-wider text-[var(--text-muted)]">
        {label}
      </span>
      <span
        className="font-display text-2xl font-semibold tabular-nums"
        style={accent ? { color: accent } : undefined}
      >
        {value}
      </span>
      {sub && <span className="text-[12px] text-[var(--text-secondary)]">{sub}</span>}
    </Panel>
  );
}

export function SectionHeader({
  eyebrow,
  title,
  right,
}: {
  eyebrow?: string;
  title: string;
  right?: React.ReactNode;
}) {
  return (
    <div className="flex items-end justify-between mb-3">
      <div>
        {eyebrow && (
          <div className="text-[11px] font-mono uppercase tracking-wider text-[var(--text-muted)] mb-0.5">
            {eyebrow}
          </div>
        )}
        <h2 className="font-display text-lg font-semibold">{title}</h2>
      </div>
      {right}
    </div>
  );
}
