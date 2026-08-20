import Link from "next/link";
import { api, formatINR } from "@/lib/api";
import { Panel } from "@/components/ui";
import { RiskSpectrum } from "@/components/RiskSpectrum";

export const dynamic = "force-dynamic";

export default async function ClustersPage() {
  const { clusters } = await api.clusters(50);

  return (
    <div className="max-w-6xl mx-auto px-6 py-8 flex flex-col gap-6">
      <div>
        <div className="text-[11px] font-mono uppercase tracking-wider text-[var(--text-muted)] mb-1">
          Module 3 · Coordinated Abuse Ring Sentinel
        </div>
        <h1 className="font-display text-3xl font-bold tracking-tight">Risk Clusters</h1>
        <p className="text-[13px] text-[var(--text-secondary)] mt-1 max-w-2xl">
          Behavioral clusters of customer accounts sharing devices or IP ranges beyond what
          normal household/office sharing would explain. These are reported as high-risk
          clusters for review — not an automatic fraud verdict.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {clusters.map((c) => (
          <Link key={c.cluster_id} href={`/clusters/${c.cluster_id}`}>
            <Panel className="p-5 h-full hover:border-[var(--border-bright)] hover:bg-[var(--surface-hover)] transition-colors cursor-pointer flex flex-col gap-3">
              <div className="flex items-center justify-between">
                <span className="font-mono text-[14px] font-medium">{c.cluster_id}</span>
                <span
                  className="font-display text-xl font-bold tabular-nums"
                  style={{ color: c.risk_score > 60 ? "var(--signal-danger)" : "var(--signal-amber)" }}
                >
                  {c.risk_score.toFixed(0)}
                </span>
              </div>
              <RiskSpectrum score={c.risk_score} compact />
              <div className="grid grid-cols-2 gap-2 text-[12px] font-mono text-[var(--text-secondary)] mt-1">
                <span>{c.accounts} accounts</span>
                <span>{c.transactions} txns</span>
                <span>{c.devices} devices</span>
                <span>{c.ip_ranges} IP ranges</span>
              </div>
              <div className="flex justify-between items-baseline mt-1 pt-2 border-t border-[var(--border)]">
                <span className="text-[11px] text-[var(--text-muted)]">exposure</span>
                <span className="font-mono text-[14px] font-semibold">{formatINR(c.exposure)}</span>
              </div>
            </Panel>
          </Link>
        ))}
      </div>
    </div>
  );
}
