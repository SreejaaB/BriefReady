"""Thin wrapper around the Google GenAI SDK.

Responsibilities:
- create the client lazily with a per-attempt timeout and no SDK retries
  (retries are done by services/analyzer.py within an overall deadline);
- verify that the configured model exists for this key and supports
  generateContent before using it (result cached per process once it succeeds);
- translate SDK and network errors into the app's safe error types.
"""

import importlib
import threading

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from ..errors import (
    BlockedResponseError,
    GeminiNotConfiguredError,
    InvalidApiKeyError,
    InvalidModelSettingsError,
    MalformedResponseError,
    ModelUnavailableError,
    RateLimitedError,
    UpstreamError,
    UpstreamTimeoutError,
    UpstreamUnavailableError,
)

def _exception_types(attr):
    """Exception classes from httpx2 (used by google-genai 3.x) and httpx, if installed."""
    found = []
    for module_name in ("httpx2", "httpx"):
        try:
            cls = getattr(importlib.import_module(module_name), attr, None)
        except ImportError:
            continue
        if cls is not None:
            found.append(cls)
    return tuple(found)


TIMEOUT_ERRORS = _exception_types("TimeoutException") + (TimeoutError,)
NETWORK_ERRORS = _exception_types("TransportError") + (ConnectionError,)

THINKING_LEVELS = {"", "default", "minimal", "low", "medium", "high"}

