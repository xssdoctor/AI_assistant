import json
import datetime as dt


def test_email_endpoint(monkeypatch):
    from app import main

    # Force template path and disable PDF for deterministic test
    monkeypatch.setenv("LLM_PROVIDER", "template")
    monkeypatch.setenv("AI_CURATION_ONLY", "false")
    monkeypatch.setenv("WEASYPRINT_ENABLED", "false")
    monkeypatch.setenv("REPORT_RECIPIENTS", "tester@example.com")
    monkeypatch.setenv("API_TOKEN", "test-token")

    # Stub send_plan_via_gmail to avoid external calls
    def fake_send(accounts, recipients, subject, body_text, pdf, html):
        assert recipients == ["tester@example.com"]
        assert html is not None
        return "msg-123"

    monkeypatch.setattr(main, "send_plan_via_gmail", fake_send)

    client = main.app.test_client()
    r = client.get("/game-plan/email", headers={"X-API-Key": "test-token"})
    assert r.status_code == 200
    data = r.get_json()
    assert data["ok"] is True
    assert data["message_id"] == "msg-123"
    assert data["recipients"] == ["tester@example.com"]
    assert data["pdf"] is False
