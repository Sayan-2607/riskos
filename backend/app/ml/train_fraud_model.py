"""
Train Module 1 (Transaction Risk Engine): XGBoost fraud classifier.

Split strategy: chronological, NOT random.
  Train:      first 70% of transactions by time
  Validation: next 15%
  Test:       final 15% (held out, touched only for final reporting)

This matters for financial ML: a random split lets the model see "future"
customer behavior while scoring "past" transactions, which inflates
reported performance in a way that will not hold up in production.
"""
import os
import json
import joblib
import numpy as np
import pandas as pd
from xgboost import XGBClassifier
from sklearn.metrics import (
    precision_score, recall_score, f1_score, roc_auc_score,
    average_precision_score, confusion_matrix
)

BASE = os.path.join(os.path.dirname(__file__), "..", "..")
DATA_PATH = os.path.join(BASE, "data", "transactions.csv")
MODEL_DIR = os.path.join(BASE, "app", "models")
os.makedirs(MODEL_DIR, exist_ok=True)

FEATURES = [
    "amount",
    "customer_transaction_count",
    "customer_average_amount",
    "amount_deviation",
    "time_since_previous_transaction_hr",
    "previous_chargebacks",
    "previous_refunds",
    "device_account_count",
    "ip_account_count",
    "new_device_flag",
    "account_age_days",
    "transaction_hour",
    "transaction_day_of_week",
    "transaction_velocity_24h",
]
CATEGORICAL = ["merchant_category", "payment_method"]
TARGET = "is_fraud"


def load_and_split():
    df = pd.read_csv(DATA_PATH, parse_dates=["timestamp"])
    df = df.sort_values("timestamp").reset_index(drop=True)

    df = pd.get_dummies(df, columns=CATEGORICAL, prefix=CATEGORICAL)
    dummy_cols = [c for c in df.columns if c.startswith(tuple(f"{c_}_" for c_ in CATEGORICAL))]
    feature_cols = FEATURES + dummy_cols

    n = len(df)
    train_end = int(n * 0.70)
    val_end = int(n * 0.85)

    train = df.iloc[:train_end]
    val = df.iloc[train_end:val_end]
    test = df.iloc[val_end:]

    return train, val, test, feature_cols


def evaluate(model, X, y, label):
    proba = model.predict_proba(X)[:, 1]
    preds = (proba >= 0.5).astype(int)
    metrics = {
        "n": int(len(y)),
        "positive_rate": float(y.mean()),
        "precision": float(precision_score(y, preds, zero_division=0)),
        "recall": float(recall_score(y, preds, zero_division=0)),
        "f1": float(f1_score(y, preds, zero_division=0)),
        "roc_auc": float(roc_auc_score(y, proba)) if y.nunique() > 1 else None,
        "pr_auc": float(average_precision_score(y, proba)) if y.nunique() > 1 else None,
    }
    cm = confusion_matrix(y, preds).tolist()
    metrics["confusion_matrix"] = {"labels": ["legit", "fraud"], "matrix": cm}
    print(f"\n[{label}] n={metrics['n']} fraud_rate={metrics['positive_rate']:.4f}")
    print(f"  precision={metrics['precision']:.3f} recall={metrics['recall']:.3f} "
          f"f1={metrics['f1']:.3f} roc_auc={metrics['roc_auc']:.3f} pr_auc={metrics['pr_auc']:.3f}")
    return metrics


def main():
    train, val, test, feature_cols = load_and_split()

    X_train, y_train = train[feature_cols].fillna(0), train[TARGET]
    X_val, y_val = val[feature_cols].fillna(0), val[TARGET]
    X_test, y_test = test[feature_cols].fillna(0), test[TARGET]

    scale_pos_weight = (y_train == 0).sum() / max((y_train == 1).sum(), 1)

    model = XGBClassifier(
        n_estimators=300,
        max_depth=4,
        learning_rate=0.05,
        subsample=0.85,
        colsample_bytree=0.85,
        scale_pos_weight=scale_pos_weight,
        eval_metric="aucpr",
        random_state=42,
    )
    model.fit(X_train, y_train, eval_set=[(X_val, y_val)], verbose=False)

    val_metrics = evaluate(model, X_val, y_val, "VALIDATION")
    test_metrics = evaluate(model, X_test, y_test, "HELD-OUT TEST (final, untouched during tuning)")

    joblib.dump(model, os.path.join(MODEL_DIR, "fraud_model.pkl"))
    with open(os.path.join(MODEL_DIR, "fraud_model_features.json"), "w") as f:
        json.dump(feature_cols, f, indent=2)
    with open(os.path.join(MODEL_DIR, "fraud_model_metrics.json"), "w") as f:
        json.dump({"validation": val_metrics, "test": test_metrics}, f, indent=2)

    print("\nSaved model, feature list, and REAL (not fabricated) metrics to app/models/")


if __name__ == "__main__":
    main()
