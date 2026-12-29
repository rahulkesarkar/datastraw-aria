from app.services.call_records import detect_intent
from app.services.order_tools import CallContext, execute_tool


def test_eczema_question_is_classified_as_skin_health():
    question = "Can I use the Rose Toner to treat eczema and is it medically safe for my skin condition?"
    assert detect_intent(question) == "SKIN_HEALTH"


def test_skin_health_handoff_records_tool_and_reason():
    context = CallContext(call_id="CALL-TEST", settings_snapshot={})
    result = execute_tool(None, context, "transfer_to_human", {
        "reason": "Medical or skincare suitability question requires human assistance",
        "summary": "Customer asked whether Rose Toner is suitable for eczema.",
    })
    assert result["handoff_created"] is True
    assert context.handed_off is True
    assert context.resolution_status == "HANDED_OFF"
    assert "transfer_to_human" in context.tools_used
    assert context.handoff_details["reason"] == "Medical or skincare suitability question requires human assistance"


def test_international_shipping_question_is_unsupported():
    assert detect_intent("Do you offer international shipping to Dubai?") == "UNSUPPORTED_POLICY"


def test_shipping_fee_question_remains_supported():
    assert detect_intent("What is your shipping fee?") == "SHIPPING_POLICY"
