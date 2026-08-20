import Link from "next/link";
import { notFound } from "next/navigation";
import { api, formatINR } from "@/lib/api";
import { Panel, SectionHeader } from "@/components/ui";
import { RiskSpectrum, ActionBadge } from "@/components/RiskSpectrum";

export const dynamic = "force-dynamic";

export default async function ClusterPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  let cluster;
  try {
    cluster = await api.cluster(id);
  } catch {
    notFound();
  }
  if (!cluster) notFound();

  const totalActions = Object.values(cluster.action_breakdown).reduce((a, b) => a + b, 0) || 1;

  return (
    <div className="max-w-5xl mx-auto px-6 py-8 flex flex-col gap-6">
      <div className="flex items-center gap-2 text-[12px] font-mono text-[var(--text-muted)]">
        <Link href="/clusters" className="hover:text-[var(--text-primary)]">Risk Clusters</Link>
        <span>/</span>
        <span className="text-[var(--text-secondary)]">{cluster.cluster_id}</span>
      </div>

      <div className="flex items-start justify-between flex-wrap gap-4">
        <div>
          <div className="text-[11px] font-mono uppercase tracking-wider text-[var(--text-muted)] mb-1">
            Risk Cluster #{cluster.cluster_id}
          </div>
          <h1 className="font-display text-3xl font-bold tracking-tight">
            {cluster.accounts} linked accounts
          </h1>
        </div>
        <div className="text-right">
          <div className="text-[11px] font-mono text-[var(--text-muted)] uppercase">Risk Score</div>
          <div className="font-display text-3xl font-bold" style={{ color: "var(--signal-danger)" }}>
            {cluster.risk_score.toFixed(0)}
          </div>
        </div>
      </div>

      <RiskSpectrum score={cluster.risk_score} />

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <Panel className="p-4">
          <div className="text-[11px] font-mono text-[var(--text-muted)] uppercase">Transactions</div>
          <div className="font-display text-xl font-semibold">{cluster.transactions}</div>
        </Panel>
        <Panel className="p-4">
          <div className="text-[11px] font-mono text-[var(--text-muted)] uppercase">Devices</div>
          <div className="font-display text-xl font-semibold">{cluster.devices}</div>
        </Panel>
        <Panel className="p-4">
          <div className="text-[11px] font-mono text-[var(--text-muted)] uppercase">IP Ranges</div>
          <div className="font-display text-xl font-semibold">{cluster.ip_ranges}</div>
        </Panel>
        <Panel className="p-4">
          <div className="text-[11px] font-mono text-[var(--text-muted)] uppercase">Total Exposure</div>
          <div className="font-display text-xl font-semibold">{formatINR(cluster.exposure)}</div>
        </Panel>
      </div>

      <div>
        <SectionHeader eyebrow="Module 4" title="Recommended Action Breakdown" />
        <Panel className="p-5 flex flex-col gap-3">
          {Object.entries(cluster.action_breakdown).map(([action, count]) => (
            <div key={action} className="flex items-center gap-3">
              <div className="w-20">
                <ActionBadge action={action} />
              </div>
              <div className="flex-1 h-2 rounded-full bg-[var(--surface-raised)] overflow-hidden">
                <div
                  className="h-full rounded-full"
                  style={{
                    width: `${(count / totalActions) * 100}%`,
                    background:
                      action === "REVIEW"
                        ? "var(--signal-danger)"
                        : action === "VERIFY"
                        ? "var(--signal-amber)"
                        : action === "MONITOR"
                        ? "var(--signal-caution)"
                        : "var(--signal-safe)",
                  }}
                />
              </div>
              <span className="font-mono text-[12px] text-[var(--text-secondary)] w-16 text-right">
                {count} txns
              </span>
            </div>
          ))}
        </Panel>
      </div>

      <div>
        <SectionHeader eyebrow="Sample" title="Cluster Transactions" />
        <Panel className="overflow-hidden">
          <div className="divide-y divide-[var(--border)]">
            {cluster.sample_transactions.map((t) => (
              <Link key={t.transaction_id} href={`/transactions/${t.transaction_id}`}>
                <div className="px-4 py-3 hover:bg-[var(--surface-hover)] transition-colors cursor-pointer grid grid-cols-[1fr_auto] gap-3 items-center">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 mb-1">
                      <span className="font-mono text-[12px] text-[var(--text-secondary)] truncate">
                        {t.transaction_id}
                      </span>
                      <ActionBadge action={t.recommended_action} />
                    </div>
                    <RiskSpectrum score={t.risk_score} compact />
                  </div>
                  <div className="text-right">
                    <div className="font-mono text-[13px] font-semibold">{formatINR(t.amount)}</div>
                    <div className="font-mono text-[10px] text-[var(--text-muted)]">
                      loss ~{formatINR(t.expected_loss)}
                    </div>
                  </div>
                </div>
              </Link>
            ))}
          </div>
        </Panel>
      </div>
    </div>
  );
}
