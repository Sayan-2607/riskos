import Link from "next/link";
import { notFound } from "next/navigation";
import { api, formatINR, formatINRFull } from "@/lib/api";
import { Panel, SectionHeader } from "@/components/ui";
import { RiskSpectrum, ActionBadge } from "@/components/RiskSpectrum";

export const dynamic = "force-dynamic";

export default async function TransactionPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  let data;
  try {
    data = await api.explain(id);
  } catch {
    notFound();
  }
  if (!data) notFound();

  const { fraud_component, chargeback_component, refund_component } = data.expected_loss_components;
  const total = data.expected_loss || 1;

  return (
    <div className="max-w-5xl mx-auto px-6 py-8 flex flex-col gap-6">
      <div className="flex items-center gap-2 text-[12px] font-mono text-[var(--text-muted)]">
        <Link href="/" className="hover:text-[var(--text-primary)]">Control Room</Link>
        <span>/</span>
        <span className="text-[var(--text-secondary)]">{data.transaction_id}</span>
      </div>

      <div className="flex items-start justify-between flex-wrap gap-4">
        <div>
          <div className="text-[11px] font-mono uppercase tracking-wider text-[var(--text-muted)] mb-1">
            Transaction #{data.transaction_id}
          </div>
          <h1 className="font-display text-3xl font-bold tracking-tight tabular-nums">
            {formatINRFull(data.amount)}
          </h1>
          {data.raw && (
            <p className="text-[13px] text-[var(--text-secondary)] mt-1">
              {data.raw.merchant_category} · {data.raw.payment_method} ·{" "}
              {new Date(data.raw.timestamp).toLocaleString("en-IN")}
            </p>
          )}
        </div>
        <ActionBadge action={data.recommended_action} />
      </div>

      <Panel className="p-5">
        <div className="flex items-center justify-between mb-2">
          <span className="text-[11px] font-mono uppercase tracking-wider text-[var(--text-muted)]">
            Risk Score
          </span>
          <span className="font-display text-2xl font-bold tabular-nums">{data.risk_score.toFixed(1)}</span>
        </div>
        <RiskSpectrum score={data.risk_score} />
      </Panel>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Panel className="p-4">
          <div className="text-[11px] font-mono text-[var(--text-muted)] uppercase mb-1">Fraud Probability</div>
          <div className="font-display text-xl font-semibold">{(data.fraud_probability * 100).toFixed(1)}%</div>
        </Panel>
        <Panel className="p-4">
          <div className="text-[11px] font-mono text-[var(--text-muted)] uppercase mb-1">Anomaly Signal</div>
          <div className="font-display text-xl font-semibold">{(data.anomaly_risk * 100).toFixed(1)}%</div>
        </Panel>
        <Panel className="p-4">
          <div className="text-[11px] font-mono text-[var(--text-muted)] uppercase mb-1">Cluster Risk</div>
          <div className="font-display text-xl font-semibold">
            {data.cluster_ids.length > 0 ? (
              <Link href={`/clusters/${data.cluster_ids[0]}`} className="text-[var(--signal-caution)] hover:underline">
                {data.cluster_ids.join(", ")}
              </Link>
            ) : (
              <span className="text-[var(--text-muted)]">none</span>
            )}
          </div>
        </Panel>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div>
          <SectionHeader eyebrow="Module 2 · Expected Loss Engine" title="Financial Exposure" />
          <Panel className="p-5 flex flex-col gap-3">
            <ExposureBar label="Fraud" value={fraud_component} total={total} color="var(--signal-danger)" />
            <ExposureBar label="Chargeback" value={chargeback_component} total={total} color="var(--signal-amber)" />
            <ExposureBar label="Refund abuse" value={refund_component} total={total} color="var(--signal-caution)" />
            <div className="h-px bg-[var(--border)] my-1" />
            <div className="flex justify-between items-center">
              <span className="text-[13px] font-medium">Total Expected Loss</span>
              <span className="font-mono font-semibold">{formatINRFull(data.expected_loss)}</span>
            </div>
          </Panel>
        </div>

        <div>
          <SectionHeader eyebrow="Module 4 · Decision Engine" title="Recommended Intervention" />
          <Panel className="p-5 flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <span className="text-[13px] text-[var(--text-secondary)]">Action</span>
              <ActionBadge action={data.recommended_action} />
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[13px] text-[var(--text-secondary)]">Intervention cost</span>
              <span className="font-mono text-[13px]">{formatINRFull(data.intervention_cost)}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[13px] text-[var(--text-secondary)]">Net expected benefit</span>
              <span className="font-mono text-[13px] font-semibold" style={{ color: "var(--signal-safe)" }}>
                {formatINRFull(data.net_expected_benefit)}
              </span>
            </div>
            <div className="h-px bg-[var(--border)] my-1" />
            <p className="text-[12px] text-[var(--text-secondary)] leading-relaxed">{data.decision_rationale}</p>
          </Panel>
        </div>
      </div>

      <div>
        <SectionHeader eyebrow="Module 7 · AI Risk Explainer" title="Why This Score" />
        <Panel className="p-5 flex flex-col gap-4">
          <p className="text-[14px] text-[var(--text-secondary)] leading-relaxed">{data.explanation}</p>
          <div className="flex flex-col gap-2">
            {data.top_contributors.map((c) => (
              <ContributorBar key={c.feature} contributor={c} />
            ))}
          </div>
        </Panel>
      </div>

      {data.counterfactual.length > 0 && (
        <div>
          <SectionHeader eyebrow="Counterfactual Risk Explanation" title="What Would Reduce This Risk" />
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {data.counterfactual.map((cf) => (
              <Panel key={cf.scenario} className="p-4">
                <p className="text-[13px] mb-3">{cf.scenario}</p>
                <div className="flex items-center gap-3">
                  <span className="font-mono text-[13px] text-[var(--text-muted)]">
                    {cf.risk_score_before.toFixed(0)}
                  </span>
                  <span className="text-[var(--text-muted)]">→</span>
                  <span
                    className="font-mono text-[15px] font-semibold"
                    style={{ color: cf.delta < 0 ? "var(--signal-safe)" : "var(--signal-danger)" }}
                  >
                    {cf.risk_score_after.toFixed(0)}
                  </span>
                  <span
                    className="font-mono text-[11px] ml-auto"
                    style={{ color: cf.delta < 0 ? "var(--signal-safe)" : "var(--signal-danger)" }}
                  >
                    {cf.delta > 0 ? "+" : ""}
                    {cf.delta.toFixed(1)}
                  </span>
                </div>
              </Panel>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function ExposureBar({ label, value, total, color }: { label: string; value: number; total: number; color: string }) {
  const pct = Math.max(0, Math.min(100, (value / total) * 100));
  return (
    <div>
      <div className="flex justify-between text-[12px] mb-1">
        <span className="text-[var(--text-secondary)]">{label}</span>
        <span className="font-mono">{formatINR(value)}</span>
      </div>
      <div className="h-1.5 rounded-full bg-[var(--surface-raised)] overflow-hidden">
        <div className="h-full rounded-full" style={{ width: `${pct}%`, background: color }} />
      </div>
    </div>
  );
}

function ContributorBar({
  contributor,
}: {
  contributor: { label: string; shap_value: number; direction: string; feature_value: unknown };
}) {
  const magnitude = Math.min(100, Math.abs(contributor.shap_value) * 20);
  const color = contributor.direction === "increases" ? "var(--signal-danger)" : "var(--signal-safe)";
  return (
    <div className="flex items-center gap-3">
      <span className="text-[12px] text-[var(--text-secondary)] w-64 shrink-0" title={contributor.label}>{contributor.label}</span>
      <div className="flex-1 h-1.5 rounded-full bg-[var(--surface-raised)] overflow-hidden">
        <div className="h-full rounded-full" style={{ width: `${magnitude}%`, background: color }} />
      </div>
      <span className="font-mono text-[11px] w-14 text-right" style={{ color }}>
        {contributor.direction === "increases" ? "+" : "−"}
        {Math.abs(contributor.shap_value).toFixed(2)}
      </span>
    </div>
  );
}
