"""Input validation happens before Gemini is called."""

import pytest

from tests.helpers import SAMPLE_REQUEST


@pytest.mark.parametrize(
    "kwargs, status, code",
    [
        ({"data": "request=hello", "content_type": "application/x-www-form-urlencoded"}, 415, "unsupported_media_type"),
        ({"data": "{not json", "content_type": "application/json"}, 400, "invalid_request"),
        ({"json": ["a list"]}, 400, "invalid_request"),
        ({"json": {}}, 400, "invalid_request"),
        ({"json": {"request": 123}}, 400, "invalid_request"),
        ({"json": {"request": "   \n  "}}, 400, "invalid_request"),
        ({"json": {"request": "too short"}}, 400, "invalid_request"),
        ({"json": {"request": "x" * 5001}}, 413, "request_too_long"),
    ],
)
def test_rejected_inputs_never_reach_gemini(make_client, kwargs, status, code):
    client, fake = make_client()
    res = client.post("/api/analyze", **kwargs)
    assert res.status_code == status
    assert res.get_json()["code"] == code
    assert fake.models.generate_calls == []


def test_exactly_5000_characters_is_accepted(make_client):
    client, fake = make_client()
    text = (SAMPLE_REQUEST + " ") * 10
    text = text[:5000]
    res = client.post("/api/analyze", json={"request": text})
    assert res.status_code == 200
    assert len(fake.models.generate_calls) == 1


def test_oversized_body_rejected_by_size_limit(make_client):
    client, fake = make_client()
    res = client.post("/api/analyze", data='{"request": "' + "a" * 70000 + '"}', content_type="application/json")
    assert res.status_code == 413
    assert res.get_json()["code"] == "request_too_long"
    assert fake.models.generate_calls == []


def test_control_characters_removed(make_client):
    client, fake = make_client()
    client.post("/api/analyze", json={"request": SAMPLE_REQUEST + "\x00\x07"})
    contents = fake.models.generate_calls[0]["contents"]
    assert "\\u0000" not in contents and "\\u0007" not in contents


def test_get_not_allowed(make_client):
    client, _ = make_client()
    res = client.get("/api/analyze")
    assert res.status_code == 405
    assert res.get_json()["code"] == "method_not_allowed"
