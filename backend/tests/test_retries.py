"""Bounded retries with exponential back-off inside an overall deadline."""

import pytest

from app.errors import MalformedResponseError, UpstreamUnavailableError
from app.services import analyzer
from tests.helpers import SAMPLE_REQUEST, api_error, good_model_output


class FlakyModels:
    """Fails with the given errors first, then succeeds."""

    def __init__(self, failures):
        from tests.helpers import FakeModels

        self.inner = FakeModels()
        self.failures = list(failures)
        self.get_calls = 0
        self.generate_calls = self.inner.generate_calls

    def get(self, **kwargs):
        self.get_calls += 1
        return self.inner.get(**kwargs)

    def generate_content(self, **kwargs):
        if self.failures:
            failure = self.failures.pop(0)
            self.inner.generate_calls.append(kwargs)
            if isinstance(failure, Exception):
                raise failure
            from tests.helpers import FakeResponse

            return FakeResponse(failure)  # a string = malformed text
        return self.inner.generate_content(**kwargs)


@pytest.fixture
def flaky(make_client):
    def _make(failures, config=None):
        from tests.helpers import TestConfig

        client, fake = make_client(config=config or TestConfig)
        fake.models = FlakyModels(failures)
        client.application.extensions["gemini"]._client = fake
        return client, fake

    return _make


def post(client):
    return client.post("/api/analyze", json={"request": SAMPLE_REQUEST})


def test_transient_503_then_success(flaky, hermetic_settings):
    client, fake = flaky([api_error(503, "UNAVAILABLE", "overloaded")])
    res = post(client)
    assert res.status_code == 200
    assert res.get_json()["attempts"] == 2
    assert len(hermetic_settings) == 1 and 0.8 <= hermetic_settings[0] <= 1.2  # ~1s back-off


def test_backoff_grows_exponentially(flaky, hermetic_settings):
    client, _ = flaky([api_error(503, "UNAVAILABLE", "a"), api_error(500, "INTERNAL", "b")])
    assert post(client).status_code == 200
    assert 0.8 <= hermetic_settings[0] <= 1.2 and 1.6 <= hermetic_settings[1] <= 2.4


def test_gives_up_after_max_attempts_and_reports_upstream_status(flaky):
    errs = [api_error(503, "UNAVAILABLE", "This model is currently experiencing high demand.")] * 3
    client, fake = flaky(errs)
    res = post(client)
    body = res.get_json()
    assert res.status_code == 503
    assert body["code"] == "upstream_unavailable" and body["retryable"] is True
    assert body["attempts"] == 3
    assert body["upstream"] == {"http": 503, "status": "UNAVAILABLE"}
    assert "high demand" not in res.get_data(as_text=True)  # Google's message text is never returned
    assert len(fake.models.generate_calls) == 3


def test_malformed_json_is_retried(flaky):
    client, _ = flaky(["not json at all"])
    res = post(client)
    assert res.status_code == 200 and res.get_json()["attempts"] == 2


def test_permanent_errors_are_not_retried(flaky, hermetic_settings):
    client, fake = flaky([api_error(400, "INVALID_ARGUMENT", "API key not valid", "API_KEY_INVALID")] * 3)
    res = post(client)
    assert res.get_json()["code"] == "invalid_api_key"
    assert res.get_json()["attempts"] == 1 and res.get_json()["retryable"] is False
    assert res.get_json()["upstream"] == {"http": 400, "status": "INVALID_ARGUMENT API_KEY_INVALID"}
    assert len(fake.models.generate_calls) == 1 and hermetic_settings == []


def test_short_rate_limit_waits_retry_after_then_succeeds(flaky, hermetic_settings):
    err = api_error(429, "RESOURCE_EXHAUSTED", "quota",
                    extra_details=[{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "4s"}])
    client, _ = flaky([err])
    assert post(client).status_code == 200
    assert hermetic_settings == [4.0]


def test_long_rate_limit_is_returned_immediately(flaky, hermetic_settings):
    err = api_error(429, "RESOURCE_EXHAUSTED", "quota",
                    extra_details=[{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "40s"}])
    client, _ = flaky([err])
    res = post(client)
    assert res.status_code == 429 and res.headers["Retry-After"] == "40"
    assert res.get_json()["retryAfterSeconds"] == 40 and hermetic_settings == []


def test_network_error_reports_exception_type(flaky):
    import httpx2

    client, _ = flaky([httpx2.ConnectError("x")] * 3)
    body = post(client).get_json()
    assert body["code"] == "upstream_unavailable"
    assert body["upstream"] == {"http": None, "status": "ConnectError"}


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class TimedGemini:
    """Each call takes `cost` seconds of fake time and fails with `error`."""

    model = "m"
    timeout_seconds = 30
    last_usage = {}

    def __init__(self, clock, cost, error):
        self.clock, self.cost, self.error, self.timeouts = clock, cost, error, []

    def generate_json(self, *args, timeout_seconds=None):
        self.timeouts.append(timeout_seconds)
        self.clock.now += min(self.cost, timeout_seconds)  # a real call is cut off at its timeout
        raise self.error()


def test_deadline_limits_attempt_time_and_stops_retrying():
    clock = FakeClock()
    sleeps = []

    def sleep(seconds):
        sleeps.append(seconds)
        clock.now += seconds

    gemini = TimedGemini(clock, cost=30, error=UpstreamUnavailableError)
    with pytest.raises(UpstreamUnavailableError) as info:
        analyzer.analyse_request(gemini, SAMPLE_REQUEST, deadline_seconds=50, max_attempts=5,
                                 sleep=sleep, clock=clock, rng=lambda: 0.5)
    # attempt 1 gets 30s (per-attempt cap); attempt 2 only what is left of 50s; no attempt 3
    assert gemini.timeouts == [30, pytest.approx(19)]
    assert info.value.attempts == 2
    assert clock.now <= 50


def test_no_attempt_started_with_too_little_time_left():
    clock = FakeClock()
    gemini = TimedGemini(clock, cost=46, error=MalformedResponseError)
    gemini.timeout_seconds = 46  # first attempt runs to t=46; 1s back-off + 5s minimum would pass 50
    with pytest.raises(MalformedResponseError):
        analyzer.analyse_request(gemini, SAMPLE_REQUEST, deadline_seconds=50, max_attempts=3,
                                 sleep=lambda s: None, clock=clock, rng=lambda: 0.5)
    assert len(gemini.timeouts) == 1


def test_success_response_reports_attempts_and_duration(make_client):
    client, _ = make_client(output=good_model_output())
    body = post(client).get_json()
    assert body["attempts"] == 1 and isinstance(body["durationMs"], int)
