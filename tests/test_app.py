import os
import types
import datetime as dt

import pytest


@pytest.fixture(autouse=True)
def set_env(monkeypatch):
    monkeypatch.setenv("API_TOKEN", "test-token")
    monkeypatch.setenv("TIMEZONE", "UTC")
    monkeypatch.setenv("WEASYPRINT_ENABLED", "false")  # force HTML for deterministic tests


def test_requires_auth():
    from app.main import app

    client = app.test_client()
    r = client.get("/game-plan")
    assert r.status_code == 401


def test_game_plan_html_success(monkeypatch):
    from app import main

    # Force template provider for deterministic test
    monkeypatch.setenv("LLM_PROVIDER", "template")
    monkeypatch.setenv("AI_CURATION_ONLY", "false")

    # Monkeypatch providers to return toy data
    def fake_emails(accounts, since):
        return [
            {
                "account": "me@example.com",
                "thread_id": "t1",
                "message_id": "m1",
                "subject": "Bug bounty article",
                "from": "Researcher <res@example.com>",
                "snippet": "Great write-up on session fixation",
                "links": ["https://example.com/fixation"],
                "received_at": dt.datetime.now(dt.timezone.utc),
            }
        ]

    def fake_events(cals, start, end):
        return [
            {
                "calendar_id": "primary",
                "id": "e1",
                "title": "Clinic",
                "start": dt.datetime.now(dt.timezone.utc).replace(hour=10, minute=0),
                "end": dt.datetime.now(dt.timezone.utc).replace(hour=11, minute=0),
                "location": "Room 10",
                "notes": "",
            }
        ]

    monkeypatch.setattr(main, "fetch_recent_emails", fake_emails)
    monkeypatch.setattr(main, "fetch_events", fake_events)

    # Mock enrichment modules to avoid network
    class FakeEnrich:
        @staticmethod
        def build_learning_recommendations(emails, **kwargs):
            return {
                "hacking_lesson": {
                    "title": "Deep dive: example.com",
                    "url": "https://example.com",
                    "summary": "Example summary",
                },
                "learning_queue": [{"title": "example.com", "url": "https://example.com"}],
                "newsletter_highlights": [
                    {"title": "Write-up 1", "url": "https://ex.com/1"},
                    {"title": "Write-up 2", "url": "https://ex.com/2"},
                ],
            }

    class FakeRestaurants:
        @staticmethod
        def discover_miami_restaurants(limit=3):
            return [{"name": "Test Eatery", "url": "https://eat.example", "note": "Great"}]

    monkeypatch.setattr("app.enrich.learning.build_learning_recommendations", FakeEnrich.build_learning_recommendations)
    monkeypatch.setattr("app.providers.restaurants.discover_miami_restaurants", FakeRestaurants.discover_miami_restaurants)

    client = main.app.test_client()
    r = client.get("/game-plan", headers={"X-API-Key": "test-token"})
    assert r.status_code == 200
    assert r.headers["Content-Type"].startswith("text/html")
    body = r.get_data(as_text=True)
    assert "Daily Game Plan" in body
    assert "Daily Game Plan" in body
    assert "Today's Hacking Lesson" in body
    assert "Miami Eats" in body
    assert "Newsletter Highlights" in body
