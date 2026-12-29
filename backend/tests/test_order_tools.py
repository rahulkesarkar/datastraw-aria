from __future__ import annotations

from app.db import Order
from app.services.order_tools import (
    CallContext,
    cancel_order,
    consume_nonaffirmative_confirmation,
    get_order_details,
    is_clear_affirmative,
    note_assistant_confirmation,
    transfer_to_human,
)


def make_context() -> CallContext:
    return CallContext(call_id="CALL-TEST", settings_snapshot={"speed": 1.0, "tone": "Friendly"})


def test_order_details_are_not_disclosed_before_phone_verification(db_session):
    context = make_context()
    result = get_order_details(db_session, context, "ORD-103", "9999")
    assert result["verified"] is False
    assert "customer" not in result
    assert context.customer_verified is False
    assert context.verified_order_id is None


def test_valid_order_and_phone_digits_return_details(db_session):
    context = make_context()
    result = get_order_details(db_session, context, "ord-103", "1177")
    assert result["verified"] is True
    assert result["customer"] == "Ananya Patel"
    assert result["status"] == "Processing"
    assert result["cancellation_eligible"] is True
    assert context.customer_verified is True
    assert context.verified_order_id == "ORD-103"


def test_cancellation_is_blocked_without_explicit_confirmation(db_session):
    context = make_context()
    get_order_details(db_session, context, "ORD-103", "1177")
    result = cancel_order(db_session, context, "ORD-103")
    assert result["cancelled"] is False
    assert "confirmation" in result["error"].lower()
    assert db_session.get(Order, "ORD-103").status == "Processing"


def test_cancellation_is_blocked_for_ambiguous_or_negative_answer(db_session):
    context = make_context()
    get_order_details(db_session, context, "ORD-103", "1177")
    context.pending_confirmation_order_id = "ORD-103"
    for answer in ("maybe", "not sure", "no", "no, wait"):
        context.last_customer_utterance = answer
        result = cancel_order(db_session, context, "ORD-103")
        assert result["cancelled"] is False
        assert db_session.get(Order, "ORD-103").status == "Processing"


def test_cancellation_is_blocked_for_order_not_in_processing(db_session):
    context = make_context()
    get_order_details(db_session, context, "ORD-101", "4321")
    context.pending_confirmation_order_id = "ORD-101"
    context.last_customer_utterance = "yes"
    result = cancel_order(db_session, context, "ORD-101")
    assert result["cancelled"] is False
    assert "not Processing" in result["error"]
    assert db_session.get(Order, "ORD-101").status == "Out for Delivery"


def test_confirmed_processing_order_is_cancelled_and_state_persists(db_session):
    context = make_context()
    get_order_details(db_session, context, "ORD-103", "1177")
    context.pending_confirmation_order_id = "ORD-103"
    context.last_customer_utterance = "haan ji"
    result = cancel_order(db_session, context, "ORD-103")
    assert result == {"cancelled": True, "order_id": "ORD-103", "status": "Cancelled", "item": "Green Tea Face Wash + Toner"}
    assert db_session.get(Order, "ORD-103").status == "Cancelled"
    assert context.resolution_status == "RESOLVED"
    assert context.pending_confirmation_order_id is None


def test_affirmative_parser_rejects_no_and_ambiguity():
    assert is_clear_affirmative("yes please") is True
    assert is_clear_affirmative("haan ji") is True
    assert is_clear_affirmative("no, don't cancel") is False
    assert is_clear_affirmative("maybe") is False


def test_human_handoff_records_customer_order_reason_and_summary():
    context = make_context()
    context.customer_name = "Ananya Patel"
    context.customer_verified = True
    context.verified_order_id = "ORD-103"
    result = transfer_to_human(context, "Customer reports damaged packaging", "Customer reported the item arrived damaged.")
    assert result["handoff_created"] is True
    assert result["customer"] == "Ananya Patel"
    assert result["order_id"] == "ORD-103"
    assert context.handed_off is True
    assert context.resolution_status == "HANDED_OFF"


def test_confirmation_must_repeat_order_and_item_and_ask_to_cancel(db_session):
    context = make_context()
    get_order_details(db_session, context, "ORD-103", "1177")
    note_assistant_confirmation("Would you like me to cancel ORD-103?", context)
    assert context.pending_confirmation_order_id is None
    note_assistant_confirmation("Would you like me to cancel ORD-103, your Green Tea Face Wash + Toner?", context)
    assert context.pending_confirmation_order_id == "ORD-103"


def test_negative_cancellation_question_does_not_create_confirmation(db_session):
    context = make_context()
    get_order_details(db_session, context, "ORD-103", "1177")
    note_assistant_confirmation("You do not want me to cancel ORD-103 Green Tea Face Wash + Toner, correct?", context)
    assert context.pending_confirmation_order_id is None


def test_nonaffirmative_answer_consumes_pending_confirmation(db_session):
    context = make_context()
    get_order_details(db_session, context, "ORD-103", "1177")
    note_assistant_confirmation("Would you like me to cancel ORD-103, your Green Tea Face Wash + Toner?", context)
    assert context.pending_confirmation_order_id == "ORD-103"
    context.last_customer_utterance = "not now"
    consume_nonaffirmative_confirmation(context, context.last_customer_utterance)
    result = cancel_order(db_session, context, "ORD-103")
    assert result["cancelled"] is False
    assert context.pending_confirmation_order_id is None


def test_invalid_followup_verification_clears_previous_verified_order(db_session):
    context = make_context()
    assert get_order_details(db_session, context, "ORD-103", "1177")["verified"] is True
    invalid = get_order_details(db_session, context, "ORD-104", "12")
    assert invalid["verified"] is False
    assert context.customer_verified is False
    assert context.verified_order_id is None
    assert context.pending_confirmation_order_id is None


def test_hindi_digits_are_normalised_for_order_verification(db_session):
    context = make_context()
    result = get_order_details(db_session, context, "ORD-103", "११७७")
    assert result["verified"] is True
    assert result["order_id"] == "ORD-103"


def test_conditional_affirmative_is_not_clear_consent():
    assert is_clear_affirmative("haan but I am not sure") is False
    assert is_clear_affirmative("yes, maybe") is False
    assert is_clear_affirmative("हाँ, लेकिन अभी नहीं") is False


def test_clear_hindi_affirmative_is_accepted():
    assert is_clear_affirmative("हाँ जी") is True
    assert is_clear_affirmative("ठीक है, कर दीजिए") is True


def test_hindi_cancellation_confirmation_requires_order_and_product(db_session):
    context = make_context()
    get_order_details(db_session, context, "ORD-103", "1177")
    note_assistant_confirmation("क्या मैं ORD-103 आपका Green Tea Face Wash + Toner रद्द कर दूँ?", context)
    assert context.pending_confirmation_order_id == "ORD-103"


def test_hindi_negative_confirmation_question_does_not_create_pending_confirmation(db_session):
    context = make_context()
    get_order_details(db_session, context, "ORD-103", "1177")
    note_assistant_confirmation("क्या आप ORD-103 Green Tea Face Wash + Toner रद्द नहीं करना चाहते?", context)
    assert context.pending_confirmation_order_id is None


def test_hindi_conditional_confirmation_is_not_clear_consent():
    assert is_clear_affirmative("हाँ जी, लेकिन अभी नहीं") is False
    assert is_clear_affirmative("हाँ जी कर दीजिए") is True
