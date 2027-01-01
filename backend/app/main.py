from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

from fastapi import FastAPI, HTTPException, Response, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, select

from .config import CONFIG
from .db import CallRecord, ManagerSettings, Order, SessionLocal, init_db, reset_demo_orders
from .services.gemini_live import ALLOWED_VOICES, generate_voice_preview, handle_live_call


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    init_db()
    yield


app = FastAPI(title="Eva — Soft Skincare Voice Support", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(CONFIG.cors_origins),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


class SettingsPayload(BaseModel):
    speed: float = Field(default=1.0, ge=0.7, le=1.3)
    tone: str = Field(default="Friendly")
    voice: str = Field(default="Aoede")
    language: str = Field(default="Auto-detect")
    reply_length: str = Field(default="Short")
    custom_instructions: str = Field(default="", max_length=1000)


def settings_to_dict(row: ManagerSettings) -> dict[str, Any]:
    return {
        "speed": row.speed,
        "tone": row.tone,
        "voice": row.voice,
        "language": row.language,
        "reply_length": row.reply_length,
        "custom_instructions": row.custom_instructions,
    }


def order_to_dict(order: Order) -> dict[str, Any]:
    return {
        "order_id": order.order_id,
        "customer": order.customer,
        "phone_last4": order.phone_last4,
        "item": order.item,
        "amount_inr": order.amount_inr,
        "payment_type": order.payment_type,
        "status": order.status,
        "courier": order.courier,
        "tracking_id": order.tracking_id,
        "notes": order.notes,
    }


def call_to_dict(record: CallRecord) -> dict[str, Any]:
    return {
        "call_id": record.call_id,
        "created_at": record.created_at.isoformat() if record.created_at else None,
        "started_at": record.started_at.isoformat() if record.started_at else None,
        "ended_at": record.ended_at.isoformat() if record.ended_at else None,
        "customer_intent": record.customer_intent,
        "order_id": record.order_id,
        "customer_verified": record.customer_verified,
        "resolution_status": record.resolution_status,
        "tools_used": record.tools_used or [],
        "handed_off_to_human": record.handed_off_to_human,
        "language": record.language,
        "customer_sentiment": record.customer_sentiment,
        "voice_settings": record.voice_settings or {},
        "call_summary": record.call_summary,
        "transcript": [
            {
                **entry,
                "speaker": "customer" if entry.get("speaker") == "customer" else "eva",
            }
            for entry in (record.transcript or [])
        ],
        "response_times": record.response_times or [],
        "handoff_details": record.handoff_details,
    }


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "eva-backend",
        "voice_provider_configured": bool(CONFIG.gemini_api_key),
        "model": CONFIG.model_name,
    }


@app.get("/api/settings")
def get_settings() -> dict[str, Any]:
    with SessionLocal() as db:
        row = db.get(ManagerSettings, 1)
        if row is None:
            row = ManagerSettings(id=1)
            db.add(row)
            db.commit()
            db.refresh(row)
        return settings_to_dict(row)


@app.put("/api/settings")
def update_settings(payload: SettingsPayload) -> dict[str, Any]:
    if payload.tone not in {"Friendly", "Formal", "Empathetic"}:
        raise HTTPException(status_code=422, detail="Tone must be Friendly, Formal or Empathetic.")
    if payload.voice not in ALLOWED_VOICES:
        raise HTTPException(status_code=422, detail="Select one of the supported voice options.")
    if payload.language not in {"Auto-detect", "English", "Hindi", "Hinglish"}:
        raise HTTPException(status_code=422, detail="Unsupported language selection.")
    if payload.reply_length not in {"Short", "Detailed"}:
        raise HTTPException(status_code=422, detail="Reply length must be Short or Detailed.")
    with SessionLocal() as db:
        row = db.get(ManagerSettings, 1)
        if row is None:
            row = ManagerSettings(id=1)
            db.add(row)
        row.speed = payload.speed
        row.tone = payload.tone
        row.voice = payload.voice
        row.language = payload.language
        row.reply_length = payload.reply_length
        row.custom_instructions = payload.custom_instructions
        db.commit()
        db.refresh(row)
        return settings_to_dict(row)


