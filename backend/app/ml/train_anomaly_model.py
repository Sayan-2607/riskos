"""
Train Module 2 (Anomaly Detection): Isolation Forest.

This model is trained UNSUPERVISED on the training split only (it never sees
labels), so it can flag transactions that look structurally unusual even if
they don't match previously-seen fraud patterns. It is combined with the
supervised fraud model at scoring time rather than used alone.
"""
import os
import json
import joblib
import pandas as pd
from sklearn.ensemble import IsolationForest

BASE = os.path.join(os.path.dirname(__file__), "..", "..")
DATA_PATH = os.path.join(BASE, "data", "transactions.csv")
MODEL_DIR = os.path.join(BASE, "app", "models")

NUMERIC_FEATURES = [
    "amount",
    "customer_transaction_count",
    "customer_average_amount",
    "amount_deviation",
    "time_since_previous_transaction_hr",
    "device_account_count",
    "ip_account_count",
    "transaction_velocity_24h",
    "account_age_days",
]


def main():
    df = pd.read_csv(DATA_PATH, parse_dates=["timestamp"]).sort_values("timestamp")
    n = len(df)
    train = df.iloc[:int(n * 0.70)]

    X_train = train[NUMERIC_FEATURES].fillna(0)

    model = IsolationForest(
        n_estimators=200,
        contamination="auto",
        random_state=42,
        n_jobs=-1,
    )
    model.fit(X_train)

    joblib.dump(model, os.path.join(MODEL_DIR, "anomaly_model.pkl"))
    with open(os.path.join(MODEL_DIR, "anomaly_model_features.json"), "w") as f:
        json.dump(NUMERIC_FEATURES, f, indent=2)

    # quick sanity check: anomaly score distribution on a held-out slice
    test = df.iloc[int(n * 0.85):]
    scores = model.decision_function(test[NUMERIC_FEATURES].fillna(0))
    print("Anomaly score stats on held-out slice:")
    print(pd.Series(scores).describe())
    print("Saved anomaly model to app/models/anomaly_model.pkl")


if __name__ == "__main__":
    main()
