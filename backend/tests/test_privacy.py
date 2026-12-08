"""The API key and client requests never appear in responses or logs."""

import logging

from app import create_app
from app.logging_setup import SecretRedactingFilter
from tests.helpers import FAKE_KEY, SAMPLE_REQUEST, TestConfig, api_error

SECRET_PHRASE = "CONFIDENTIAL-CLIENT-PROJECT-ORION"
REQUEST = SAMPLE_REQUEST + " Internal codename: " + SECRET_PHRASE + "."


def test_success_logs_metadata_only(make_client, app_logs):
    client, _ = make_client()
    res = client.post("/api/analyze", json={"request": REQUEST})
    assert res.status_code == 200
    joined = "\n".join(app_logs)
    assert "analysis ok" in joined and "chars=" in joined
    assert SECRET_PHRASE not in joined
    assert "Sweet Crumbs" not in joined
    assert FAKE_KEY not in joined


def test_error_paths_log_no_secrets(make_client, app_logs):
    err = api_error(400, "INVALID_ARGUMENT", f"API key not valid: {FAKE_KEY} request={REQUEST}", "API_KEY_INVALID")
    client, _ = make_client(generate_error=err)
    res = client.post("/api/analyze", json={"request": REQUEST})
    joined = "\n".join(app_logs) + res.get_data(as_text=True)
    assert FAKE_KEY not in joined
    assert SECRET_PHRASE not in joined


def test_malformed_response_logs_no_content(make_client, app_logs):
    client, _ = make_client(text='{"broken": "' + SECRET_PHRASE)
    res = client.post("/api/analyze", json={"request": REQUEST})
    assert res.status_code == 502
    assert SECRET_PHRASE not in "\n".join(app_logs) + res.get_data(as_text=True)


def test_health_never_returns_key():
    res = create_app(TestConfig).test_client().get("/api/health")
    assert res.get_json()["gemini_configured"] is True
    assert FAKE_KEY not in res.get_data(as_text=True)


def test_redaction_filter_masks_key_in_any_log_line(app_logs):
    create_app(TestConfig)
    logging.getLogger("briefready").warning("debug dump %s", FAKE_KEY)
    assert app_logs[-1].endswith("debug dump [REDACTED]")


def test_redaction_filter_ignores_empty_secret():
    f = SecretRedactingFilter([""])
    rec = logging.LogRecord("x", logging.INFO, __file__, 1, "hello", None, None)
    assert f.filter(rec) and rec.getMessage() == "hello"


def test_unexpected_error_is_generic_even_in_debug_mode(monkeypatch, app_logs):
    import app.routes.analyze as route

    def boom(_primary, _fallback, text, **_kwargs):
        raise RuntimeError("failure while handling " + text)

    monkeypatch.setattr(route, "analyse_with_failover", boom)

    class Debug(TestConfig):
        DEBUG = True

    from tests.helpers import FakeClient

    client = create_app(Debug, gemini_client=FakeClient()).test_client()
    res = client.post("/api/analyze", json={"request": REQUEST})
    assert res.status_code == 500
    assert res.get_json()["code"] == "internal_error"
    assert SECRET_PHRASE not in res.get_data(as_text=True) + "\n".join(app_logs)


def test_groq_key_and_request_never_logged_or_returned(app_logs):
    from tests.helpers import GROQ_FAKE_KEY, FakeClient, FakeGroqClient, GroqConfig, api_error, groq_status_error

    gemini = FakeClient(generate_error=api_error(503, "UNAVAILABLE", "overloaded"))
    groq = FakeGroqClient(groq_status_error(503, message=f"failed on {REQUEST} with key {GROQ_FAKE_KEY}"))
    client = create_app(GroqConfig, gemini_client=gemini, groq_client=groq).test_client()
    res = client.post("/api/analyze", json={"request": REQUEST})
    assert res.status_code == 503
    import logging

    logging.getLogger("groq").warning("debug dump %s", GROQ_FAKE_KEY)
    everything = res.get_data(as_text=True) + "\n".join(app_logs)
    assert GROQ_FAKE_KEY not in everything
    assert SECRET_PHRASE not in everything
