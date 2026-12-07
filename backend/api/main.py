from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from backend.llm.fallback import ModelsUnavailableError
from pydantic import BaseModel

from backend.agent.assistant import CadasterAssistant
from backend.database.repository import (
    get_current_parcels_by_uids,
    get_current_parcels_geojson,
    get_parcels_geojson,
)
from typing import Any
import os
import logging


app = FastAPI(
    title="Cadaster AI Assistant API",
    version="1.0.0",
)

logger = logging.getLogger(__name__)

# React currently runs on this address.
allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

assistant = CadasterAssistant()


class ChatRequest(BaseModel):
    message: str
    thread_id: str


class ChatResponse(BaseModel):
    answer: str
    thread_id: str
    parcel_version_ids: list[int]
    geojson: dict[str, Any]


@app.get("/")
def root() -> dict[str, str]:
    return {
        "message": "Cadaster AI Assistant API is running."
    }

@app.get("/parcels/current/geojson")
def current_parcels_geojson() -> dict:
    try:
        return get_current_parcels_geojson()

    except Exception as exc:
        logger.exception("Failed to load current parcels")
        
        raise HTTPException(
            status_code=500,
            detail="Could not load current parcels.",
        ) from exc


@app.get("/parcels/geojson")
def parcels_geojson_by_uid(uids: str) -> dict:
    """Return current geometries for comma-separated parcel UIDs."""

    parcel_uids = [uid for uid in uids.split(",") if uid.strip()][:200]

    try:
        records = get_current_parcels_by_uids(parcel_uids)
        return get_parcels_geojson(
            [record["parcel_version_id"] for record in records]
        )
    except Exception as exc:
        logger.exception("Failed to load parcels %s", parcel_uids)
        raise HTTPException(
            status_code=500,
            detail="Could not load parcels.",
        ) from exc


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    try:
        result = assistant.chat(
            message=request.message,
            thread_id=request.thread_id,
        )

        return ChatResponse(
            answer=result.answer,
            thread_id=result.thread_id,
            parcel_version_ids=result.parcel_version_ids,
            geojson=result.geojson,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except ModelsUnavailableError as exc:
        # All Gemini models (primary and fallbacks) are overloaded.
        logger.warning("LLM unavailable: %s", exc)
        raise HTTPException(
            status_code=503,
            detail=(
                "The AI model is busy right now. "
                "Please try again in a moment."
            ),
        ) from exc

    except Exception as exc:
        logger.exception("Chat request failed")
        raise HTTPException(
            status_code=500,
            detail="The assistant could not process the request.",
        ) from exc


@app.get("/health")
def health_check():
    return {"status": "ok"}