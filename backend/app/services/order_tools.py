from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from ..db import Order


@dataclass
class CallContext:
    call_id: str
    settings_snapshot: dict[str, Any]
    verified_order_id: str | None = None
    verified_order_item: str | None = None
    last_order_id: str | None = None
    customer_name: str | None = None
    last_customer_utterance: str = ""
    pending_confirmation_order_id: str | None = None
    tools_used: list[str] = field(default_factory=list)
    customer_verified: bool = False
    handed_off: bool = False
    handoff_details: dict[str, Any] | None = None
    response_times: list[int] = field(default_factory=list)
    transcript: list[dict[str, Any]] = field(default_factory=list)
    last_user_speech_at: float = 0.0
    silence_stage: int = 0
    model_is_speaking: bool = False
    resolution_status: str = "IN_PROGRESS"
    cancelled_order_id: str | None = None


def is_clear_affirmative(text: str) -> bool:
    raw = (text or "").strip()
    # Preserve Devanagari so a customer answering in Hindi can explicitly confirm.
    devanagari = re.sub(r"[\s\.,!?;:।]+", " ", raw).strip()
    hindi_negatives = ("नहीं", "नही", "मत", "रुकिए", "अभी नहीं", "शायद", "पक्का नहीं", "लेकिन", "मगर")
    if any(phrase in devanagari for phrase in hindi_negatives):
        return False
    hindi_affirmatives = {
        "हाँ", "हां", "हाँ जी", "हां जी", "जी हाँ", "जी हां", "बिल्कुल", "ठीक है",
        "ठीक है कर दीजिए", "हाँ कर दीजिए", "हां कर दीजिए", "जी कर दीजिए",
        "हाँ जी कर दीजिए", "हां जी कर दीजिए", "जी हाँ कर दीजिए", "जी हां कर दीजिए",
        "रद्द कर दीजिए", "हाँ रद्द कर दीजिए", "हां रद्द कर दीजिए",
    }
    if devanagari and devanagari in hindi_affirmatives:
        return True

    value = re.sub(r"[^a-z0-9\s]", " ", raw.lower()).strip()
    value = re.sub(r"\s+", " ", value)
    negatives = (
        "no", "nope", "nahi", "nahin", "dont", "do not", "not now", "wait", "stop",
        "cancel mat", "maybe", "not sure", "unsure", "i think", "i guess", "but", "however",
        "lekin", "magar", "shayad", "pata nahi",
    )
    if not value or any(re.search(rf"\b{re.escape(word)}\b", value) for word in negatives):
        return False
    # Require an explicit affirmative phrase. Prefix matching would wrongly
    # accept responses such as "haan, but I am not sure".
    exact = {
        "yes", "yes i want to cancel it", "yeah i want to cancel it", "yes i do want to cancel it", "yeah i do want to cancel it", "yes please", "yes cancel it", "yes cancel this order", "yes please cancel", "yes please cancel it", "yeah", "yeah please",
        "yeah cancel it", "yep", "sure", "sure please", "confirm", "confirmed", "go ahead",
        "please do", "do it", "okay", "ok", "all right", "alright", "fine",
        "haan", "han", "ji haan", "haan ji", "kar do", "haan kar do", "haan kar dijiye",
        "cancel kar do", "cancel kar dijiye", "kar dijiye", "theek hai", "thik hai",
        "bilkul", "haan bilkul", "ji bilkul", "haan cancel kar do", "theek hai kar do",
        "theek hai cancel kar do", "ji kar dijiye", "bilkul kar dijiye",
    }
    return value in exact


def consume_nonaffirmative_confirmation(context: CallContext, customer_utterance: str) -> None:
    """Clear a pending cancellation confirmation when the customer's next turn is not an explicit yes."""
    if context.pending_confirmation_order_id and not is_clear_affirmative(customer_utterance):
        context.pending_confirmation_order_id = None


def note_assistant_confirmation(text: str, context: CallContext) -> None:
    lowered = text.lower()
    mentions_cancel = "cancel" in lowered or "cancellation" in lowered or "रद्द" in text
    is_question = "?" in text or any(phrase in lowered for phrase in (
        "would you like", "do you want", "should i", "shall i", "may i", "can i", "kya main", "kya mai",
    )) or bool(re.search(r"क्या\s+मैं", text))
    negates_cancellation = any(token in lowered for token in (
        "don't cancel", "do not cancel", "not cancel", "cancel mat", "cancel nahi", "cancel nahin",
    )) or any(token in text for token in ("नहीं", "नही", "मत"))
    asks_to_cancel = any(phrase in lowered for phrase in (
        "would you like me to cancel", "do you want me to cancel", "should i cancel",
        "shall i cancel", "may i cancel", "can i cancel", "confirm the cancellation",
        "confirm cancellation", "confirm that you want to cancel", "confirm you want to cancel", "confirm that you would like to cancel", "confirm you would like to cancel", "cancel kar doon", "cancel kar du", "cancel kar do",
    )) or bool(re.search(r"kya\s+(main|mai)\b.*cancel\s+kar", lowered)) or bool(re.search(r"क्या.*(रद्द|cancel).*(कर|कर दूँ|करूं|करूँ)", text, re.IGNORECASE))
    order_is_repeated = bool(context.last_order_id and context.last_order_id.lower() in lowered)
    item_words = set(re.findall(r"[a-z0-9]+", (context.verified_order_item or "").lower())) - {"ml", "spf"}
    spoken_words = set(re.findall(r"[a-z0-9]+", lowered))
    item_is_repeated = len(item_words & spoken_words) >= min(2, len(item_words)) if item_words else False
    if mentions_cancel and is_question and asks_to_cancel and not negates_cancellation and order_is_repeated and item_is_repeated:
        context.pending_confirmation_order_id = context.last_order_id


