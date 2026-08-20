from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routers import risk, chargeback, dashboard

app = FastAPI(
    title="RISKOS API",
    description="AI Merchant Loss Intelligence & Response Engine — runs on a synthetic "
                "demo dataset. See /api/dashboard/meta for data provenance and real "
                "held-out model metrics.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(risk.router)
app.include_router(chargeback.router)
app.include_router(dashboard.router)


@app.get("/")
def root():
    return {
        "service": "RISKOS",
        "status": "ok",
        "docs": "/docs",
        "note": "Synthetic demo dataset — see /api/dashboard/meta",
    }


@app.get("/api/health")
def health():
    return {"status": "ok"}
