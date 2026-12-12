"""Automatic Gemini -> Groq failover. Both providers are fakes: no real API is called."""

import json

import pytest

from app.errors import UpstreamTimeoutError, UpstreamUnavailableError
from app.services import analyzer
from app.services.prompt import SYSTEM_INSTRUCTION
from app.services.response_schema import ANALYSIS_SCHEMA
from tests.helpers import (
    GROQ_FAKE_KEY,
    SAMPLE_REQUEST,
    GroqConfig,
    TestConfig,
    api_error,
    good_model_output,
    groq_status_error,
)

GEMINI_503 = {"generate_error": api_error(503, "UNAVAILABLE", "The model is overloaded.")}


def post(client, text=SAMPLE_REQUEST):
    return client.post("/api/analyze", json={"request": text})


# ---------------------------------------------------------------- the three main paths
def test_gemini_succeeds_without_fallback(make_failover_client):
    client, gemini, groq = make_failover_client()
    body = post(client).get_json()
    assert body["provider"] == "gemini" and body["providerLabel"] == "Google Gemini"
    assert body["model"] == "gemini-test-model"
    assert body["fallbackUsed"] is False and body["fallbackReason"] is None
    assert [p["outcome"] for p in body["providerAttempts"]] == ["ok"]
    assert groq.completions.calls == []


def test_gemini_fails_and_groq_succeeds(make_failover_client, hermetic_settings):
    client, gemini, groq = make_failover_client(gemini=GEMINI_503)
    res = post(client)
    assert res.status_code == 200
    body = res.get_json()
    assert body["source"] == "ai"
    assert body["provider"] == "groq" and body["providerLabel"] == "Groq"
    assert body["model"] == "groq-test-model"
    assert body["fallbackUsed"] is True and body["fallbackReason"] == "upstream_unavailable"
    assert len(gemini.models.generate_calls) == 3  # Gemini retried within its budget first
    assert len(groq.completions.calls) == 1
    assert body["attempts"] == 4
    trail = body["providerAttempts"]
    assert [(p["provider"], p["outcome"]) for p in trail] == [("gemini", "failed"), ("groq", "ok")]
    assert trail[0]["code"] == "upstream_unavailable" and trail[0]["upstream"]["http"] == 503
    assert body["requirements"] and body["brief"]  # same validated shape as a Gemini result


def test_both_providers_fail_gracefully_without_mock_results(make_failover_client):
    client, _, groq = make_failover_client(gemini=GEMINI_503, groq=[groq_status_error(503, message="over capacity")])
    res = post(client)
    assert res.status_code == 503
    body = res.get_json()
    assert body["code"] == "all_providers_failed"
    assert body["retryable"] is True
    assert "Gemini" in body["error"] and "Groq" in body["error"]
    assert [(p["provider"], p["code"]) for p in body["providers"]] == [
        ("gemini", "upstream_unavailable"), ("groq", "upstream_unavailable")]
    assert body["providers"][1]["upstream"] == {"http": 503, "status": "InternalServerError"}
    assert body["attempts"] == 3 + 2
    for key in ("requirements", "brief", "questions", "completeness", "checklist", "source"):
        assert key not in body  # never a substitute result
    assert len(groq.completions.calls) == 2


# ---------------------------------------------------------------- when to switch
@pytest.mark.parametrize(
    "gemini_error, reason",
    [
        (api_error(429, "RESOURCE_EXHAUSTED", "quota", extra_details=[
            {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "40s"}]), "rate_limited"),
        (api_error(504, "DEADLINE_EXCEEDED", "slow"), "timeout"),
        (api_error(400, "INVALID_ARGUMENT", "API key not valid.", reason="API_KEY_INVALID"), "invalid_api_key"),
        (api_error(404, "NOT_FOUND", "no such model"), "model_unavailable"),
    ],
)
def test_switches_on_provider_failures(make_failover_client, hermetic_settings, gemini_error, reason):
    client, _, groq = make_failover_client(gemini={"generate_error": gemini_error})
    body = post(client).get_json()
    assert body["provider"] == "groq" and body["fallbackReason"] == reason
    assert all(s <= 10 for s in hermetic_settings)  # never waits out a long Gemini rate limit


def test_long_gemini_rate_limit_switches_immediately(make_failover_client, hermetic_settings):
    error = api_error(429, "RESOURCE_EXHAUSTED", "quota", extra_details=[
        {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "40s"}])
    client, gemini, _ = make_failover_client(gemini={"generate_error": error})
    assert post(client).get_json()["provider"] == "groq"
    assert len(gemini.models.generate_calls) == 1 and hermetic_settings == []


