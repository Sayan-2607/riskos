export const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

export type RiskAction = "APPROVE" | "MONITOR" | "VERIFY" | "REVIEW";

export interface TransactionScore {
  transaction_id: string;
  amount: number;
  risk_score: number;
  fraud_probability: number;
  anomaly_risk: number;
  cluster_risk: number;
  cluster_ids: string[];
  expected_loss: number;
  expected_loss_components: {
    fraud_component: number;
    chargeback_component: number;
    refund_component: number;
  };
  recommended_action: RiskAction;
  decision_rationale: string;
  intervention_cost: number;
  net_expected_benefit: number;
  raw?: {
    merchant_category: string;
    payment_method: string;
    customer_id: string;
    timestamp: string;
    segment_ground_truth?: string;
  };
}

export interface Contributor {
  feature: string;
  label: string;
  shap_value: number;
  direction: "increases" | "decreases";
  feature_value: unknown;
}

export interface CounterfactualScenario {
  scenario: string;
  risk_score_before: number;
  risk_score_after: number;
  delta: number;
}

export interface TransactionExplanation extends TransactionScore {
  explanation: string;
  top_contributors: Contributor[];
  counterfactual: CounterfactualScenario[];
}

export interface RiskCluster {
  cluster_id: string;
  accounts: number;
  transactions: number;
  devices: number;
  ip_ranges: number;
  exposure: number;
  risk_score: number;
  avg_account_age_days: number | null;
  avg_velocity_24h: number | null;
  shared_signals: {
    devices: number;
    ip_ranges: number;
    transactions_per_device: number;
  };
  customer_ids?: string[];
}

export interface ClusterDetail extends RiskCluster {
  sample_transactions: TransactionScore[];
  action_breakdown: Record<string, number>;
}

export interface ChargebackAnalysis {
  chargeback_id: string;
  transaction_id: string;
  amount: number;
  reason: string | null;
  evidence_readiness: number;
  evidence_breakdown: Record<string, number | null>;
  weakest_evidence_category: string;
  win_probability: number;
  expected_recovery: number;
  operational_cost: number;
  net_expected_value: number;
  recommendation: "CONTEST" | "ACCEPT";
}

export interface DashboardSummary {
  date: string;
  gmv: number;
  transactions: number;
  fraud_exposure: number;
  chargeback_exposure: number;
  refund_abuse_exposure: number;
  predicted_loss: number;
  active_clusters: number;
  top_clusters: RiskCluster[];
  model_metrics: {
    fraud_model_test: {
      precision: number;
      recall: number;
      f1: number;
      roc_auc: number;
      pr_auc: number;
      n: number;
      positive_rate: number;
      confusion_matrix: { labels: string[]; matrix: number[][] };
    };
    chargeback_model_test: {
      precision: number;
      recall: number;
      f1: number;
      roc_auc: number;
      n_chargebacks_total: number;
      test_win_rate_actual: number;
    };
  };
}

export interface DashboardMeta {
  data_source: string;
  note: string;
  n_transactions: number;
  n_customers: number;
  date_range: [string, string];
  fraud_model_test_metrics: DashboardSummary["model_metrics"]["fraud_model_test"];
  chargeback_model_test_metrics: DashboardSummary["model_metrics"]["chargeback_model_test"];
}

export interface TimeseriesPoint {
  date: string;
  gmv: number;
  transactions: number;
  fraud_amount: number;
}

async function apiFetch<T>(path: string, revalidateSeconds = 0): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    next: revalidateSeconds ? { revalidate: revalidateSeconds } : undefined,
    cache: revalidateSeconds ? undefined : "no-store",
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`API ${path} failed: ${res.status} ${text}`);
  }
  return res.json();
}

export const api = {
  dashboardSummary: () => apiFetch<DashboardSummary>("/api/dashboard/summary"),
  dashboardMeta: () => apiFetch<DashboardMeta>("/api/dashboard/meta"),
  timeseries: (days = 30) => apiFetch<{ days: TimeseriesPoint[] }>(`/api/dashboard/timeseries?days=${days}`),
  transactions: (params: { limit?: number; min_risk?: number; action?: string } = {}) => {
    const q = new URLSearchParams();
    if (params.limit) q.set("limit", String(params.limit));
    if (params.min_risk) q.set("min_risk", String(params.min_risk));
    if (params.action) q.set("action", params.action);
    return apiFetch<{ count: number; transactions: TransactionScore[] }>(`/api/risk/transactions?${q}`);
  },
  transaction: (id: string) => apiFetch<TransactionScore>(`/api/risk/transactions/${id}`),
  explain: (id: string) => apiFetch<TransactionExplanation>(`/api/risk/explain/${id}`),
  clusters: (limit = 20) => apiFetch<{ count: number; clusters: RiskCluster[] }>(`/api/risk/clusters?limit=${limit}`),
  cluster: (id: string) => apiFetch<ClusterDetail>(`/api/risk/clusters/${id}`),
  chargebacks: (limit = 50) => apiFetch<{ count: number; chargebacks: ChargebackAnalysis[] }>(`/api/chargeback/list?limit=${limit}`),
  chargeback: (txnId: string) => apiFetch<ChargebackAnalysis>(`/api/chargeback/analyze/${txnId}`),
};

export const ACTION_STYLE: Record<RiskAction, { color: string; dim: string; label: string }> = {
  APPROVE: { color: "var(--signal-safe)", dim: "var(--signal-safe-dim)", label: "Approve" },
  MONITOR: { color: "var(--signal-caution)", dim: "var(--signal-caution-dim)", label: "Monitor" },
  VERIFY: { color: "var(--signal-amber)", dim: "var(--signal-amber-dim)", label: "Verify" },
  REVIEW: { color: "var(--signal-danger)", dim: "var(--signal-danger-dim)", label: "Review" },
};

export function formatINR(amount: number): string {
  if (Math.abs(amount) >= 100000) {
    return `₹${(amount / 100000).toFixed(2)}L`;
  }
  if (Math.abs(amount) >= 1000) {
    return `₹${(amount / 1000).toFixed(1)}K`;
  }
  return `₹${amount.toFixed(0)}`;
}

export function formatINRFull(amount: number): string {
  return `₹${amount.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;
}
