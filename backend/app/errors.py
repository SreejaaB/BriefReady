"""Errors the API can return. Each carries a fixed, safe public message.

Messages never include the client request, an API key, or raw provider error
text (which could echo either).
"""


class AppError(Exception):
    status = 500
    code = "internal_error"
    public_message = "Something went wrong. Please try again."

    # Whether trying again shortly may succeed (used by the retry loop and the frontend).
    retryable = False

    def __init__(self, message=None, *, retry_after=None):
        super().__init__(message or self.public_message)
        self.message = message or self.public_message
        self.retry_after = retry_after
        # Diagnostics about the Gemini failure. Only HTTP status numbers and Google's
        # fixed status/reason tokens (e.g. 503 / UNAVAILABLE) are kept: never message text.
        self.upstream_http = None
        self.upstream_status = None
        self.attempts = None
        # Which AI provider failed ("gemini" or "groq"), when the error came from one.
        self.provider = None
        self.model = None

    def to_dict(self):
        body = {"error": self.message, "code": self.code, "retryable": self.retryable}
        if self.provider:
            body["provider"] = self.provider
        if self.upstream_http or self.upstream_status:
            body["upstream"] = {"http": self.upstream_http, "status": self.upstream_status}
        if self.attempts:
            body["attempts"] = self.attempts
        if self.retry_after:
            body["retryAfterSeconds"] = self.retry_after
        return body


# ---- Client input ----
class InvalidRequestError(AppError):
    status = 400
    code = "invalid_request"
    public_message = "The request is not valid."


class RequestTooLongError(AppError):
    status = 413
    code = "request_too_long"
    public_message = "The request is too long."


class UnsupportedMediaTypeError(AppError):
    status = 415
    code = "unsupported_media_type"
    public_message = "Send the request as JSON with Content-Type: application/json."


# ---- Configuration and Gemini ----
class GeminiNotConfiguredError(AppError):
    status = 503
    code = "gemini_not_configured"
    public_message = "AI analysis is not configured on the server (GEMINI_API_KEY is missing)."


class InvalidApiKeyError(AppError):
    status = 503
    code = "invalid_api_key"
    public_message = "The server's Gemini API key was rejected. Check GEMINI_API_KEY in backend/.env."


class RateLimitedError(AppError):
    retryable = True
    status = 429
    code = "rate_limited"
    public_message = "The Gemini usage limit was reached. Please wait a moment and try again."


class ModelUnavailableError(AppError):
    status = 503
    code = "model_unavailable"
    public_message = "The configured Gemini model is not available for this API key. Check GEMINI_MODEL in backend/.env."


class InvalidModelSettingsError(AppError):
    status = 503
    code = "invalid_model_settings"
    public_message = (
        "The Gemini model rejected the configured settings. Check GEMINI_THINKING_LEVEL in backend/.env "
        "(run scripts/diagnose_gemini.py to see which levels work)."
    )


class UpstreamTimeoutError(AppError):
    retryable = True
    status = 504
    code = "timeout"
    public_message = "The AI analysis took too long. Please try again in a moment."


class UpstreamUnavailableError(AppError):
    retryable = True
    status = 503
    code = "upstream_unavailable"
    public_message = "The Gemini service is temporarily unavailable. Please try again shortly."


class UpstreamError(AppError):
    status = 502
    code = "upstream_error"
    public_message = "The AI service returned an error. Please try again."


class MalformedResponseError(AppError):
    retryable = True
    status = 502
    code = "malformed_response"
    public_message = "The AI returned a response that could not be used. Please try again."


class BlockedResponseError(AppError):
    status = 422
    code = "response_blocked"
    public_message = "The AI declined to analyse this request. Remove sensitive or unusual content and try again."


class AllProvidersFailedError(AppError):
    """Gemini failed and the Groq fallback failed too. Never replaced by mock results."""

    status = 503
    code = "all_providers_failed"
    public_message = (
        "Both AI services (Google Gemini and Groq) failed to analyse this request. Please try again in a minute."
    )

    def __init__(self, failures):
        super().__init__()
        self.failures = list(failures)  # AppError instances, primary first
        self.retryable = any(f.retryable for f in self.failures)
        self.attempts = sum(f.attempts or 0 for f in self.failures) or None
        waits = [f.retry_after for f in self.failures if f.retry_after]
        self.retry_after = min(waits) if waits and all(f.retry_after for f in self.failures) else None
        last = self.failures[-1] if self.failures else None
        self.upstream_http = last.upstream_http if last else None
        self.upstream_status = last.upstream_status if last else None

    def to_dict(self):
        body = super().to_dict()
        body["providers"] = [
            {
                "provider": f.provider,
                "model": f.model,
                "code": f.code,
                "upstream": {"http": f.upstream_http, "status": f.upstream_status},
                "attempts": f.attempts,
            }
            for f in self.failures
        ]
        return body
