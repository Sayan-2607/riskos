"""
Module 7: AI Risk Explainer.

Uses SHAP TreeExplainer on the trained XGBoost fraud model to produce
feature-attribution explanations, then renders them as plain-language
sentences. The explanation is derived entirely from real SHAP values and
feature data - no LLM is used to invent or guess a reason, consistent
with the design doc's requirement that explanations come from model
evidence, not free generation.

Also implements a simple counterfactual: for a small set of actionable
features (new_device_flag, account_age_days, amount), re-score the
transaction under a hypothetical change and report the resulting risk
score, so the merchant sees what would reduce risk.
"""
import os
import json
import joblib
import shap
import numpy as np
import pandas as pd

BASE = os.path.join(os.path.dirname(__file__), "..", "..")
MODEL_DIR = os.path.join(BASE, "app", "models")

FEATURE_LABELS = {
    "amount": "Transaction amount",
    "customer_transaction_count": "Customer's prior transaction count",
    "customer_average_amount": "Customer's average spend",
    "amount_deviation": "Deviation from customer's normal spend",
    "time_since_previous_transaction_hr": "Time since previous transaction",
    "previous_chargebacks": "Prior chargebacks on this account",
    "previous_refunds": "Prior refunds on this account",
    "device_account_count": "Accounts sharing this device",
    "ip_account_count": "Accounts sharing this IP",
    "new_device_flag": "New/unrecognized device",
    "account_age_days": "Account age",
    "transaction_hour": "Hour of day",
    "transaction_day_of_week": "Day of week",
    "transaction_velocity_24h": "Transactions in last 24h",
}


class RiskExplainer:
    def __init__(self):
        self.model = joblib.load(os.path.join(MODEL_DIR, "fraud_model.pkl"))
        with open(os.path.join(MODEL_DIR, "fraud_model_features.json")) as f:
            self.feature_cols = json.load(f)
        self.explainer = shap.TreeExplainer(self.model)

    def _row_to_frame(self, feature_row: dict) -> pd.DataFrame:
        row = {c: feature_row.get(c, 0) for c in self.feature_cols}
        return pd.DataFrame([row])[self.feature_cols]

    def explain(self, feature_row: dict, top_n: int = 5) -> dict:
        X = self._row_to_frame(feature_row)
        proba = float(self.model.predict_proba(X)[0, 1])
        shap_values = self.explainer.shap_values(X)
        if isinstance(shap_values, list):
            shap_values = shap_values[1]
        contributions = list(zip(self.feature_cols, shap_values[0]))
        contributions.sort(key=lambda x: -abs(x[1]))
        top = contributions[:top_n]

        formatted = []
        for feat, val in top:
            label = FEATURE_LABELS.get(feat, feat)
            direction = "increases" if val > 0 else "decreases"
            formatted.append({
                "feature": feat,
                "label": label,
                "shap_value": round(float(val), 4),
                "direction": direction,
                "feature_value": feature_row.get(feat),
            })

        narrative = self._build_narrative(formatted, proba)
        return {
            "fraud_probability": round(proba, 4),
            "top_contributors": formatted,
            "explanation": narrative,
        }

    def _build_narrative(self, contributors, proba):
        risk_word = "high" if proba > 0.7 else ("moderate" if proba > 0.35 else "low")
        increasing = [c for c in contributors if c["direction"] == "increases"][:3]
        if not increasing:
            return f"This transaction has {risk_word} estimated risk with no single dominant risk driver."
        reasons = [c["label"].lower() for c in increasing]
        if len(reasons) == 1:
            reason_text = reasons[0]
        elif len(reasons) == 2:
            reason_text = f"{reasons[0]} and {reasons[1]}"
        else:
            reason_text = f"{reasons[0]}, {reasons[1]}, and {reasons[2]}"
        return (
            f"This transaction has {risk_word} estimated risk, driven primarily by {reason_text}. "
            f"The recommended action reflects a comparison of estimated financial exposure against "
            f"the cost of intervening, not the risk score alone."
        )

    def counterfactual(self, feature_row: dict) -> list:
        """Re-score under a few hypothetical, actionable changes."""
        base_X = self._row_to_frame(feature_row)
        base_proba = float(self.model.predict_proba(base_X)[0, 1])
        scenarios = []

        hypotheticals = []
        if feature_row.get("new_device_flag", 0) == 1:
            hypotheticals.append(("Customer verified on a recognized device", {"new_device_flag": 0, "device_account_count": 0}))
        if feature_row.get("account_age_days", 0) < 30:
            hypotheticals.append(("Account has 90+ days of history", {"account_age_days": 90}))
        if feature_row.get("amount_deviation", 0) > 0.5:
            hypotheticals.append(("Amount reduced to customer's typical spend", {"amount_deviation": 0.05}))
        if feature_row.get("transaction_velocity_24h", 0) > 3:
            hypotheticals.append(("Velocity reduced (no rapid repeat transactions)", {"transaction_velocity_24h": 1}))

        for label, changes in hypotheticals:
            modified = {**feature_row, **changes}
            X = self._row_to_frame(modified)
            new_proba = float(self.model.predict_proba(X)[0, 1])
            scenarios.append({
                "scenario": label,
                "risk_score_before": round(base_proba * 100, 1),
                "risk_score_after": round(new_proba * 100, 1),
                "delta": round((new_proba - base_proba) * 100, 1),
            })

        scenarios.sort(key=lambda s: s["delta"])
        return scenarios


_explainer_singleton = None


def get_explainer() -> RiskExplainer:
    global _explainer_singleton
    if _explainer_singleton is None:
        _explainer_singleton = RiskExplainer()
    return _explainer_singleton
