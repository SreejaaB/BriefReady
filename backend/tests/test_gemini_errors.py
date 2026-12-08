"""Gemini failures map to safe, specific API errors."""

import httpx2
import pytest

from app import create_app
from tests.helpers import FAKE_KEY, SAMPLE_REQUEST, TestConfig, api_error


def post(client):
    return client.post("/api/analyze", json={"request": SAMPLE_REQUEST})


def test_missing_key_returns_503_without_calling_gemini():
    class NoKey(TestConfig):
        GEMINI_API_KEY = ""

    client = create_app(NoKey).test_client()  # no fake client, no key
    res = post(client)
    assert res.status_code == 503
    assert res.get_json()["code"] == "gemini_not_configured"


INVALID_KEY = api_error(400, "INVALID_ARGUMENT", f"API key not valid. Please pass a valid API key. ({FAKE_KEY})", "API_KEY_INVALID")


@pytest.mark.parametrize(
    "where, error, status, code",
    [
        ("get", INVALID_KEY, 503, "invalid_api_key"),
        ("generate", INVALID_KEY, 503, "invalid_api_key"),
        ("generate", api_error(403, "PERMISSION_DENIED", "Permission denied."), 503, "invalid_api_key"),
        ("generate", api_error(429, "RESOURCE_EXHAUSTED", "Quota exceeded."), 429, "rate_limited"),
        ("get", api_error(404, "NOT_FOUND", "models/gemini-test-model is not found."), 503, "model_unavailable"),
        ("generate", api_error(404, "NOT_FOUND", "Model not found."), 503, "model_unavailable"),
        ("generate", api_error(503, "UNAVAILABLE", "The model is overloaded."), 503, "upstream_unavailable"),
        ("generate", api_error(500, "INTERNAL", "Internal error."), 503, "upstream_unavailable"),
        ("generate", api_error(504, "DEADLINE_EXCEEDED", "Deadline exceeded."), 504, "timeout"),
        ("generate", api_error(400, "INVALID_ARGUMENT", "Bad schema."), 502, "upstream_error"),
        ("generate", httpx2.ReadTimeout("timed out"), 504, "timeout"),
        ("generate", httpx2.ConnectError("no route"), 503, "upstream_unavailable"),
        ("generate", RuntimeError("unexpected SDK failure"), 502, "upstream_error"),
    ],
)
def test_error_mapping(make_client, where, error, status, code):
    kwargs = {"get_error": error} if where == "get" else {"generate_error": error}
    client, _ = make_client(**kwargs)
    res = post(client)
    assert res.status_code == status
    body = res.get_json()
    assert body["code"] == code
    text = res.get_data(as_text=True)
    assert FAKE_KEY not in text
    assert "Sweet Crumbs" not in text  # request text never echoed in errors


def test_rate_limit_sets_retry_after(make_client):
    err = api_error(429, "RESOURCE_EXHAUSTED", "Quota exceeded.",
                    extra_details=[{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "17s"}])
    client, _ = make_client(generate_error=err)
    res = post(client)
    assert res.status_code == 429
    assert res.headers["Retry-After"] == "17"


def test_model_without_generate_content_is_rejected(make_client):
    client, fake = make_client(actions=["embedContent"])
    res = post(client)
    assert res.status_code == 503
    assert res.get_json()["code"] == "model_unavailable"
    assert fake.models.generate_calls == []


def test_failed_model_check_is_retried_next_time(make_client):
    client, fake = make_client(get_error=api_error(503, "UNAVAILABLE", "busy"))
    res = post(client)
    assert res.status_code == 503 and res.get_json()["attempts"] == 3  # retried within the request
    fake.models.get_error = None
    assert post(client).status_code == 200
    assert fake.models.get_calls == 4


@pytest.mark.parametrize(
    "kwargs, status, code",
    [
        ({"text": "this is not json"}, 502, "malformed_response"),
        ({"text": "[1, 2, 3]"}, 502, "malformed_response"),
        ({"text": '{"requirements": "oops"}'}, 502, "malformed_response"),
        ({"text": '{"projectTitle": "x", "requirements": [], "conflicts": []}'}, 502, "malformed_response"),
        ({"text": None, "finish_reason": "SAFETY"}, 422, "response_blocked"),
        ({"text": None, "finish_reason": "MAX_TOKENS"}, 502, "malformed_response"),
        ({"text": "", "finish_reason": "STOP"}, 502, "malformed_response"),
    ],
)
def test_malformed_or_blocked_responses(make_client, kwargs, status, code):
    client, _ = make_client(**kwargs)
    res = post(client)
    assert res.status_code == status
    assert res.get_json()["code"] == code


def test_fenced_json_is_tolerated(make_client):
    import json

    from tests.helpers import good_model_output

    client, _ = make_client(text="```json\n" + json.dumps(good_model_output()) + "\n```")
    assert post(client).status_code == 200


def test_client_created_with_timeout_and_no_retries(monkeypatch):
    captured = {}

    class SpyClient:
        def __init__(self, **kwargs):
            captured.update(kwargs)
            from tests.helpers import FakeModels

            self.models = FakeModels()

    import app.services.gemini_client as gc

    monkeypatch.setattr(gc.genai, "Client", SpyClient)

    class ShortTimeout(TestConfig):
        GEMINI_TIMEOUT_SECONDS = 12

    client = create_app(ShortTimeout).test_client()
    assert post(client).status_code == 200
    assert captured["api_key"] == FAKE_KEY
    assert captured["http_options"].timeout == 12000
    assert captured["http_options"].retry_options.attempts == 1
