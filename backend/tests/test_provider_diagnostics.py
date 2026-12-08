"""scripts/diagnose_providers.py with fake clients (no network)."""

import json

import pytest

import scripts.diagnose_providers as diag
from app.services.gemini_client import GeminiService
from app.services.groq_client import GroqService
from tests.helpers import FAKE_KEY, GROQ_FAKE_KEY, FakeClient, FakeGroqClient, api_error


@pytest.fixture
def fakes(monkeypatch, tmp_path):
    gemini, groq = FakeClient(), FakeGroqClient()
    monkeypatch.setattr(diag.Config, "GEMINI_API_KEY", FAKE_KEY)
    monkeypatch.setattr(diag.Config, "GROQ_API_KEY", GROQ_FAKE_KEY)
    monkeypatch.setattr(GeminiService, "_get_client", lambda self: gemini)
    monkeypatch.setattr(GroqService, "_get_client", lambda self: groq)
    monkeypatch.setattr(diag.analyzer, "_sleep", lambda s: None)
    return gemini, groq, tmp_path / "report.json"


def run(monkeypatch, report, *args):
    monkeypatch.setattr("sys.argv", ["diagnose_providers.py", "--report", str(report), *args])
    return diag.main()


def test_both_providers_and_forced_failover(monkeypatch, fakes, capsys):
    gemini, groq, report = fakes
    assert run(monkeypatch, report, "--repeat", "2", "--end-to-end") == 0
    out = capsys.readouterr().out
    assert "gemini run 2: OK" in out and "groq run 2: OK" in out
    assert "PASS: Groq answered" in out
    assert "OK via Gemini" in out
    data = json.loads(report.read_text())
    assert data["providers"]["gemini"]["succeeded"] == 2 and data["providers"]["groq"]["succeeded"] == 2
    forced = data["failover"][0]
    assert forced["provider"] == "groq" and forced["fallback_used"] is True
    assert forced["fallback_reason"] == "upstream_unavailable"
    # forced failover sent nothing to Gemini: 2 single runs + 1 end-to-end only
    assert len(gemini.models.generate_calls) == 3
    raw = report.read_text() + out
    assert FAKE_KEY not in raw and GROQ_FAKE_KEY not in raw and "Sweet Crumbs" not in raw


def test_reports_gemini_failure_and_end_to_end_fallback(monkeypatch, fakes, capsys):
    gemini, _, report = fakes
    gemini.models.generate_error = api_error(503, "UNAVAILABLE", "overloaded")
    assert run(monkeypatch, report, "--end-to-end") == 1
    out = capsys.readouterr().out
    assert "gemini run 1: FAILED" in out and "upstream_http=503" in out
    assert "OK via Groq (fallback after Gemini upstream_unavailable)" in out


def test_missing_groq_key_is_reported(monkeypatch, fakes, capsys):
    _, _, report = fakes
    monkeypatch.setattr(diag.Config, "GROQ_API_KEY", "")
    assert run(monkeypatch, report, "--provider", "groq") == 1
    assert "GROQ_API_KEY is not set" in capsys.readouterr().out
