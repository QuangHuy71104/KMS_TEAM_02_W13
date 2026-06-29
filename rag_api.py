"""
HTTP API for the KMS RAG engine.

Odoo calls this service from inside the Docker network. Streamlit remains the
standalone demo UI, while this API is the internal employee assistant endpoint.
"""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from threading import Lock

from fastapi import FastAPI
from pydantic import BaseModel, Field

from rag_engine import (
    DEFAULT_TEMPERATURE,
    DEFAULT_TOP_K,
    FALLBACK_ANSWER,
    VALID_ROLES,
    ask,
    resolve_persist_dir,
)


app = FastAPI(title="KMS Team 02 RAG API", version="17.0.1.0.0")
RAG_LOCK = Lock()


class AskRequest(BaseModel):
    question: str = Field(default="", max_length=4000)
    user_role: str = "public"
    top_k: int = DEFAULT_TOP_K
    temperature: float = DEFAULT_TEMPERATURE
    provider: str | None = None
    model: str | None = None


def _clamp_top_k(value: int) -> int:
    return max(1, min(int(value or DEFAULT_TOP_K), 8))


def _clamp_temperature(value: float) -> float:
    return max(0.0, min(float(value if value is not None else DEFAULT_TEMPERATURE), 1.0))


@app.get("/health")
def health() -> dict:
    persist_dir = resolve_persist_dir()
    return {
        "ok": True,
        "service": "kms-rag-api",
        "persist_dir": str(persist_dir),
        "vector_db_exists": Path(persist_dir).exists(),
        "roles": sorted(VALID_ROLES),
    }


@app.post("/rag/ask")
def ask_rag(payload: AskRequest) -> dict:
    try:
        with RAG_LOCK:
            response = ask(
                question=payload.question,
                user_role=payload.user_role if payload.user_role in VALID_ROLES else "public",
                top_k=_clamp_top_k(payload.top_k),
                temperature=_clamp_temperature(payload.temperature),
                provider=payload.provider,
                model=payload.model,
            )
        data = asdict(response)
        data.pop("context", None)
        return data
    except Exception as exc:
        return {
            "answer": FALLBACK_ANSWER,
            "fallback": True,
            "fallback_reason": f"RAG API error: {exc}",
            "provider": payload.provider or "unknown",
            "sources": [],
        }
