"""Settings that keep a live analysis fast: thinking level, output cap, lean schema."""

import json

from app import create_app
from app.services.prompt import SYSTEM_INSTRUCTION
from app.services.response_schema import ANALYSIS_SCHEMA
from tests.helpers import SAMPLE_REQUEST, TestConfig, api_error, good_model_output


def post(client):
    return client.post("/api/analyze", json={"request": SAMPLE_REQUEST})


def test_config_sends_thinking_level_and_output_cap(make_client):
    client, fake = make_client()
    assert post(client).status_code == 200
    config = fake.models.generate_calls[0]["config"]
    assert config.thinking_config.thinking_level.value == "MINIMAL"
    assert config.max_output_tokens == 8192
    assert config.http_options.timeout == 30_000  # per-attempt timeout, in milliseconds


def test_code_defaults_are_flash_lite_minimal():
    """Defaults written in app/config.py (used when backend/.env does not set them).

    Read from the source so the developer's .env cannot affect the result.
    """
    import pathlib

    src = (pathlib.Path(__file__).parents[1] / "app" / "config.py").read_text(encoding="utf-8")
    assert 'os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")' in src
    assert 'os.getenv("GEMINI_THINKING_LEVEL", "minimal")' in src
    assert '_int("GEMINI_TIMEOUT_SECONDS", 30)' in src
    assert '_int("GEMINI_DEADLINE_SECONDS", 50)' in src
    assert '_int("GEMINI_MAX_ATTEMPTS", 3)' in src


def test_default_level_sends_no_thinking_config(make_client):
    class ModelDefault(TestConfig):
        GEMINI_THINKING_LEVEL = "default"

    client, fake = make_client(config=ModelDefault)
    assert post(client).status_code == 200
    assert fake.models.generate_calls[0]["config"].thinking_config is None


def test_invalid_thinking_level_rejected_before_calling_gemini(make_client):
    class Bad(TestConfig):
        GEMINI_THINKING_LEVEL = "turbo"

    client, fake = make_client(config=Bad)
    res = post(client)
    assert res.status_code == 503
    assert res.get_json()["code"] == "invalid_model_settings"
    assert fake.models.generate_calls == []


def test_model_rejecting_thinking_level_maps_to_settings_error(make_client):
    err = api_error(400, "INVALID_ARGUMENT", "Thinking level MINIMAL is not supported for this model.")
    client, _ = make_client(generate_error=err)
    res = post(client)
    assert res.status_code == 503
    assert res.get_json()["code"] == "invalid_model_settings"


def test_output_limit_reached_is_reported_not_parsed(make_client):
    client, _ = make_client(text=json.dumps(good_model_output()), finish_reason="MAX_TOKENS")
    res = post(client)
    assert res.status_code == 502
    assert res.get_json()["code"] == "malformed_response"
    assert "output limit" in res.get_json()["error"]


def test_schema_is_lean():
    text = json.dumps(ANALYSIS_SCHEMA)
    for keyword in ("description", "minItems", "maxItems", "$ref", "anyOf"):
        assert keyword not in text
    assert len(text) < 3000  # Stage 3 schema was 3,172 characters with descriptions and item limits


def test_prompt_sets_size_limits():
    assert "At most 8 confirmed, 6 unclear, 6 missing, 4 conflicts, 8 questions, 8 checklist tasks" in SYSTEM_INSTRUCTION
    assert len(SYSTEM_INSTRUCTION) < 4000  # Stage 4 classification rules added about 600 characters (input, not output)


def test_usage_logged_without_content(make_client, app_logs):
    client, _ = make_client()
    post(client)
    line = next(line for line in app_logs if "analysis ok" in line)
    assert "thinking_tokens=120" in line and "output_tokens=900" in line
    assert "Sweet Crumbs" not in line


def test_timeout_is_seconds_converted_to_milliseconds(monkeypatch):
    captured = {}

    class Spy:
        def __init__(self, **kwargs):
            captured.update(kwargs)
            from tests.helpers import FakeModels

            self.models = FakeModels()

    import app.services.gemini_client as gc

    monkeypatch.setattr(gc.genai, "Client", Spy)
    create_app(TestConfig).test_client().post("/api/analyze", json={"request": SAMPLE_REQUEST})
    # TestConfig pins 30s, so this test does not depend on the developer's .env.
    # HttpOptions.timeout is milliseconds; the SDK divides by 1000 for httpx and the server header.
    assert captured["http_options"].timeout == 30_000
    from google.genai._api_client import get_timeout_in_seconds

    assert get_timeout_in_seconds(captured["http_options"].timeout) == 30.0
