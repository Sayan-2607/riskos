"""
Train Module 5 (Chargeback Intelligence): predicts P(successful representment)
given chargeback reason, evidence completeness, and transaction context.

Trained only on rows where chargeback == 1 (chargeback_won is defined there).
Time-ordered split, same discipline as the fraud model.
"""
import os
import json
import joblib
import pandas as pd
from xgboost import XGBClassifier
from sklearn.metrics import precision_score, recall_score, f1_score, roc_auc_score

BASE = os.path.join(os.path.dirname(__file__), "..", "..")
DATA_PATH = os.path.join(BASE, "data", "transactions.csv")
MODEL_DIR = os.path.join(BASE, "app", "models")

NUMERIC_FEATURES = [
    "chargeback_amount",
    "evidence_payment_proof",
    "evidence_authentication",
    "evidence_order",
    "evidence_delivery",
    "evidence_communication",
    "previous_chargebacks",
    "account_age_days",
]
REASON_COL = "chargeback_reason"
TARGET = "chargeback_won"


def main():
    df = pd.read_csv(DATA_PATH, parse_dates=["timestamp"]).sort_values("timestamp")
    cb = df[df["chargeback"] == 1].copy()
    cb = pd.get_dummies(cb, columns=[REASON_COL], prefix="reason")
    reason_cols = [c for c in cb.columns if c.startswith("reason_")]
    feature_cols = NUMERIC_FEATURES + reason_cols

    n = len(cb)
    train = cb.iloc[:int(n * 0.70)]
    test = cb.iloc[int(n * 0.85):]

    X_train, y_train = train[feature_cols].fillna(0), train[TARGET].astype(int)
    X_test, y_test = test[feature_cols].fillna(0), test[TARGET].astype(int)

    model = XGBClassifier(
        n_estimators=200, max_depth=3, learning_rate=0.08,
        subsample=0.9, colsample_bytree=0.9, random_state=42, eval_metric="logloss",
    )
    model.fit(X_train, y_train)

    proba = model.predict_proba(X_test)[:, 1]
    preds = (proba >= 0.5).astype(int)
    metrics = {
        "n_chargebacks_total": int(n),
        "n_test": int(len(y_test)),
        "test_win_rate_actual": float(y_test.mean()),
        "precision": float(precision_score(y_test, preds, zero_division=0)),
        "recall": float(recall_score(y_test, preds, zero_division=0)),
        "f1": float(f1_score(y_test, preds, zero_division=0)),
        "roc_auc": float(roc_auc_score(y_test, proba)) if y_test.nunique() > 1 else None,
    }
    print(json.dumps(metrics, indent=2))

    joblib.dump(model, os.path.join(MODEL_DIR, "chargeback_model.pkl"))
    with open(os.path.join(MODEL_DIR, "chargeback_model_features.json"), "w") as f:
        json.dump(feature_cols, f, indent=2)
    with open(os.path.join(MODEL_DIR, "chargeback_model_metrics.json"), "w") as f:
        json.dump(metrics, f, indent=2)
    print("Saved chargeback model to app/models/chargeback_model.pkl")


if __name__ == "__main__":
    main()
