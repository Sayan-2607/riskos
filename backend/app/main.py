import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routers import risk, chargeback, dashboard
from app.core.engine import get_engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Force the (lru_cache'd) engine to build now, during server boot, instead
    # of lazily inside whichever request happens to be first. RiskEngine.__init__
    # loads 3 pickled models, ~115k transaction rows, and runs graph clustering —
    # that's too slow to do inside a single HTTP request's timeout window,
    # especially right after a Render free-tier cold start.
    start = time.time()
    get_engine()
    print(f"Engine warmed up in {time.time() - start:.1f}s")
    yield


app = FastAPI(
    title="RISKOS API",
    description="AI Merchant Loss Intelligence & Response Engine — runs on a synthetic "
                "demo dataset. See /api/dashboard/meta for data provenance and real "
                "held-out model metrics.",
    version="0.1.0",
    lifespan=lifespan,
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