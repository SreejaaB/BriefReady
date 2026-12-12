"""Groq provider: the automatic fallback when Gemini fails.

Uses Groq's OpenAI-compatible chat completions API with strict JSON Schema
structured outputs, so the response follows the same schema as Gemini's
(services/response_schema.py). Like GeminiService it makes exactly one HTTP
attempt per call: retries and the overall deadline are handled by
services/analyzer.py.

Safety: the key stays on the server; only Groq's HTTP status and its fixed
error-code token (e.g. "rate_limit_exceeded") are kept for diagnostics, never
the error message text, which could echo the request.
"""

import re

import groq

from ..errors import (
    AppError,
    BlockedResponseError,
    InvalidApiKeyError,
    InvalidModelSettingsError,
    MalformedResponseError,
    ModelUnavailableError,
    RateLimitedError,
    UpstreamError,
    UpstreamTimeoutError,
    UpstreamUnavailableError,
)
from .response_schema import strict_schema

REASONING_EFFORTS = {"", "default", "low", "medium", "high"}
_TOKEN = re.compile(r"^[a-z0-9_]{1,48}$")


class GroqNotConfiguredError(AppError):
    status = 503
    code = "groq_not_configured"
    public_message = "The Groq fallback is not configured on the server (GROQ_API_KEY is missing)."


def _error_token(error):
    """Groq's machine-readable error code (e.g. json_validate_failed), if it looks like a token."""
    body = getattr(error, "body", None)
    if isinstance(body, dict):
        inner = body.get("error", body)
        if isinstance(inner, dict):
            value = inner.get("code")
            if isinstance(value, str) and _TOKEN.match(value):
                return value
    return None


def _retry_after(error):
    response = getattr(error, "response", None)
    try:
        value = response.headers.get("retry-after") if response is not None else None
        return max(1, int(float(value))) if value else None
    except (TypeError, ValueError):
        return None


def translate_groq_error(error):
    app_error = _translate(error)
    status_code = getattr(error, "status_code", None)
    app_error.upstream_http = status_code if isinstance(status_code, int) else None
    app_error.upstream_status = _error_token(error) or type(error).__name__[:40]
    return app_error


def _translate(error):
    if isinstance(error, groq.APITimeoutError):  # subclass of APIConnectionError: check first
        return UpstreamTimeoutError("The Groq fallback took too long.")
    if isinstance(error, groq.APIConnectionError):
        return UpstreamUnavailableError("Could not reach the Groq API. Check the server's internet connection.")
    if isinstance(error, (groq.AuthenticationError, groq.PermissionDeniedError)):
        return InvalidApiKeyError("The server's Groq API key was rejected. Check GROQ_API_KEY in backend/.env.")
    if isinstance(error, groq.RateLimitError):
        return RateLimitedError("The Groq usage limit was reached. Please wait a moment and try again.",
                                retry_after=_retry_after(error))
    if isinstance(error, groq.NotFoundError):
        return ModelUnavailableError("The configured Groq model is not available. Check GROQ_MODEL in backend/.env.")
    if isinstance(error, groq.APIStatusError):
        token = _error_token(error) or ""
        code = error.status_code
        if token == "json_validate_failed" or code == 422:
            return MalformedResponseError()  # output did not match the schema: worth one more try
        if code == 400 and "reasoning" in token:
            return InvalidModelSettingsError("Groq rejected the configured settings. Check GROQ_REASONING_EFFORT.")
        if code == 400 and "model" in token:
            return ModelUnavailableError("The configured Groq model does not support this request. Check GROQ_MODEL.")
        if code in (500, 502, 503, 498) or code >= 500:
            return UpstreamUnavailableError("The Groq service is temporarily unavailable.")
        return UpstreamError()
    return UpstreamError()


class GroqService:
    name = "groq"
    label = "Groq"

    def __init__(self, api_key, model, timeout_seconds=20, client=None, reasoning_effort="low", max_output_tokens=8192,
                 seed=None):
        self.api_key = api_key or ""
        self.model = (model or "").strip()
        self.timeout_seconds = timeout_seconds
        self.reasoning_effort = (reasoning_effort or "").strip().lower()
        self.max_output_tokens = max_output_tokens
        self.seed = seed  # best-effort repeatability (Groq documents seed as best effort)
        self._client = client
        self.last_usage = {}

    @property
    def configured(self):
        return bool(self.api_key) or self._client is not None

    def _get_client(self):
        if not self.configured:
            raise GroqNotConfiguredError()
        if self._client is None:
            # max_retries=0: the analyzer owns retries and the deadline.
            self._client = groq.Groq(api_key=self.api_key, timeout=float(self.timeout_seconds), max_retries=0)
        return self._client

    def build_request(self, system_instruction, contents, json_schema):
        if self.reasoning_effort not in REASONING_EFFORTS:
            raise InvalidModelSettingsError("GROQ_REASONING_EFFORT must be one of: low, medium, high.")
        if not self.model:
            raise ModelUnavailableError("GROQ_MODEL is empty. Set a model name in backend/.env.")
        kwargs = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": contents},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "brief_analysis", "strict": True, "schema": strict_schema(json_schema)},
            },
            "max_completion_tokens": self.max_output_tokens,
            "temperature": 0.2,
        }
        if self.seed is not None:
            kwargs["seed"] = int(self.seed)
        if self.reasoning_effort and self.reasoning_effort != "default":
            kwargs["reasoning_effort"] = self.reasoning_effort
        if self.model.startswith("openai/gpt-oss"):
            kwargs["include_reasoning"] = False  # reasoning text is not needed and would slow the response
        return kwargs

    def generate_json(self, system_instruction, contents, json_schema, timeout_seconds=None):
        """Call Groq once and return the raw JSON text (validated later like Gemini's)."""
        client = self._get_client()
        kwargs = self.build_request(system_instruction, contents, json_schema)
        try:
            response = client.chat.completions.create(timeout=float(timeout_seconds or self.timeout_seconds), **kwargs)
        except Exception as error:  # noqa: BLE001 - translated below
            raise translate_groq_error(error) from None
        self.last_usage = usage_summary(response)
        choice = (getattr(response, "choices", None) or [None])[0]
        finish = getattr(choice, "finish_reason", "") or ""
        if finish == "length":
            raise MalformedResponseError("The Groq response hit the output limit before it finished.")
        if finish == "content_filter":
            raise BlockedResponseError()
        text = getattr(getattr(choice, "message", None), "content", None)
        if not text:
            raise MalformedResponseError()
        return text


def usage_summary(response):
    usage = getattr(response, "usage", None)

    def get(obj, name):
        return int(getattr(obj, name, 0) or 0) if obj is not None else 0

    details = getattr(usage, "completion_tokens_details", None)
    choice = (getattr(response, "choices", None) or [None])[0]
    return {
        "prompt_tokens": get(usage, "prompt_tokens"),
        "thinking_tokens": get(details, "reasoning_tokens"),
        "output_tokens": get(usage, "completion_tokens"),
        "finish_reason": getattr(choice, "finish_reason", "") or "",
    }
