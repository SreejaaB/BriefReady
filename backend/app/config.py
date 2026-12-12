"""Configuration read from environment variables (see backend/.env.example).

Every setting has a safe default, so an existing backend/.env from an earlier
stage keeps working without changes.
"""

import os

from dotenv import load_dotenv

load_dotenv()


def _split(value):
    return [item.strip() for item in value.split(",") if item.strip()]


def _bool(name, default):
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def _seed(name, default):
    """An integer seed, or None when set to off/none/empty-string-like values."""
    value = os.getenv(name)
    if value is None:
        return default
    value = value.strip().lower()
    if value in ("", "off", "none", "false", "0"):
        return None
    try:
        return int(value)
    except ValueError:
        return default


def _int(name, default):
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


class Config:
    # Gemini. The key is read here and never returned by any endpoint or logged.
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    # gemini-3.5-flash-lite with minimal thinking was the only configuration that
    # completed the full analysis in live tests on the team laptop (13.6s, Dec 2026).
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    # Maximum time for ONE Gemini attempt, in seconds.
    GEMINI_TIMEOUT_SECONDS = _int("GEMINI_TIMEOUT_SECONDS", 30)
    # Overall time budget for one analysis: Gemini, its retries, back-off waits and
    # the Groq fallback together. Keep it below the hosting platform's request timeout.
    # (GEMINI_DEADLINE_SECONDS from Stage 3.2 is still accepted as the old name.)
    ANALYSIS_DEADLINE_SECONDS = _int("ANALYSIS_DEADLINE_SECONDS", _int("GEMINI_DEADLINE_SECONDS", 50))
    GEMINI_DEADLINE_SECONDS = ANALYSIS_DEADLINE_SECONDS  # backwards-compatible alias
    # When Groq is configured, Gemini (including its retries) must finish within this
    # many seconds; then the request switches to Groq so the fallback still has time.
    GEMINI_BUDGET_SECONDS = _int("GEMINI_BUDGET_SECONDS", 28)
    # Maximum attempts for transient failures (503, 500, timeouts, malformed JSON, short 429s).
    GEMINI_MAX_ATTEMPTS = _int("GEMINI_MAX_ATTEMPTS", 3)
    # How much the model "thinks" before answering: minimal, low, medium, high,
    # or "default" to use the model's own default. Lower is faster. Supported
    # levels depend on the model (gemini-3.5-flash-lite: minimal to high).
    GEMINI_THINKING_LEVEL = os.getenv("GEMINI_THINKING_LEVEL", "minimal").strip().lower()
    # Upper bound on generated tokens (thinking + answer). Stops a runaway
    # response early instead of letting it run until the timeout.
    GEMINI_MAX_OUTPUT_TOKENS = _int("GEMINI_MAX_OUTPUT_TOKENS", 8192)

    # Groq: secondary provider, used automatically when Gemini fails. Leave
    # GROQ_API_KEY empty to disable the fallback.
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
    # openai/gpt-oss-120b is a Groq production model that supports strict JSON Schema
    # structured outputs (checked against console.groq.com/docs, Dec 2026).
    # openai/gpt-oss-20b is a faster, smaller alternative with the same support.
    GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
    GROQ_TIMEOUT_SECONDS = _int("GROQ_TIMEOUT_SECONDS", 20)
    GROQ_MAX_ATTEMPTS = _int("GROQ_MAX_ATTEMPTS", 2)
    # gpt-oss reasoning effort: low, medium or high. Low is fastest.
    GROQ_REASONING_EFFORT = os.getenv("GROQ_REASONING_EFFORT", "low").strip().lower()
    GROQ_MAX_OUTPUT_TOKENS = _int("GROQ_MAX_OUTPUT_TOKENS", 8192)
    # Fixed sampling seed sent to both providers (best effort: Google and Groq document that a seed makes
    # repeated answers more alike but does not guarantee identical output). Set AI_SEED=off to disable.
    # Gemini's temperature is deliberately NOT set: Google's Gemini 3 developer guide recommends keeping
    # the default (1.0) and warns that lower values can cause looping or degraded output. Consistency
    # comes mainly from the shared prompt and schema and the deterministic validation in app/validation.
    AI_SEED = _seed("AI_SEED", 1214)
    # Set to false to turn the automatic Gemini -> Groq switch off.
    AI_FAILOVER_ENABLED = _bool("AI_FAILOVER_ENABLED", True)

    # Comma-separated list of frontend origins allowed by CORS.
    CORS_ORIGINS = _split(os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"))

    # Limits for a pasted client request (the frontend uses the same values).
    MAX_REQUEST_CHARS = _int("MAX_REQUEST_CHARS", 5000)
    MIN_REQUEST_CHARS = _int("MIN_REQUEST_CHARS", 20)

    # Hard cap on the HTTP body size (bytes). Bigger bodies get a 413 before parsing.
    MAX_CONTENT_LENGTH = 64 * 1024

    # Logging level for the app's own logs. Request text is never logged.
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