def get_order_details(db: Session, context: CallContext, order_id: str, phone_last4: str) -> dict[str, Any]:
    order_key = (order_id or "").strip().upper()
    raw_digits = str(phone_last4 or "").translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    digits = re.sub(r"\D", "", raw_digits)
    if not order_key or not re.fullmatch(r"\d{4}", digits):
        context.verified_order_id = None
        context.verified_order_item = None
        context.customer_verified = False
        context.customer_name = None
        context.last_order_id = None
        context.pending_confirmation_order_id = None
        return {"verified": False, "error": "Please provide a valid order ID and exactly four phone digits."}
    order = db.get(Order, order_key)
    if order is None:
        context.verified_order_id = None
        context.verified_order_item = None
        context.customer_verified = False
        context.customer_name = None
        context.last_order_id = None
        context.pending_confirmation_order_id = None
        return {"verified": False, "error": "I could not find that order. Please check the order ID."}
    if digits != order.phone_last4:
        context.verified_order_id = None
        context.verified_order_item = None
        context.customer_verified = False
        context.customer_name = None
        context.last_order_id = None
        context.pending_confirmation_order_id = None
        return {"verified": False, "error": "The phone digits do not match this order. Please check the last four digits."}

    context.verified_order_id = order.order_id
    context.verified_order_item = order.item
    context.last_order_id = order.order_id
    context.customer_name = order.customer
    context.customer_verified = True
    return {
        "verified": True,
        "order_id": order.order_id,
        "customer": order.customer,
        "item": order.item,
        "amount_inr": order.amount_inr,
        "payment_type": order.payment_type,
        "status": order.status,
        "courier": order.courier,
        "tracking_id": order.tracking_id,
        "notes": order.notes,
        "delivered_days_ago": order.delivered_days_ago,
        "cancellation_eligible": order.status == "Processing",
        "return_window_open": order.delivered_days_ago is not None and order.delivered_days_ago <= 7,
    }


def cancel_order(db: Session, context: CallContext, order_id: str) -> dict[str, Any]:
    order_key = (order_id or "").strip().upper()
    order = db.get(Order, order_key)
    if order is None:
        return {"cancelled": False, "error": "That order could not be found."}
    if not context.customer_verified or context.verified_order_id != order_key:
        return {"cancelled": False, "error": "Caller verification is required before cancellation."}
    if context.pending_confirmation_order_id != order_key:
        return {"cancelled": False, "error": "Explicit confirmation for this order is required before cancellation."}
    if not is_clear_affirmative(context.last_customer_utterance):
        return {"cancelled": False, "error": "The customer's latest response is not a clear affirmative confirmation."}
    if order.status != "Processing":
        return {"cancelled": False, "error": f"Cancellation refused in code: this order is {order.status}, not Processing."}

    order.status = "Cancelled"
    db.commit()
    context.pending_confirmation_order_id = None
    context.cancelled_order_id = order.order_id
    context.resolution_status = "RESOLVED"
    return {"cancelled": True, "order_id": order.order_id, "status": order.status, "item": order.item}


def transfer_to_human(context: CallContext, reason: str, summary: str, order_id: str | None = None) -> dict[str, Any]:
    verified_order = context.verified_order_id
    selected_order_id = verified_order or (order_id.strip().upper() if order_id else None)
    details = {
        "customer": context.customer_name if context.customer_verified else "Not yet verified",
        "order_id": selected_order_id,
        "reason": (reason or "Policy requires human assistance").strip(),
        "summary": (summary or "Customer requires assistance from a human support representative.").strip(),
    }
    context.handed_off = True
    context.handoff_details = details
    context.resolution_status = "HANDED_OFF"
    return {"handoff_created": True, **details, "message": "A human handoff has been recorded. Tell the customer you are connecting them to a person."}


def execute_tool(db: Session, context: CallContext, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    context.tools_used.append(name)
    if name == "get_order_details":
        return get_order_details(db, context, str(arguments.get("order_id", "")), str(arguments.get("phone_last4", "")))
    if name == "cancel_order":
        return cancel_order(db, context, str(arguments.get("order_id", "")))
    if name == "transfer_to_human":
        return transfer_to_human(
            context,
            str(arguments.get("reason", "Policy requires human assistance")),
            str(arguments.get("summary", "Customer requires human assistance.")),
            arguments.get("order_id"),
        )
    return {"error": f"Unknown tool: {name}"}
