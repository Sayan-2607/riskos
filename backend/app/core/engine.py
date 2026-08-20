"""
Central risk engine used by the API layer. Loads each trained model ONCE at
process start (not per-request) and exposes a single scoring entrypoint that
mirrors the pipeline in the design doc:

  features -> fraud model + anomaly model -> risk aggregator -> expected loss
  -> decision engine -> (on request) SHAP explanation
"""
import os
import json
import joblib
import numpy as np
import pandas as pd
from functools import lru_cache

from app.ml.decision_engine import expected_loss, decide_action, chargeback_recommendation, DEFAULT_COSTS
from app.ml.explainability import get_explainer
from app.ml import risk_graph as risk_graph_mod

BASE = os.path.join(os.path.dirname(__file__), "..", "..")
MODEL_DIR = os.path.join(BASE, "app", "models")
DATA_PATH = os.path.join(BASE, "data", "transactions.csv")


class RiskEngine:
    def __init__(self):
        self.fraud_model = joblib.load(os.path.join(MODEL_DIR, "fraud_model.pkl"))
        with open(os.path.join(MODEL_DIR, "fraud_model_features.json")) as f:
            self.fraud_features = json.load(f)

        self.anomaly_model = joblib.load(os.path.join(MODEL_DIR, "anomaly_model.pkl"))
        with open(os.path.join(MODEL_DIR, "anomaly_model_features.json")) as f:
            self.anomaly_features = json.load(f)

        self.chargeback_model = joblib.load(os.path.join(MODEL_DIR, "chargeback_model.pkl"))
        with open(os.path.join(MODEL_DIR, "chargeback_model_features.json")) as f:
            self.chargeback_features = json.load(f)

        with open(os.path.join(MODEL_DIR, "fraud_model_metrics.json")) as f:
            self.fraud_metrics = json.load(f)
        with open(os.path.join(MODEL_DIR, "chargeback_model_metrics.json")) as f:
            self.chargeback_metrics = json.load(f)

        self.explainer = get_explainer()

        print("Loading transaction dataset into memory...")
        self.df = pd.read_csv(DATA_PATH, parse_dates=["timestamp"], low_memory=False)
        self.df = self.df.sort_values("timestamp").reset_index(drop=True)
        print(f"Loaded {len(self.df)} transactions.")

        print("Computing risk clusters...")
        self.clusters = risk_graph_mod.detect_clusters(self.df, min_accounts=3)
        self._cluster_by_id = {c["cluster_id"]: c for c in self.clusters}
        self._cluster_by_customer = {}
        for c in self.clusters:
            for cid in c["customer_ids"]:
                self._cluster_by_customer.setdefault(cid, []).append(c["cluster_id"])
        print(f"Found {len(self.clusters)} clusters (>=3 linked accounts).")

    # ---------- feature prep ----------

    def _dummy_row(self, row: dict, dummy_prefix_cols: list, categorical_map: dict) -> dict:
        out = dict(row)
        for cat_col, val in categorical_map.items():
            for col in dummy_prefix_cols:
                if col.startswith(f"{cat_col}_"):
                    out[col] = 1 if col == f"{cat_col}_{val}" else 0
        return out

    def _fraud_feature_row(self, row: dict) -> dict:
        dummy_cols = [c for c in self.fraud_features if c.startswith(("merchant_category_", "payment_method_"))]
        return self._dummy_row(row, dummy_cols, {
            "merchant_category": row.get("merchant_category"),
            "payment_method": row.get("payment_method"),
        })

    # ---------- scoring ----------

    def score_transaction_row(self, row: dict, costs=DEFAULT_COSTS) -> dict:
        feat_row = self._fraud_feature_row(row)
        X_fraud = pd.DataFrame([{c: feat_row.get(c, 0) for c in self.fraud_features}])[self.fraud_features]
        fraud_proba = float(self.fraud_model.predict_proba(X_fraud)[0, 1])

        X_anom = pd.DataFrame([{c: row.get(c, 0) for c in self.anomaly_features}])[self.anomaly_features]
        anomaly_raw = float(self.anomaly_model.decision_function(X_anom)[0])
        # decision_function: lower = more anomalous. Convert to 0-1 "anomaly risk" (higher = more anomalous)
        anomaly_risk = float(np.clip((0.15 - anomaly_raw) / 0.30, 0, 1))

        cluster_ids = self._cluster_by_customer.get(row.get("customer_id"), [])
        cluster_risk = 0.0
        if cluster_ids:
            cluster_risk = max(self._cluster_by_id[cid]["risk_score"] for cid in cluster_ids) / 100.0

        # Risk aggregator: weighted blend of supervised fraud probability (primary signal),
        # unsupervised anomaly score (catches novel patterns), and graph cluster risk
        # (catches coordinated abuse the per-transaction model can't see alone).
        combined = 0.65 * fraud_proba + 0.20 * anomaly_risk + 0.15 * cluster_risk
        risk_score = round(combined * 100, 1)

        amount = float(row.get("amount", 0))
        loss = expected_loss(amount=amount, fraud_probability=fraud_proba, costs=costs)
        decision = decide_action(amount=amount, risk_score=risk_score, exp_loss=loss["expected_loss"], costs=costs)

        return {
            "transaction_id": row.get("transaction_id"),
            "amount": amount,
            "risk_score": risk_score,
            "fraud_probability": round(fraud_proba, 4),
            "anomaly_risk": round(anomaly_risk, 4),
            "cluster_risk": round(cluster_risk, 4),
            "cluster_ids": cluster_ids,
            "expected_loss": loss["expected_loss"],
            "expected_loss_components": loss["components"],
            "recommended_action": decision["action"],
            "decision_rationale": decision["rationale"],
            "intervention_cost": decision["intervention_cost"],
            "net_expected_benefit": decision["net_expected_benefit_if_intervened"],
        }, feat_row

    def score_by_transaction_id(self, txn_id: str, costs=DEFAULT_COSTS):
        match = self.df[self.df["transaction_id"] == txn_id]
        if match.empty:
            return None
        row = match.iloc[0].to_dict()
        score, feat_row = self.score_transaction_row(row, costs=costs)
        return score, row, feat_row

    def explain_transaction(self, txn_id: str):
        result = self.score_by_transaction_id(txn_id)
        if result is None:
            return None
        score, row, feat_row = result
        explanation = self.explainer.explain(feat_row)
        counterfactual = self.explainer.counterfactual(feat_row)
        return {**score, "explanation": explanation["explanation"],
                "top_contributors": explanation["top_contributors"],
                "counterfactual": counterfactual}

    def chargeback_win_probability(self, chargeback_row: dict) -> float:
        row = {**chargeback_row}
        reason = row.get("chargeback_reason")
        for c in self.chargeback_features:
            if c.startswith("reason_"):
                row[c] = 1 if c == f"reason_{reason}" else 0
        X = pd.DataFrame([{c: row.get(c, 0) for c in self.chargeback_features}])[self.chargeback_features]
        return float(self.chargeback_model.predict_proba(X)[0, 1])

    def analyze_chargeback(self, txn_id: str, costs=DEFAULT_COSTS):
        match = self.df[self.df["transaction_id"] == txn_id]
        if match.empty:
            return None
        row = match.iloc[0].to_dict()
        if not row.get("chargeback"):
            return {"error": "This transaction has no chargeback on file."}

        evidence_fields = {
            "evidence_payment_proof": row.get("evidence_payment_proof"),
            "evidence_authentication": row.get("evidence_authentication"),
            "evidence_order": row.get("evidence_order"),
            "evidence_delivery": row.get("evidence_delivery"),
            "evidence_communication": row.get("evidence_communication"),
        }
        evidence_readiness = float(np.nanmean(list(evidence_fields.values())))
        win_prob = self.chargeback_win_probability(row)
        rec = chargeback_recommendation(
            chargeback_amount=float(row["chargeback_amount"]),
            win_probability=win_prob,
            costs=costs,
        )
        weakest = min(evidence_fields, key=lambda k: (evidence_fields[k] if evidence_fields[k] == evidence_fields[k] else 1))
        return {
            "chargeback_id": f"CB-{txn_id.split('_')[-1]}",
            "transaction_id": txn_id,
            "amount": float(row["chargeback_amount"]),
            "reason": row.get("chargeback_reason"),
            "evidence_readiness": round(evidence_readiness, 3),
            "evidence_breakdown": {k: (round(v, 3) if v == v else None) for k, v in evidence_fields.items()},
            "weakest_evidence_category": weakest.replace("evidence_", ""),
            "win_probability": round(win_prob, 3),
            **rec,
        }

    # ---------- aggregate / dashboard ----------

    def dashboard_summary(self, day: str = None) -> dict:
        df = self.df
        if day:
            day_df = df[df["timestamp"].dt.date.astype(str) == day]
        else:
            last_day = df["timestamp"].max().date()
            day_df = df[df["timestamp"].dt.date == last_day]

        gmv = float(day_df["amount"].sum())
        fraud_exposure = float(day_df.loc[day_df["is_fraud"] == 1, "amount"].sum())
        chargeback_exposure = float(day_df.loc[day_df["chargeback"] == 1, "chargeback_amount"].sum())
        abuser_exposure = float(day_df.loc[day_df["segment"] == "abuser", "amount"].sum())

        top_clusters = sorted(self.clusters, key=lambda c: -c["risk_score"])[:5]

        return {
            "date": str(day_df["timestamp"].max().date()) if len(day_df) else day,
            "gmv": round(gmv, 2),
            "transactions": int(len(day_df)),
            "fraud_exposure": round(fraud_exposure, 2),
            "chargeback_exposure": round(chargeback_exposure, 2),
            "refund_abuse_exposure": round(abuser_exposure, 2),
            "predicted_loss": round(fraud_exposure + chargeback_exposure + abuser_exposure, 2),
            "active_clusters": len(self.clusters),
            "top_clusters": top_clusters,
            "model_metrics": {
                "fraud_model_test": self.fraud_metrics.get("test"),
                "chargeback_model_test": self.chargeback_metrics,
            },
        }


@lru_cache(maxsize=1)
def get_engine() -> RiskEngine:
    return RiskEngine()
