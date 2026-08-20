import { api, formatINR, formatINRFull } from "@/lib/api";
import { Panel } from "@/components/ui";

export const dynamic = "force-dynamic";

const REASON_LABELS: Record<string, string> = {
  fraud_unauthorized: "Fraud / unauthorized",
  product_not_received: "Product not received",
  product_not_as_described: "Product not as described",
  duplicate_charge: "Duplicate charge",
  subscription_cancelled: "Subscription cancelled",
  credit_not_processed: "Credit not processed",
};

export default async function ChargebacksPage() {
  const { chargebacks } = await api.chargebacks(50);
  const contestCount = chargebacks.filter((c) => c.recommendation === "CONTEST").length;
  const totalRecovery = chargebacks
    .filter((c) => c.recommendation === "CONTEST")
    .reduce((sum, c) => sum + c.expected_recovery, 0);

  return (
    <div className="max-w-6xl mx-auto px-6 py-8 flex flex-col gap-6">
      <div>
        <div className="text-[11px] font-mono uppercase tracking-wider text-[var(--text-muted)] mb-1">
          Module 5 & 6 · Chargeback Intelligence + Evidence Readiness
        </div>
        <h1 className="font-display text-3xl font-bold tracking-tight">Chargeback Queue</h1>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
        <Panel className="p-4">
          <div className="text-[11px] font-mono text-[var(--text-muted)] uppercase">Open chargebacks</div>
          <div className="font-display text-xl font-semibold">{chargebacks.length}</div>
        </Panel>
        <Panel className="p-4">
          <div className="text-[11px] font-mono text-[var(--text-muted)] uppercase">Recommended to contest</div>
          <div className="font-display text-xl font-semibold" style={{ color: "var(--signal-safe)" }}>
            {contestCount}
          </div>
        </Panel>
        <Panel className="p-4">
          <div className="text-[11px] font-mono text-[var(--text-muted)] uppercase">Expected recovery</div>
          <div className="font-display text-xl font-semibold">{formatINR(totalRecovery)}</div>
        </Panel>
      </div>

      <Panel className="overflow-hidden">
        <table className="w-full text-[13px]">
          <thead>
            <tr className="border-b border-[var(--border)] bg-[var(--surface-raised)] text-left">
              <Th>Chargeback</Th>
              <Th>Reason</Th>
              <Th align="right">Amount</Th>
              <Th align="right">Evidence</Th>
              <Th align="right">Win Prob.</Th>
              <Th align="right">Expected Recovery</Th>
              <Th align="right">Recommendation</Th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border)]">
            {chargebacks.map((c) => (
              <tr key={c.chargeback_id} className="hover:bg-[var(--surface-hover)] transition-colors">
                <Td className="font-mono text-[12px] text-[var(--text-secondary)]">{c.chargeback_id}</Td>
                <Td>{REASON_LABELS[c.reason ?? ""] ?? c.reason}</Td>
                <Td align="right" className="font-mono">{formatINRFull(c.amount)}</Td>
                <Td align="right" className="font-mono">
                  <EvidenceBadge value={c.evidence_readiness} />
                </Td>
                <Td align="right" className="font-mono">{(c.win_probability * 100).toFixed(0)}%</Td>
                <Td align="right" className="font-mono">{formatINR(c.expected_recovery)}</Td>
                <Td align="right">
                  <span
                    className="font-mono text-[11px] font-medium px-2 py-0.5 rounded-full"
                    style={{
                      color: c.recommendation === "CONTEST" ? "var(--signal-safe)" : "var(--text-muted)",
                      background: c.recommendation === "CONTEST" ? "var(--signal-safe-dim)" : "var(--surface-raised)",
                    }}
                  >
                    {c.recommendation}
                  </span>
                </Td>
              </tr>
            ))}
          </tbody>
        </table>
      </Panel>
    </div>
  );
}

function Th({ children, align = "left" }: { children: React.ReactNode; align?: "left" | "right" }) {
  return (
    <th
      className={`px-4 py-2.5 text-[10px] font-mono uppercase tracking-wider text-[var(--text-muted)] font-medium ${
        align === "right" ? "text-right" : "text-left"
      }`}
    >
      {children}
    </th>
  );
}

function Td({
  children,
  align = "left",
  className = "",
}: {
  children: React.ReactNode;
  align?: "left" | "right";
  className?: string;
}) {
  return (
    <td className={`px-4 py-3 ${align === "right" ? "text-right" : "text-left"} ${className}`}>{children}</td>
  );
}

function EvidenceBadge({ value }: { value: number }) {
  const pct = Math.round(value * 100);
  const color = pct >= 75 ? "var(--signal-safe)" : pct >= 50 ? "var(--signal-amber)" : "var(--signal-danger)";
  return <span style={{ color }}>{pct}%</span>;
}