def test_unrecoverable_malformed_gemini_output_switches(make_failover_client):
    client, gemini, _ = make_failover_client(gemini={"text": "{not json"})
    body = post(client).get_json()
    assert body["provider"] == "groq" and body["fallbackReason"] == "malformed_response"
    assert len(gemini.models.generate_calls) == 3


def test_missing_gemini_key_uses_groq(make_failover_client):
    class NoGeminiKey(GroqConfig):
        GEMINI_API_KEY = ""

    from app import create_app
    from tests.helpers import FakeGroqClient

    groq = FakeGroqClient()
    client = create_app(NoGeminiKey, groq_client=groq).test_client()
    body = post(client).get_json()
    assert body["provider"] == "groq" and body["fallbackReason"] == "gemini_not_configured"


def test_blocked_content_does_not_switch(make_failover_client):
    client, _, groq = make_failover_client(gemini={"text": "", "finish_reason": "SAFETY"})
    res = post(client)
    assert res.status_code == 422 and res.get_json()["code"] == "response_blocked"
    assert groq.completions.calls == []


def test_invalid_input_never_reaches_either_provider(make_failover_client):
    client, gemini, groq = make_failover_client()
    assert post(client, "too short").status_code == 400
    assert gemini.models.generate_calls == [] and groq.completions.calls == []


def test_without_groq_key_gemini_error_is_returned_unchanged(make_client):
    client, _ = make_client(**GEMINI_503)
    body = post(client).get_json()
    assert body["code"] == "upstream_unavailable" and body["provider"] == "gemini"


def test_failover_can_be_switched_off(make_failover_client):
    class Off(GroqConfig):
        AI_FAILOVER_ENABLED = False

    client, _, groq = make_failover_client(gemini=GEMINI_503, config=Off)
    assert post(client).get_json()["code"] == "upstream_unavailable"
    assert groq.completions.calls == []


# ---------------------------------------------------------------- shared schema and validation
def test_groq_gets_same_prompt_and_strict_version_of_shared_schema(make_failover_client):
    client, _, groq = make_failover_client(gemini=GEMINI_503)
    post(client)
    call = groq.completions.calls[0]
    assert call["model"] == "groq-test-model"
    assert call["messages"][0] == {"role": "system", "content": SYSTEM_INSTRUCTION}
    user = call["messages"][1]["content"]
    assert json.dumps({"client_request": SAMPLE_REQUEST}, ensure_ascii=False) in user  # request as data
    fmt = call["response_format"]
    assert fmt["type"] == "json_schema" and fmt["json_schema"]["strict"] is True
    schema = fmt["json_schema"]["schema"]
    assert set(schema["properties"]) == set(ANALYSIS_SCHEMA["properties"])
    assert call["reasoning_effort"] == "low"
    assert call["timeout"] <= 20


def test_fabricated_evidence_from_groq_is_rejected(make_failover_client):
    out = good_model_output()
    out["requirements"][1]["evidence"] = ["customers can pay with cryptocurrency"]  # not in the request
    out["requirements"][2]["evidence"] = ["Contact Page With Our Address"]  # wrong case: corrected, not rejected
    out["conflicts"][0]["evidence"] = ["cash on pickup only", "free delivery across India"]
    client, _, _ = make_failover_client(gemini=GEMINI_503, groq=[out])
    body = post(client).get_json()
    assert body["provider"] == "groq"
    by_title = {r["title"]: r for r in body["requirements"]}
    assert by_title["Online ordering"]["status"] == "unclear"  # downgraded: no verified quote
    assert by_title["Online ordering"]["evidence"] == []
    # Round 3: the fabricated payment conflict is dropped; the rule-based check reports the real one.
    assert [c["title"] for c in body["conflicts"]] == ["Number of pages", "Payment methods contradict each other"]
    for item in body["requirements"] + body["conflicts"]:
        for quote in item["evidence"]:
            assert quote in SAMPLE_REQUEST
    assert body["validation"]["quotesRejected"] >= 2
    assert "cryptocurrency" not in json.dumps(body)


