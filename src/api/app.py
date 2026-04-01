from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes import companies, postings, verticals, changes, alerts, hiring_impact

app = FastAPI(title="Frontier Job Posting Monitor", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(companies.router, prefix="/api")
app.include_router(postings.router, prefix="/api")
app.include_router(verticals.router, prefix="/api")
app.include_router(changes.router, prefix="/api")
app.include_router(alerts.router, prefix="/api")
app.include_router(hiring_impact.router, prefix="/api")


@app.get("/api/health")
def health():
    return {"status": "ok"}
