from __future__ import annotations
from datetime import datetime, timezone

from app.services.call_records import add_transcript_entry, create_call, detect_intent, finalise_call
from app.services.order_tools import CallContext


def test_specific_policy_intents_are_not_misclassified_as_order_status():
    assert detect_intent("What is the delivery charge for my order?") == "SHIPPING_POLICY"
    assert detect_intent("Where is my order? I need tracking.") == "ORDER_STATUS"
    assert detect_intent("Can I cancel the order?") == "CANCEL_ORDER"


def test_call_record_persists_transcript_tools_and_structured_summary(db_session):
    settings = {"speed": 1.0, "tone": "Friendly", "voice": "Aoede", "language": "Auto-detect", "reply_length": "Short"}
    record = create_call(db_session, settings)
    context = CallContext(call_id=record.call_id, settings_snapshot=settings)
    add_transcript_entry(db_session, context, "customer", "Where is my order ORD-101?", datetime.now(timezone.utc).isoformat())
    add_transcript_entry(db_session, context, "aria", "Please share the last four digits of your phone number.", datetime.now(timezone.utc).isoformat(), 950)
    context.tools_used.append("get_order_details")
    finalise_call(db_session, context)
    saved = db_session.get(type(record), record.call_id)
    assert saved is not None
    assert saved.customer_intent == "ORDER_STATUS"
    assert saved.resolution_status == "UNRESOLVED"
    assert saved.tools_used == ["get_order_details"]
    assert len(saved.transcript) == 2
    assert saved.response_times == [950]
    assert saved.voice_settings["tone"] == "Friendly"
    assert saved.ended_at is not None


def test_hindi_and_hinglish_intents_and_sentiment_are_recorded():
    from app.services.call_records import detect_language, detect_sentiment

    assert detect_intent("मेरा ऑर्डर रद्द करना है") == "CANCEL_ORDER"
    assert detect_intent("मैं यह वापस करना चाहता हूँ") == "RETURN_REQUEST"
    assert detect_language("मुझे मेरा order चाहिए", "Auto-detect") == "Hindi"
    assert detect_language("Mera order kahan hai", "Auto-detect") == "Hinglish"
    assert detect_sentiment("मैं बहुत परेशान हूँ") == "NEGATIVE"
    assert detect_sentiment("धन्यवाद, बहुत अच्छा") == "POSITIVE"


def test_call_summary_claims_cancellation_only_when_cancelled_by_backend():
    from app.services.call_records import build_call_summary
    context = CallContext(call_id="CALL-TEST", settings_snapshot={}, verified_order_id="ORD-103")
    context.resolution_status = "RESOLVED"
    context.cancelled_order_id = "ORD-103"
    summary = build_call_summary(context, "CANCEL_ORDER")
    assert "was cancelled after explicit confirmation" in summary
