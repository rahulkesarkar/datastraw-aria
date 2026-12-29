from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import CallRecord, Order
from .order_tools import CallContext


def detect_intent(text: str) -> str:
    value = text.lower()
    # Specific policy intents must be checked before generic delivery/order terms.
    if any(word in value for word in ("cancel", "cancellation", "radd", "cancel kar", "रद्द", "रद्दीकरण")):
        return "CANCEL_ORDER"
    if any(word in value for word in ("damaged", "broken", "defective", "leaking", "toota", "damage")):
        return "DAMAGED_ITEM"
    if any(word in value for word in ("return", "refund", "wapis", "wapas", "वापस", "रिटर्न")):
        return "RETURN_REQUEST"
    if any(term in value for term in ("international", "overseas", "outside india", "outside of india", "outside the country", "abroad", "dubai", "uae")):
        return "UNSUPPORTED_POLICY"
    if any(word in value for word in ("shipping", "delivery charge", "shipping fee", "delivery fee", "डिलीवरी चार्ज", "शिपिंग चार्ज", "डिलीवरी फीस", "शिपिंग फीस", "डिलीवरी शुल्क", "शिपिंग शुल्क")):
        return "SHIPPING_POLICY"
    if any(word in value for word in ("cash on delivery", "cod", "upi", "cash at the door")):
        return "COD_POLICY"
    if any(word in value for word in ("discount", "offer", "coupon")):
        return "DISCOUNT_POLICY"
    if any(word in value for word in ("skin", "eczema", "psoriasis", "dermatitis", "acne", "rash", "irritation", "medical", "doctor")):
        return "SKIN_HEALTH"
    if any(word in value for word in ("human", "person", "representative", "agent")):
        return "HUMAN_REQUEST"
    if any(word in value for word in ("where is my order", "track", "tracking", "order status", "delivery", "kahan")):
        return "ORDER_STATUS"
    return "OTHER"


def detect_language(text: str, setting: str) -> str:
    if setting != "Auto-detect":
        return setting
    if re.search(r"[\u0900-\u097f]", text):
        return "Hindi"
    hinglish_tokens = {"hai", "haan", "nahi", "karna", "mera", "meri", "mujhe", "chahiye", "kya", "kaise", "kar", "do", "theek"}
    words = set(re.findall(r"[a-z]+", text.lower()))
    if len(words & hinglish_tokens) >= 1 and len(words) >= 3:
        return "Hinglish"
    return "English"


def detect_sentiment(text: str) -> str:
    value = text.lower()
    positive = (
        "thank", "thanks", "great", "good", "helpful", "happy", "perfect", "shukriya",
        "accha", "achha", "bahut badhiya", "dhanyavaad", "धन्यवाद", "अच्छा", "बहुत अच्छा",
    )
    negative = (
        "angry", "upset", "terrible", "bad", "frustrated", "poor", "wrong", "late",
        "damaged", "broken", "problem", "issue", "nahi mila", "pareshan", "kharab",
        "gussa", "बुरा", "खराब", "परेशान", "नहीं मिला", "नहीं आया",
    )
    score = sum(1 for token in positive if token in value) - sum(1 for token in negative if token in value)
    return "POSITIVE" if score > 0 else "NEGATIVE" if score < 0 else "NEUTRAL"


def build_call_summary(context: CallContext, intent: str) -> str:
    order_id = context.verified_order_id or context.last_order_id
    if context.handed_off and context.handoff_details:
        return f"Customer was transferred to human support. Reason: {context.handoff_details.get('reason', 'Human assistance required')}."
    if context.cancelled_order_id:
        return f"Customer asked to cancel {context.cancelled_order_id}. The order was in Processing and was cancelled after explicit confirmation."
    if context.resolution_status == "RESOLVED" and order_id:
        return f"Customer contacted Aura Skincare about {intent.replace('_', ' ').lower()} for {order_id}. The request was handled according to the applicable brand policy."
    if order_id:
        return f"Customer contacted Aura Skincare about {intent.replace('_', ' ').lower()} for {order_id}. No completed action was recorded."
    return f"Customer contacted Aura Skincare about {intent.replace('_', ' ').lower()}."


def create_call(db: Session, settings_snapshot: dict[str, Any]) -> CallRecord:
    # UUID-backed IDs avoid collisions when multiple customers start calls concurrently.
    call_id = f"CALL-{uuid.uuid4().hex[:10].upper()}"
    now = datetime.now(timezone.utc)
    record = CallRecord(
        call_id=call_id,
        created_at=now,
        started_at=now,
        customer_intent="UNKNOWN",
        resolution_status="IN_PROGRESS",
        tools_used=[],
        voice_settings=settings_snapshot,
        transcript=[],
        response_times=[],
        call_summary="Call in progress.",
    )
    db.add(record)
    db.commit()
    return record


def add_transcript_entry(db: Session, context: CallContext, speaker: str, text: str, timestamp: str, response_time_ms: int | None = None) -> None:
    entry: dict[str, Any] = {"speaker": speaker, "text": text, "timestamp": timestamp}
    if response_time_ms is not None:
        entry["response_time_ms"] = response_time_ms
        context.response_times.append(response_time_ms)
    context.transcript.append(entry)
    record = db.get(CallRecord, context.call_id)
    if record:
        record.transcript = list(context.transcript)
        record.tools_used = list(context.tools_used)
        record.response_times = list(context.response_times)
        record.order_id = context.verified_order_id or context.last_order_id
        record.customer_verified = context.customer_verified
        record.handed_off_to_human = context.handed_off
        record.handoff_details = context.handoff_details
        record.customer_intent = detect_intent(" ".join(item["text"] for item in context.transcript if item["speaker"] == "customer"))
        record.language = detect_language(text, context.settings_snapshot.get("language", "Auto-detect"))
        record.customer_sentiment = detect_sentiment(" ".join(item["text"] for item in context.transcript if item["speaker"] == "customer"))
        db.commit()


def finalise_call(db: Session, context: CallContext) -> None:
    record = db.get(CallRecord, context.call_id)
    if not record:
        return
    all_customer_text = " ".join(item["text"] for item in context.transcript if item["speaker"] == "customer")
    intent = detect_intent(all_customer_text)
    if context.resolution_status == "IN_PROGRESS":
        context.resolution_status = "HANDED_OFF" if context.handed_off else "UNRESOLVED"
    record.ended_at = datetime.now(timezone.utc)
    record.customer_intent = intent
    record.order_id = context.verified_order_id or context.last_order_id
    record.customer_verified = context.customer_verified
    record.resolution_status = context.resolution_status
    record.tools_used = list(context.tools_used)
    record.handed_off_to_human = context.handed_off
    record.language = detect_language(all_customer_text, context.settings_snapshot.get("language", "Auto-detect"))
    record.customer_sentiment = detect_sentiment(all_customer_text)
    record.voice_settings = dict(context.settings_snapshot)
    record.transcript = list(context.transcript)
    record.response_times = list(context.response_times)
    record.call_summary = build_call_summary(context, intent)
    record.handoff_details = context.handoff_details
    db.commit()
