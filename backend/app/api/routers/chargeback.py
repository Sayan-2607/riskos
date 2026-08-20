from fastapi import APIRouter, HTTPException, Query
from app.core.engine import get_engine

router = APIRouter(prefix="/api/chargeback", tags=["chargeback"])


@router.get("/list")
def list_chargebacks(limit: int = Query(50, le=500)):
    engine = get_engine()
    cb_df = engine.df[engine.df["chargeback"] == 1].sort_values("timestamp", ascending=False).head(limit)
    results = []
    for _, r in cb_df.iterrows():
        analysis = engine.analyze_chargeback(r["transaction_id"])
        if analysis and "error" not in analysis:
            results.append(analysis)
    return {"count": len(results), "chargebacks": results}


@router.get("/analyze/{transaction_id}")
def analyze(transaction_id: str):
    engine = get_engine()
    result = engine.analyze_chargeback(transaction_id)
    if result is None:
        raise HTTPException(404, f"Transaction {transaction_id} not found")
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result
