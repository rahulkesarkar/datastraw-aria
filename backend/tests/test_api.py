from __future__ import annotations


def test_health_does_not_disclose_provider_secret(api_client):
    response = api_client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert "api_key" not in payload
    assert "secret" not in str(payload).lower()


def test_settings_are_persisted_and_resettable(api_client):
    changed = {
        "speed": 1.2,
        "tone": "Empathetic",
        "voice": "Kore",
        "language": "Hinglish",
        "reply_length": "Detailed",
        "custom_instructions": "Mention this week's offer only when asked.",
    }
    updated = api_client.put("/api/settings", json=changed)
    assert updated.status_code == 200
    assert updated.json() == changed
    assert api_client.get("/api/settings").json() == changed

    reset = api_client.post("/api/settings/reset")
    assert reset.status_code == 200
    assert reset.json() == {
        "speed": 1.0,
        "tone": "Friendly",
        "voice": "Aoede",
        "language": "Auto-detect",
        "reply_length": "Short",
        "custom_instructions": "",
    }


def test_settings_reject_unsupported_values(api_client):
    settings = api_client.get("/api/settings").json()
    settings["speed"] = 1.31
    assert api_client.put("/api/settings", json=settings).status_code == 422
    settings["speed"] = 1.0
    settings["tone"] = "Aggressive"
    assert api_client.put("/api/settings", json=settings).status_code == 422


def test_test_orders_api_lists_six_original_orders_and_reset_restores_them(api_client):
    orders = api_client.get("/api/orders").json()
    assert len(orders) == 6
    assert [row["order_id"] for row in orders] == [f"ORD-10{i}" for i in range(1, 7)]

    result = api_client.post("/api/orders/reset")
    assert result.status_code == 200
    assert len(api_client.get("/api/orders").json()) == 6


def test_call_history_and_dashboard_are_empty_before_first_call(api_client):
    assert api_client.get("/api/calls").json() == []
    dashboard = api_client.get("/api/dashboard").json()
    assert dashboard["total_calls"] == 0
    assert dashboard["resolved_calls"] == 0
    assert dashboard["resolved_share_percent"] == 0.0
    assert dashboard["needs_follow_up_count"] == 0
    assert dashboard["distinct_reasons_count"] == 0
    assert dashboard["top_reasons"] == []
    assert dashboard["calls_needing_follow_up"] == []


def test_missing_call_record_returns_404(api_client):
    response = api_client.get("/api/calls/CALL-MISSING")
    assert response.status_code == 404


def test_dashboard_kpis_count_all_followups_and_distinct_reasons(api_client):
    from datetime import datetime, timezone
    from app import main
    from app.db import CallRecord

    intents = [
        "OTHER",
        "SHIPPING_POLICY",
        "RETURN_REQUEST",
        "CANCEL_ORDER",
        "SKIN_HEALTH",
        "DAMAGED_ITEM",
        "HUMAN_REQUEST",
        "UNSUPPORTED_POLICY",
    ]
    now = datetime.now(timezone.utc)

    records = [
        CallRecord(
            call_id=f"CALL-DASH-{index:02d}",
            created_at=now,
            started_at=now,
            customer_intent=intents[index % len(intents)],
            resolution_status="UNRESOLVED" if index % 2 == 0 else "HANDED_OFF",
            tools_used=[],
            voice_settings={},
            call_summary="Dashboard KPI regression test.",
            transcript=[],
            response_times=[],
            handed_off_to_human=index % 2 == 1,
        )
        for index in range(12)
    ]

    with main.SessionLocal() as db:
        db.add_all(records)
        db.commit()

    dashboard = api_client.get("/api/dashboard").json()

    assert dashboard["total_calls"] == 12
    assert dashboard["needs_follow_up_count"] == 12
    assert dashboard["distinct_reasons_count"] == 8
    assert len(dashboard["calls_needing_follow_up"]) == 10
    assert len(dashboard["top_reasons"]) == 5
