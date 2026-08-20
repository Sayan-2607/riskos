from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from app.core.engine import get_engine

router = APIRouter(prefix="/api/risk", tags=["risk"])


@router.get("/transactions")
def list_transactions(
    limit: int = Query(50, le=500),
    min_risk: float = Query(0, ge=0, le=100),
    action: Optional[str] = None,
):
    engine = get_engine()
    df = engine.df.sort_values("timestamp", ascending=False).head(2000)  # cap scan for demo latency
    rows = []
    for _, r in df.iterrows():
        score, _ = engine.score_transaction_row(r.to_dict())
        if score["risk_score"] < min_risk:
            continue
        if action and score["recommended_action"] != action:
            continue
        rows.append(score)
        if len(rows) >= limit:
            break
    return {"count": len(rows), "transactions": rows}


@router.get("/transactions/{transaction_id}")
def get_transaction(transaction_id: str):
    engine = get_engine()
    result = engine.score_by_transaction_id(transaction_id)
    if result is None:
        raise HTTPException(404, f"Transaction {transaction_id} not found")
    score, row, _ = result
    return {**score, "raw": {
        "merchant_category": row.get("merchant_category"),
        "payment_method": row.get("payment_method"),
        "customer_id": row.get("customer_id"),
        "timestamp": str(row.get("timestamp")),
        "segment_ground_truth": row.get("segment"),  # exposed for demo/eval transparency only
    }}


@router.post("/score")
def score_transaction(payload: dict):
    """Score an arbitrary transaction payload not necessarily in the dataset.
    Expects the same feature keys used in training (see fraud_model_features.json);
    missing fields default to 0."""
    engine = get_engine()
    score, _ = engine.score_transaction_row(payload)
    return score


@router.get("/explain/{transaction_id}")
def explain_transaction(transaction_id: str):
    engine = get_engine()
    result = engine.explain_transaction(transaction_id)
    if result is None:
        raise HTTPException(404, f"Transaction {transaction_id} not found")
    return result


@router.get("/clusters")
def get_clusters(limit: int = 20):
    engine = get_engine()
    clusters = sorted(engine.clusters, key=lambda c: -c["risk_score"])[:limit]
    return {"count": len(clusters), "clusters": clusters}


@router.get("/clusters/{cluster_id}")
def get_cluster(cluster_id: str):
    engine = get_engine()
    cluster = engine._cluster_by_id.get(cluster_id)
    if cluster is None:
        raise HTTPException(404, f"Cluster {cluster_id} not found")
    # attach a sample of transactions in this cluster with per-txn recommended action
    sample_txns = engine.df[engine.df["customer_id"].isin(cluster["customer_ids"])].head(50)
    scored = []
    for _, r in sample_txns.iterrows():
        s, _ = engine.score_transaction_row(r.to_dict())
        scored.append(s)
    action_counts = {}
    for s in scored:
        action_counts[s["recommended_action"]] = action_counts.get(s["recommended_action"], 0) + 1
    return {**cluster, "sample_transactions": scored, "action_breakdown": action_counts}
