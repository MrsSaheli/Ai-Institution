from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import chat, dashboard, vapi
from app.store import store

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Adamas University AI Admission Counsellor", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins or ["*"], allow_origin_regex=r"https://.*\.vercel\.app",
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(chat.router)
app.include_router(vapi.router)
app.include_router(dashboard.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "store": store.kind}
