from fastapi import APIRouter, Query
from typing import Optional
from app.core.engine import get_engine

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/summary")
def summary(day: Optional[str] = Query(None, description="YYYY-MM-DD, defaults to latest day in dataset")):
    engine = get_engine()
    return engine.dashboard_summary(day=day)


@router.get("/timeseries")
def timeseries(days: int = Query(30, le=120)):
    engine = get_engine()
    df = engine.df.copy()
    df["date"] = df["timestamp"].dt.date.astype(str)
    df["fraud_amount"] = df["amount"].where(df["is_fraud"] == 1, 0)

    grp = df.groupby("date").agg(
        gmv=("amount", "sum"),
        transactions=("transaction_id", "count"),
        fraud_amount=("fraud_amount", "sum"),
    ).reset_index()

    grp = grp.tail(days)
    return {"days": grp.to_dict(orient="records")}


@router.get("/meta")
def meta():
    """Dataset + model provenance, so the UI can be transparent that this
    runs on synthetic data rather than implying real merchant history."""
    engine = get_engine()
    return {
        "data_source": "synthetic",
        "note": "This deployment runs on a synthetic transaction dataset generated for "
                "demonstration purposes. Metrics reflect performance on that synthetic "
                "held-out test set, not real merchant outcomes.",
        "n_transactions": int(len(engine.df)),
        "n_customers": int(engine.df["customer_id"].nunique()),
        "date_range": [str(engine.df["timestamp"].min()), str(engine.df["timestamp"].max())],
        "fraud_model_test_metrics": engine.fraud_metrics.get("test"),
        "chargeback_model_test_metrics": engine.chargeback_metrics,
    }
