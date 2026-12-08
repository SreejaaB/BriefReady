"""scripts/diagnose_gemini.py with a fake Gemini client (no network)."""

import json

import pytest

import scripts.diagnose_gemini as diag
from app.services.gemini_client import GeminiService
from tests.helpers import FAKE_KEY, FakeClient


@pytest.fixture
def fake_env(monkeypatch, tmp_path):
    fake = FakeClient()
    monkeypatch.setattr(diag.Config, "GEMINI_API_KEY", FAKE_KEY)
    monkeypatch.setattr(GeminiService, "_get_client", lambda self: fake)
    report = tmp_path / "report.json"
    return fake, report


def run(monkeypatch, *args):
    monkeypatch.setattr("sys.argv", ["diagnose_gemini.py", *args])
    return diag.main()


def test_all_steps_run_and_report_has_no_secrets(monkeypatch, fake_env, capsys):
    fake, report = fake_env
    assert run(monkeypatch, "--report", str(report)) == 0
    out = capsys.readouterr().out
    for step in ("1. model check", "2. minimal text", "3. small structured JSON", "4. full BriefReady analysis"):
        assert step in out
    data = json.loads(report.read_text())
    full = data["steps"]["full_analysis"]
    assert full["ok"] and full["thinking_tokens"] == 120 and full["summary"]["confirmed"] == 4
    raw = report.read_text() + out
    assert FAKE_KEY not in raw and "Sweet Crumbs" not in raw
    # the full step used the real prompt, schema and speed settings
    call = fake.models.generate_calls[-1]
    assert call["config"].response_json_schema is not None
    assert call["config"].thinking_config.thinking_level.value == "MINIMAL"


def test_compare_mode_and_recommendation(monkeypatch, fake_env, capsys):
    _, report = fake_env
    assert run(monkeypatch, "--compare", "--models", "m-a,m-b", "--levels", "low,minimal", "--report", str(report)) == 0
    data = json.loads(report.read_text())
    assert [(c["model"], c["thinking_level"]) for c in data["compare"]] == [
        ("m-a", "low"), ("m-a", "minimal"), ("m-b", "low"), ("m-b", "minimal")]
    assert "Fastest working full analysis" in capsys.readouterr().out


def test_wall_limit_reports_timeout_with_first_token_time(monkeypatch, fake_env, capsys):
    fake, report = fake_env
    fake.models.stream_delay = 0.02
    run(monkeypatch, "--limit", "0", "--report", str(report))
    full = json.loads(report.read_text())["steps"]["full_analysis"]
    assert full["ok"] is False and full["code"] == "timeout"


def test_unsupported_level_reported_not_crashed(monkeypatch, fake_env):
    _, report = fake_env
    monkeypatch.setattr(diag.Config, "GEMINI_THINKING_LEVEL", "turbo")
    assert run(monkeypatch, "--report", str(report)) == 1
    assert json.loads(report.read_text())["steps"]["full_analysis"]["code"] == "invalid_model_settings"


def test_repeat_mode_reports_reliability(monkeypatch, fake_env, capsys):
    _, report = fake_env
    assert run(monkeypatch, "--repeat", "3", "--report", str(report)) == 0
    assert "Reliability: 3/3" in capsys.readouterr().out
    assert len(json.loads(report.read_text())["repeat"]) == 3


def test_upstream_status_recorded_on_failure(monkeypatch, fake_env):
    from tests.helpers import api_error

    fake, report = fake_env
    fake.models.generate_error = api_error(503, "UNAVAILABLE", "high demand")
    run(monkeypatch, "--report", str(report))
    full = json.loads(report.read_text())["steps"]["full_analysis"]
    assert full["code"] == "upstream_unavailable"
    assert full["upstream_http"] == 503 and full["upstream_status"] == "UNAVAILABLE"
    assert "high demand" not in report.read_text()
