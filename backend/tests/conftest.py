"""Pytest fixtures. No test calls the real Gemini API."""

import logging

import pytest

from app import create_app
from tests.helpers import PINNED_SETTINGS, FakeClient, FakeGroqClient, GroqConfig, TestConfig


@pytest.fixture(autouse=True)
def hermetic_settings(monkeypatch):
    """Ignore the developer's backend/.env and never really sleep between retries."""
    import app.config
    import app.services.analyzer

    for name, value in PINNED_SETTINGS.items():
        monkeypatch.setattr(app.config.Config, name, value)
    sleeps = []
    monkeypatch.setattr(app.services.analyzer, "_sleep", sleeps.append)
    return sleeps

@pytest.fixture
def make_client():
    """Return (flask_test_client, fake_gemini_client) for the given fake behaviour."""

    def _make(config=TestConfig, **fake_kwargs):
        fake = FakeClient(**fake_kwargs)
        app = create_app(config, gemini_client=fake)
        return app.test_client(), fake

    return _make


@pytest.fixture
def make_failover_client():
    """Return (flask_test_client, fake_gemini, fake_groq) with the Groq fallback configured.

    gemini: kwargs for FakeClient (e.g. generate_error=...); groq: outputs for FakeGroqClient.
    """

    def _make(gemini=None, groq=(), config=GroqConfig):
        fake_gemini = FakeClient(**(gemini or {}))
        fake_groq = FakeGroqClient(*groq)
        app = create_app(config, gemini_client=fake_gemini, groq_client=fake_groq)
        return app.test_client(), fake_gemini, fake_groq

    return _make


class ListHandler(logging.Handler):
    def __init__(self):
        super().__init__()
        self.lines = []

    def emit(self, record):
        self.lines.append(self.format(record))


@pytest.fixture
def app_logs():
    """Capture everything written to the app, werkzeug and SDK loggers."""
    handler = ListHandler()
    names = ["briefready", "werkzeug", "google_genai", "groq", "httpx", "httpx2"]
    for n in names:
        logging.getLogger(n).addHandler(handler)
    yield handler.lines
    for n in names:
        logging.getLogger(n).removeHandler(handler)