BLOCKED_FINISH_REASONS = {"SAFETY", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII", "RECITATION", "MODEL_ARMOR"}


def normalise_model_name(name):
    name = (name or "").strip()
    return name[len("models/"):] if name.startswith("models/") else name


def _retry_after_seconds(error):
    """Best-effort: read a RetryInfo delay like '17s' from the error details."""
    try:
        for detail in (error.details or {}).get("error", {}).get("details", []):
            delay = detail.get("retryDelay")
            if isinstance(delay, str) and delay.endswith("s"):
                return max(1, int(float(delay[:-1])))
    except (AttributeError, TypeError, ValueError):
        pass
    return None


def _error_reason(error):
    """Google's machine-readable ErrorInfo reason (e.g. RATE_LIMIT_EXCEEDED), if any."""
    try:
        for detail in (error.details or {}).get("error", {}).get("details", []):
            reason = detail.get("reason")
            if isinstance(reason, str) and reason.isupper():
                return reason[:64]
    except (AttributeError, TypeError):
        pass
    return None


def translate_error(error):
    """Map an exception to an AppError carrying safe upstream diagnostics."""
    app_error = _translate(error)
    if isinstance(error, genai_errors.APIError):
        app_error.upstream_http = error.code if isinstance(error.code, int) else None
        status = (error.status or "").upper()[:40] or None
        reason = _error_reason(error)
        app_error.upstream_status = f"{status} {reason}" if status and reason else status or reason
    elif app_error.upstream_status is None:
        app_error.upstream_status = type(error).__name__[:40]  # e.g. ConnectError, ReadTimeout
    return app_error


def _translate(error):
    if isinstance(error, TIMEOUT_ERRORS):
        return UpstreamTimeoutError()
    if isinstance(error, NETWORK_ERRORS):
        return UpstreamUnavailableError("Could not reach the Gemini API. Check the server's internet connection.")
    if isinstance(error, genai_errors.APIError):
        code = error.code
        status = (error.status or "").upper()
        text = f"{error.message or ''} {error.details or ''}"
        if code in (401, 403) or "API_KEY_INVALID" in text or "API key not valid" in text or "API key expired" in text:
            return InvalidApiKeyError()
        if code == 429 or status == "RESOURCE_EXHAUSTED":
            return RateLimitedError(retry_after=_retry_after_seconds(error))
        if code == 404 or status == "NOT_FOUND":
            return ModelUnavailableError()
        if code == 400 and "thinking" in text.lower():
            return InvalidModelSettingsError()
        if code == 504 or status == "DEADLINE_EXCEEDED":
            return UpstreamTimeoutError()
        if code in (500, 502, 503) or status in ("UNAVAILABLE", "INTERNAL"):
            return UpstreamUnavailableError()
        return UpstreamError()
    return UpstreamError()


class GeminiService:
    name = "gemini"
    label = "Google Gemini"

    def __init__(self, api_key, model, timeout_seconds=30, client=None, thinking_level="minimal", max_output_tokens=8192,
                 seed=None):
        self.api_key = api_key or ""
        self.model = normalise_model_name(model)
        self.timeout_seconds = timeout_seconds
        self.thinking_level = (thinking_level or "").strip().lower()
        self.max_output_tokens = max_output_tokens
        self.seed = seed  # best-effort repeatability; temperature is left at the Gemini 3 default
        self._client = client
        self._verified_model = None
        self._lock = threading.Lock()
        self.last_usage = {}

    @property
    def configured(self):
        return bool(self.api_key) or self._client is not None

    def _get_client(self):
        if not self.configured:
            raise GeminiNotConfiguredError()
        if self._client is None:
            self._client = genai.Client(
                api_key=self.api_key,
                http_options=types.HttpOptions(
                    timeout=int(self.timeout_seconds * 1000),
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )
        return self._client

    # ---- Model compatibility ----
    def verify_model(self, force=False):
        """Confirm the model exists for this key and supports generateContent."""
        if not self.model:
            raise ModelUnavailableError("GEMINI_MODEL is empty. Set a model name in backend/.env.")
        if self._verified_model == self.model and not force:
            return self.model
        client = self._get_client()
        try:
            info = client.models.get(model=self.model)
        except Exception as error:  # noqa: BLE001 - translated below
            raise translate_error(error) from None
        actions = list(getattr(info, "supported_actions", None) or [])
        if actions and "generateContent" not in actions:
            raise ModelUnavailableError(
                f"The model '{self.model}' does not support text generation. Choose another GEMINI_MODEL."
            )
        with self._lock:
            self._verified_model = self.model
        return self.model

    def list_text_models(self):
        """Names of models this key can use for generateContent (for diagnostics)."""
        client = self._get_client()
        try:
            names = []
            for m in client.models.list():
                if "generateContent" in (getattr(m, "supported_actions", None) or []):
                    names.append(normalise_model_name(m.name))
            return sorted(names)
        except Exception as error:  # noqa: BLE001
            raise translate_error(error) from None

    # ---- Generation ----
    def build_config(self, system_instruction=None, json_schema=None, thinking_level=None, max_output_tokens=None):
        """GenerateContentConfig with the speed-related settings applied.

        thinking_level: None = use this service's setting; "default" or "" = send nothing
        (the model's own default, which is "medium" for gemini-3.8-flash).
        """
        level = self.thinking_level if thinking_level is None else thinking_level.strip().lower()
        if level not in THINKING_LEVELS:
            raise InvalidModelSettingsError(
                f"GEMINI_THINKING_LEVEL must be one of: {', '.join(sorted(THINKING_LEVELS - {''}))}."
            )
        kwargs = {"max_output_tokens": max_output_tokens or self.max_output_tokens}
        if self.seed is not None:
            kwargs["seed"] = int(self.seed)
        if system_instruction:
            kwargs["system_instruction"] = system_instruction
        if json_schema is not None:
            kwargs["response_mime_type"] = "application/json"
            kwargs["response_json_schema"] = json_schema
        if level and level != "default":
            kwargs["thinking_config"] = types.ThinkingConfig(thinking_level=level.upper())
        return types.GenerateContentConfig(**kwargs)

    def generate_json(self, system_instruction, contents, json_schema, timeout_seconds=None):
        """Call Gemini once with structured JSON output and return the raw JSON text.

        timeout_seconds limits this single attempt (the retry loop passes what is
        left of the overall deadline).
        """
        self.verify_model()
        client = self._get_client()
        config = self.build_config(system_instruction, json_schema)
        if timeout_seconds:
            config.http_options = types.HttpOptions(
                timeout=int(timeout_seconds * 1000), retry_options=types.HttpRetryOptions(attempts=1)
            )
        try:
            response = client.models.generate_content(model=self.model, contents=contents, config=config)
        except Exception as error:  # noqa: BLE001
            raise translate_error(error) from None
        self.last_usage = usage_summary(response)
        if self.last_usage["finish_reason"] == "MAX_TOKENS":
            raise MalformedResponseError(
                "The AI response hit the output limit before it finished. Try a shorter request "
                "or raise GEMINI_MAX_OUTPUT_TOKENS."
            )

        text = _response_text(response)
        if not text:
            reason = _finish_reason(response)
            if reason in BLOCKED_FINISH_REASONS:
                raise BlockedResponseError()
            if reason == "MAX_TOKENS":
                raise MalformedResponseError("The AI response was cut off before it finished. Try a shorter request.")
            raise MalformedResponseError()
        return text


def usage_summary(response):
    """Token counts from a response (no content). Missing values become 0."""
    meta = getattr(response, "usage_metadata", None)

    def get(name):
        return int(getattr(meta, name, 0) or 0) if meta is not None else 0

    return {
        "prompt_tokens": get("prompt_token_count"),
        "thinking_tokens": get("thoughts_token_count"),
        "output_tokens": get("candidates_token_count"),
        "finish_reason": _finish_reason(response) or "",
    }


def _response_text(response):
    try:
        return response.text
    except (AttributeError, ValueError):
        return None


def _finish_reason(response):
    try:
        reason = response.candidates[0].finish_reason
        return getattr(reason, "name", None) or str(reason or "")
    except (AttributeError, IndexError, TypeError):
        try:
            block = response.prompt_feedback.block_reason
            return "SAFETY" if block else ""
        except AttributeError:
            return ""