@app.post("/api/settings/reset")
def reset_settings() -> dict[str, Any]:
    with SessionLocal() as db:
        row = db.get(ManagerSettings, 1)
        if row is None:
            row = ManagerSettings(id=1)
            db.add(row)
        row.speed = 1.0
        row.tone = "Friendly"
        row.voice = "Aoede"
        row.language = "Auto-detect"
        row.reply_length = "Short"
        row.custom_instructions = ""
        db.commit()
        db.refresh(row)
        return settings_to_dict(row)


@app.get("/api/orders")
def list_orders() -> list[dict[str, Any]]:
    with SessionLocal() as db:
        orders = db.scalars(select(Order).order_by(Order.order_id)).all()
        return [order_to_dict(order) for order in orders]


@app.post("/api/orders/reset")
def reset_orders() -> dict[str, Any]:
    with SessionLocal() as db:
        reset_demo_orders(db)
        return {"status": "reset", "message": "The six original Soft Skincare sample orders have been restored."}


@app.get("/api/calls")
def list_calls() -> list[dict[str, Any]]:
    with SessionLocal() as db:
        rows = db.scalars(select(CallRecord).order_by(desc(CallRecord.started_at))).all()
        return [call_to_dict(row) for row in rows]


@app.get("/api/calls/{call_id}")
def get_call(call_id: str) -> dict[str, Any]:
    with SessionLocal() as db:
        row = db.get(CallRecord, call_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Call record not found.")
        return call_to_dict(row)


@app.get("/api/dashboard")
def dashboard() -> dict[str, Any]:
    with SessionLocal() as db:
        total = db.scalar(select(func.count()).select_from(CallRecord)) or 0
        resolved = db.scalar(select(func.count()).select_from(CallRecord).where(CallRecord.resolution_status == "RESOLVED")) or 0
        needs_follow_up_count = db.scalar(
            select(func.count())
            .select_from(CallRecord)
            .where(CallRecord.resolution_status.in_(["HANDED_OFF", "UNRESOLVED"]))
        ) or 0
        distinct_reasons_count = db.scalar(
            select(func.count(func.distinct(CallRecord.customer_intent)))
            .select_from(CallRecord)
            .where(CallRecord.customer_intent != "UNKNOWN")
        ) or 0
        counts = db.execute(
            select(CallRecord.customer_intent, func.count())
            .group_by(CallRecord.customer_intent)
            .order_by(desc(func.count()))
            .limit(5)
        ).all()
        follow_up = db.scalars(
            select(CallRecord)
            .where(CallRecord.resolution_status.in_(["HANDED_OFF", "UNRESOLVED"]))
            .order_by(desc(CallRecord.started_at))
        ).all()
        return {
            "total_calls": total,
            "resolved_calls": resolved,
            "resolved_share_percent": round((resolved / total) * 100, 1) if total else 0.0,
            "needs_follow_up_count": needs_follow_up_count,
            "distinct_reasons_count": distinct_reasons_count,
            "top_reasons": [{"reason": intent, "count": count} for intent, count in counts],
            "calls_needing_follow_up": [call_to_dict(row) for row in follow_up],
        }


@app.post("/api/voice-preview")
async def voice_preview(payload: dict[str, str]) -> Response:
    voice = payload.get("voice", "Aoede")
    if voice not in ALLOWED_VOICES:
        raise HTTPException(status_code=422, detail="Unsupported voice.")
    with SessionLocal() as db:
        try:
            audio_wav = await generate_voice_preview(db, voice)
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"Voice preview unavailable: {exc}") from exc
    return Response(content=audio_wav, media_type="audio/wav", headers={"Cache-Control": "public, max-age=86400"})


@app.websocket("/ws/call")
async def websocket_call(websocket: WebSocket) -> None:
    await handle_live_call(websocket)