def test_fabricated_evidence_from_gemini_is_rejected(make_failover_client):
    out = good_model_output()
    out["requirements"][0]["evidence"] = ["an international chain of 40 bakeries"]
    client, _, _ = make_failover_client(gemini={"output": out})
    body = post(client).get_json()
    assert body["provider"] == "gemini"
    assert next(r for r in body["requirements"] if r["title"] == "Bakery website")["status"] == "unclear"
    assert "40 bakeries" not in json.dumps(body)


def test_groq_malformed_output_is_retried_then_succeeds(make_failover_client):
    client, _, groq = make_failover_client(gemini=GEMINI_503, groq=["{broken", good_model_output()])
    body = post(client).get_json()
    assert body["provider"] == "groq" and len(groq.completions.calls) == 2


# ---------------------------------------------------------------- deadline
class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class TimedProvider:
    """A provider whose calls take `cost` seconds (cut off at their timeout) and then fail or succeed."""

    def __init__(self, name, clock, cost, timeout_seconds, fail=True):
        self.name, self.label, self.model = name, name.title(), f"{name}-model"
        self.clock, self.cost, self.timeout_seconds, self.fail = clock, cost, timeout_seconds, fail
        self.timeouts = []
        self.configured = True

    def generate_json(self, *args, timeout_seconds=None):
        self.timeouts.append(timeout_seconds)
        self.clock.now += min(self.cost, timeout_seconds)
        if self.fail:
            raise UpstreamTimeoutError() if self.cost >= timeout_seconds else UpstreamUnavailableError()
        return json.dumps(good_model_output())


def test_gemini_timeout_leaves_time_for_groq_within_deadline():
    clock = Clock()
    gemini = TimedProvider("gemini", clock, cost=999, timeout_seconds=30)
    groq = TimedProvider("groq", clock, cost=6, timeout_seconds=20, fail=False)
    result = analyzer.analyse_with_failover(gemini, groq, SAMPLE_REQUEST, deadline_seconds=50,
                                            primary_budget_seconds=28, sleep=lambda s: None, clock=clock)
    assert gemini.timeouts == [28]  # capped by Gemini's budget, not its 30s timeout
    assert groq.timeouts == [20]
    assert result["provider"] == "groq" and result["durationMs"] == 34_000
    assert clock.now <= 50


def test_both_slow_providers_stay_within_deadline():
    clock = Clock()
    gemini = TimedProvider("gemini", clock, cost=999, timeout_seconds=30)
    groq = TimedProvider("groq", clock, cost=999, timeout_seconds=20)
    with pytest.raises(Exception) as caught:
        analyzer.analyse_with_failover(gemini, groq, SAMPLE_REQUEST, deadline_seconds=50,
                                       primary_budget_seconds=28, sleep=lambda s: None, clock=clock)
    assert caught.value.code == "all_providers_failed"
    assert clock.now <= 50


def test_without_fallback_gemini_keeps_whole_deadline():
    clock = Clock()
    gemini = TimedProvider("gemini", clock, cost=999, timeout_seconds=30)
    with pytest.raises(UpstreamTimeoutError):
        analyzer.analyse_with_failover(gemini, None, SAMPLE_REQUEST, deadline_seconds=50,
                                       primary_budget_seconds=28, sleep=lambda s: None, clock=clock)
    assert gemini.timeouts == [30, 20]  # 50s deadline minus the first 30s attempt


# ---------------------------------------------------------------- health and keys
def test_health_reports_both_providers_without_keys(make_failover_client):
    client, _, _ = make_failover_client()
    res = client.get("/api/health")
    body = res.get_json()
    assert body["groq_configured"] is True and body["groq_model"] == "groq-test-model"
    assert body["failover_enabled"] is True
    assert GROQ_FAKE_KEY not in res.get_data(as_text=True)


def test_health_without_groq_key(make_client):
    client, _ = make_client()
    body = client.get("/api/health").get_json()
    assert body["groq_configured"] is False and body["failover_enabled"] is False


def test_test_config_has_groq_off_by_default():
    assert TestConfig.GROQ_API_KEY == ""


def test_code_defaults_for_failover():
    """Read config.py's source so the developer's backend/.env cannot affect this check."""
    import inspect

    import app.config

    src = inspect.getsource(app.config)
    assert 'os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")' in src
    assert '_int("GROQ_TIMEOUT_SECONDS", 20)' in src
    assert '_int("GEMINI_BUDGET_SECONDS", 28)' in src
    assert '_bool("AI_FAILOVER_ENABLED", True)' in src
    assert 'os.getenv("GROQ_REASONING_EFFORT", "low")' in src
