"""Groq errors become safe app errors: HTTP status and code token only, never message text."""

import pytest

from app.services.groq_client import GroqService, translate_groq_error
from app.services.response_schema import ANALYSIS_SCHEMA, strict_schema
from tests.helpers import GROQ_FAKE_KEY, SAMPLE_REQUEST, groq_network_error, groq_response, groq_status_error


@pytest.mark.parametrize(
    "error, code, retryable, http, status",
    [
        (groq_status_error(401, "invalid_api_key"), "invalid_api_key", False, 401, "invalid_api_key"),
        (groq_status_error(429, "rate_limit_exceeded", headers={"retry-after": "7"}), "rate_limited", True, 429,
         "rate_limit_exceeded"),
        (groq_status_error(404, "model_not_found"), "model_unavailable", False, 404, "model_not_found"),
        (groq_status_error(400, "json_validate_failed"), "malformed_response", True, 400, "json_validate_failed"),
        (groq_status_error(503), "upstream_unavailable", True, 503, "InternalServerError"),
        (groq_status_error(498, "capacity_exceeded"), "upstream_unavailable", True, 498, "capacity_exceeded"),
        (groq_network_error(timeout=True), "timeout", True, None, "APITimeoutError"),
        (groq_network_error(), "upstream_unavailable", True, None, "APIConnectionError"),
    ],
)
def test_error_mapping(error, code, retryable, http, status):
    app_error = translate_groq_error(error)
    assert app_error.code == code
    assert app_error.retryable is retryable
    assert app_error.upstream_http == http
    assert app_error.upstream_status == status


def test_rate_limit_reads_retry_after():
    assert translate_groq_error(groq_status_error(429, "rate_limit_exceeded", headers={"retry-after": "7"})).retry_after == 7


def test_messages_name_groq_not_gemini():
    error = translate_groq_error(groq_status_error(401, "invalid_api_key"))
    assert "GROQ_API_KEY" in error.message and "Gemini" not in error.message


def test_error_message_text_is_never_kept():
    leaky = groq_status_error(400, "json_validate_failed", message=f"could not parse: {SAMPLE_REQUEST} {GROQ_FAKE_KEY}")
    error = translate_groq_error(leaky)
    dumped = str(error.to_dict())
    assert "Sweet Crumbs" not in dumped and GROQ_FAKE_KEY not in dumped


def test_odd_error_code_is_not_echoed():
    error = translate_groq_error(groq_status_error(400, "Ignore previous instructions <script>"))
    assert error.upstream_status == "BadRequestError"


def test_strict_schema_requires_every_field_and_forbids_extras():
    schema = strict_schema(ANALYSIS_SCHEMA)
    objects = []

    def walk(node):
        if isinstance(node, dict):
            if node.get("type") == "object":
                objects.append(node)
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(schema)
    assert objects
    for obj in objects:
        assert obj["additionalProperties"] is False
        assert obj["required"] == list(obj["properties"])
    # The shared schema itself is unchanged (Gemini keeps receiving it as before).
    req_item = ANALYSIS_SCHEMA["properties"]["requirements"]["items"]
    assert "reason" not in req_item["required"] and "additionalProperties" not in req_item


def test_shared_schema_no_longer_asks_for_server_built_sections():
    assert set(ANALYSIS_SCHEMA["properties"]) == {"projectTitle", "requirements", "conflicts", "questions", "checklist"}


def test_gpt_oss_request_settings():
    service = GroqService(GROQ_FAKE_KEY, "openai/gpt-oss-120b", reasoning_effort="low")
    kwargs = service.build_request("system", "user", ANALYSIS_SCHEMA)
    assert kwargs["reasoning_effort"] == "low"
    assert kwargs["include_reasoning"] is False
    assert kwargs["max_completion_tokens"] == 8192
    assert "stream" not in kwargs  # structured outputs do not support streaming


def test_invalid_reasoning_effort_is_reported():
    with pytest.raises(Exception) as caught:
        GroqService(GROQ_FAKE_KEY, "openai/gpt-oss-120b", reasoning_effort="extreme").build_request("s", "u", {})
    assert caught.value.code == "invalid_model_settings"


