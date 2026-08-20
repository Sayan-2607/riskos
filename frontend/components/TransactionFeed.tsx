"use client";

import { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import { api, TransactionScore, formatINR, RiskAction } from "@/lib/api";
import { Panel } from "@/components/ui";
import { RiskSpectrum, ActionBadge } from "@/components/RiskSpectrum";

const ACTIONS: (RiskAction | "ALL")[] = ["ALL", "REVIEW", "VERIFY", "MONITOR", "APPROVE"];

export function TransactionFeed({ initialMinRisk = 0 }: { initialMinRisk?: number }) {
  const [txns, setTxns] = useState<TransactionScore[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [action, setAction] = useState<RiskAction | "ALL">("ALL");

  const load = useCallback(() => {
    setLoading(true);
    api
      .transactions({ limit: 12, min_risk: initialMinRisk, action: action === "ALL" ? undefined : action })
      .then((res) => {
        setTxns(res.transactions);
        setError(null);
      })
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load"))
      .finally(() => setLoading(false));
  }, [action, initialMinRisk]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <Panel className="overflow-hidden">
      <div className="flex items-center gap-1 px-3 py-2 border-b border-[var(--border)] bg-[var(--surface-raised)]">
        {ACTIONS.map((a) => (
          <button
            key={a}
            onClick={() => setAction(a)}
            className={`px-2.5 py-1 rounded-md text-[11px] font-mono transition-colors ${
              action === a
                ? "bg-[var(--surface-hover)] text-[var(--text-primary)]"
                : "text-[var(--text-muted)] hover:text-[var(--text-secondary)]"
            }`}
          >
            {a}
          </button>
        ))}
        <button
          onClick={load}
          className="ml-auto px-2.5 py-1 rounded-md text-[11px] font-mono text-[var(--signal-caution)] hover:bg-[var(--surface-hover)]"
        >
          refresh
        </button>
      </div>

      {error && (
        <div className="px-4 py-6 text-[12px] text-[var(--signal-danger)] font-mono">{error}</div>
      )}

      {!error && loading && (
        <div className="px-4 py-8 text-center text-[12px] text-[var(--text-muted)] font-mono">
          scanning transactions…
        </div>
      )}

      {!error && !loading && txns.length === 0 && (
        <div className="px-4 py-8 text-center text-[12px] text-[var(--text-muted)] font-mono">
          No transactions match this filter.
        </div>
      )}

      <div className="divide-y divide-[var(--border)]">
        {txns.map((t) => (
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
  );
}
