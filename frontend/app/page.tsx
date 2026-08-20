import Link from "next/link";
import { api, formatINR, formatINRFull } from "@/lib/api";
import { Panel, StatCard, SectionHeader } from "@/components/ui";
import { RiskSpectrum, ActionBadge } from "@/components/RiskSpectrum";
import { TransactionFeed } from "@/components/TransactionFeed";
import { ExposureChart } from "@/components/ExposureChart";

export const dynamic = "force-dynamic";

export default async function DashboardPage() {
  let summary, meta, series;
  let loadError: string | null = null;

  try {
    [summary, meta, series] = await Promise.all([
      api.dashboardSummary(),
      api.dashboardMeta(),
      api.timeseries(30),
    ]);
  } catch (e) {
    loadError = e instanceof Error ? e.message : "Unknown error";
  }

  if (loadError || !summary || !meta) {
    return (
      <div className="max-w-2xl mx-auto px-6 py-24 text-center">
        <div className="font-mono text-[var(--signal-danger)] text-sm mb-3">
          BACKEND UNREACHABLE
        </div>
        <h1 className="font-display text-xl font-semibold mb-2">Can&apos;t reach the RISKOS API</h1>
        <p className="text-[var(--text-secondary)] text-sm mb-1">
          Make sure the FastAPI backend is running at{" "}
          <code className="font-mono text-[var(--text-primary)]">
            {process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000"}
          </code>
          .
        </p>
        <p className="text-[var(--text-muted)] text-xs mt-4 font-mono">{loadError}</p>
      </div>
    );
  }

  const fm = summary.model_metrics.fraud_model_test;
  const cm = summary.model_metrics.chargeback_model_test;

  return (
    <div className="max-w-7xl mx-auto px-6 py-8 flex flex-col gap-8">
      {/* Data provenance banner - honesty over demo polish */}
      <div className="rounded-lg border border-[var(--border-bright)] bg-[var(--surface-raised)] px-4 py-2.5 text-[12px] text-[var(--text-secondary)] flex items-center gap-2">
        <span className="font-mono text-[var(--signal-amber)] font-medium">SYNTHETIC DATA</span>
        <span>
          {meta.n_transactions.toLocaleString("en-IN")} transactions ·{" "}
          {meta.n_customers.toLocaleString("en-IN")} customers · metrics below are real
          held-out test results on generated demo data, not production merchant outcomes.
        </span>
      </div>

      <div>
        <div className="text-[11px] font-mono uppercase tracking-wider text-[var(--text-muted)] mb-1">
          {summary.date} · live snapshot
        </div>
        <h1 className="font-display text-3xl font-bold tracking-tight">Merchant Risk Control Room</h1>
      </div>

      {/* Hero stats */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard label="Today's GMV" value={formatINR(summary.gmv)} sub={`${summary.transactions.toLocaleString("en-IN")} transactions`} />
        <StatCard
          label="Predicted Loss"
          value={formatINR(summary.predicted_loss)}
          sub={`${((summary.predicted_loss / Math.max(summary.gmv, 1)) * 100).toFixed(2)}% of GMV`}
          accent="var(--signal-danger)"
        />
        <StatCard label="Fraud Exposure" value={formatINR(summary.fraud_exposure)} accent="var(--signal-amber)" />
        <StatCard label="Active Risk Clusters" value={String(summary.active_clusters)} sub="≥3 linked accounts" accent="var(--signal-caution)" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2">
          <SectionHeader eyebrow="Exposure over time" title="Fraud Exposure vs GMV" />
          <Panel className="p-4">
            <ExposureChart data={series?.days ?? []} />
          </Panel>
        </div>

        <div>
          <SectionHeader eyebrow="Module 1 & 5" title="Model Performance" />
          <Panel className="p-4 flex flex-col gap-4">
            <div>
              <div className="text-[11px] font-mono text-[var(--text-muted)] mb-2 uppercase tracking-wide">
                Fraud Model — Held-out Test
              </div>
              <div className="grid grid-cols-2 gap-3">
                <Metric label="Precision" value={`${(fm.precision * 100).toFixed(1)}%`} />
                <Metric label="Recall" value={`${(fm.recall * 100).toFixed(1)}%`} />
                <Metric label="ROC-AUC" value={fm.roc_auc.toFixed(3)} />
                <Metric label="PR-AUC" value={fm.pr_auc.toFixed(3)} />
              </div>
              <p className="text-[11px] text-[var(--text-muted)] mt-2 leading-relaxed">
                Precision reflects severe class imbalance in the {fm.n.toLocaleString("en-IN")}-transaction
                held-out set ({(fm.positive_rate * 100).toFixed(2)}% fraud rate) — recall is prioritized so
                the decision engine, not the classifier, absorbs the false-positive cost via cheap
                interventions (Verify) rather than hard blocks.
              </p>
            </div>
            <div className="h-px bg-[var(--border)]" />
            <div>
              <div className="text-[11px] font-mono text-[var(--text-muted)] mb-2 uppercase tracking-wide">
                Chargeback Win Model — Held-out Test
              </div>
              <div className="grid grid-cols-2 gap-3">
                <Metric label="Precision" value={`${(cm.precision * 100).toFixed(1)}%`} />
                <Metric label="Recall" value={`${(cm.recall * 100).toFixed(1)}%`} />
                <Metric label="ROC-AUC" value={cm.roc_auc.toFixed(3)} />
                <Metric label="N chargebacks" value={cm.n_chargebacks_total.toLocaleString("en-IN")} />
              </div>
            </div>
          </Panel>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2">
          <SectionHeader
            eyebrow="Module 1, 2 & 3 · live scoring"
            title="Highest-Risk Transactions"
            right={
              <Link href="/clusters" className="text-[12px] text-[var(--signal-caution)] hover:underline font-mono">
                view all clusters →
              </Link>
            }
          />
          <TransactionFeed initialMinRisk={50} />
        </div>

        <div>
          <SectionHeader eyebrow="Module 3" title="Top Risk Clusters" />
          <div className="flex flex-col gap-3">
            {summary.top_clusters.slice(0, 5).map((c) => (
              <Link key={c.cluster_id} href={`/clusters/${c.cluster_id}`}>
                <Panel className="p-4 hover:border-[var(--border-bright)] hover:bg-[var(--surface-hover)] transition-colors cursor-pointer">
                  <div className="flex items-center justify-between mb-2">
                    <span className="font-mono text-[13px] font-medium">{c.cluster_id}</span>
                    <span className="font-mono text-[13px] font-semibold" style={{ color: "var(--signal-danger)" }}>
                      {c.risk_score.toFixed(0)}
                    </span>
                  </div>
                  <RiskSpectrum score={c.risk_score} compact />
                  <div className="flex justify-between mt-3 text-[11px] text-[var(--text-secondary)] font-mono">
                    <span>{c.accounts} accounts</span>
                    <span>{c.devices} devices</span>
                    <span>{formatINR(c.exposure)}</span>
                  </div>
                </Panel>
              </Link>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <div className="text-[10px] text-[var(--text-muted)] font-mono uppercase">{label}</div>
      <div className="font-display text-lg font-semibold tabular-nums">{value}</div>
    </div>
  );
}