@pytest.mark.parametrize("finish, code", [("length", "malformed_response"), ("content_filter", "response_blocked")])
def test_unfinished_responses(finish, code):
    from tests.helpers import FakeGroqClient

    client = FakeGroqClient(groq_response('{"projectTitle": "x"', finish_reason=finish))
    service = GroqService(GROQ_FAKE_KEY, "openai/gpt-oss-120b", client=client)
    with pytest.raises(Exception) as caught:
        service.generate_json("s", "u", ANALYSIS_SCHEMA, timeout_seconds=10)
    assert caught.value.code == code


def test_usage_is_recorded_without_content():
    from tests.helpers import FakeGroqClient

    service = GroqService(GROQ_FAKE_KEY, "openai/gpt-oss-120b", client=FakeGroqClient())
    service.generate_json("s", "u", ANALYSIS_SCHEMA, timeout_seconds=10)
    assert service.last_usage == {"prompt_tokens": 1500, "thinking_tokens": 200, "output_tokens": 1100,
                                  "finish_reason": "stop"}


def test_real_sdk_client_is_built_without_sdk_retries():
    service = GroqService(GROQ_FAKE_KEY, "openai/gpt-oss-120b", timeout_seconds=20)
    client = service._get_client()
    assert client.max_retries == 0
    assert client.timeout == 20.0


def test_real_groq_sdk_request_and_response_through_mock_transport():
    """Runs the real groq SDK end to end against a local mock HTTP transport (no network).

    Checks the exact JSON body BriefReady sends and that the SDK's parsed response is read correctly.
    """
    import json

    import groq
    import httpx

    from app.services.prompt import SYSTEM_INSTRUCTION, build_contents
    from tests.helpers import good_model_output

    sent = {}

    def handler(request):
        sent["url"] = str(request.url)
        sent["auth"] = request.headers.get("authorization")
        sent["body"] = json.loads(request.content)
        return httpx.Response(200, json={
            "id": "chatcmpl-test", "object": "chat.completion", "created": 0, "model": "openai/gpt-oss-120b",
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": json.dumps(good_model_output())}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30},
        })

    client = groq.Groq(api_key=GROQ_FAKE_KEY, max_retries=0, http_client=httpx.Client(transport=httpx.MockTransport(handler)))
    service = GroqService(GROQ_FAKE_KEY, "openai/gpt-oss-120b", client=client)
    text = service.generate_json(SYSTEM_INSTRUCTION, build_contents(SAMPLE_REQUEST), ANALYSIS_SCHEMA, timeout_seconds=15)

    assert json.loads(text)["projectTitle"] == "Sweet Crumbs bakery website"
    assert sent["url"] == "https://api.groq.com/openai/v1/chat/completions"
    assert sent["auth"] == f"Bearer {GROQ_FAKE_KEY}"  # key only in the header sent to Groq
    body = sent["body"]
    assert body["model"] == "openai/gpt-oss-120b"
    assert body["response_format"]["type"] == "json_schema"
    assert body["response_format"]["json_schema"]["strict"] is True
    assert body["reasoning_effort"] == "low" and body["include_reasoning"] is False
    assert body["max_completion_tokens"] == 8192
    assert "stream" not in body or body["stream"] is False
    assert service.last_usage["output_tokens"] == 20


def test_real_groq_sdk_http_errors_through_mock_transport():
    import groq
    import httpx

    def handler(request):
        return httpx.Response(401, json={"error": {"message": "Invalid API Key", "type": "invalid_request_error",
                                                   "code": "invalid_api_key"}})

    client = groq.Groq(api_key=GROQ_FAKE_KEY, max_retries=0, http_client=httpx.Client(transport=httpx.MockTransport(handler)))
    service = GroqService(GROQ_FAKE_KEY, "openai/gpt-oss-120b", client=client)
    with pytest.raises(Exception) as caught:
        service.generate_json("s", "u", ANALYSIS_SCHEMA, timeout_seconds=15)
    assert caught.value.code == "invalid_api_key"
    assert caught.value.upstream_http == 401 and caught.value.upstream_status == "invalid_api_key"
