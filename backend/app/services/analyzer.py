"""Runs one analysis: prompt the AI, parse its JSON, validate and normalise it.

Providers: Gemini is primary, Groq is the fallback (see analyse_with_failover).
Both get the same prompt and schema, and both outputs go through the same
evidence validation and normalisation.

Transient failures (HTTP 500/503, network errors, timeouts, malformed JSON and
short rate limits) are retried with exponential back-off, but never beyond the
provider's time budget. If Gemini still fails, or is not usable (missing or bad
key, unknown model), the request switches to Groq within the same overall
deadline. Failures caused by the request itself (invalid input, blocked
content) do not switch provider. When every provider fails the error is
returned: there is never a fallback to mock or cached results.
"""

import json
import random
import time
from datetime import datetime, timezone

from ..errors import (
    AllProvidersFailedError,
    AppError,
    BlockedResponseError,
    InvalidRequestError,
    MalformedResponseError,
    RateLimitedError,
    RequestTooLongError,
    UpstreamTimeoutError,
)
from ..logging_setup import get_logger
from ..validation.normalize import normalise_analysis
from .prompt import SYSTEM_INSTRUCTION, build_contents
from .response_schema import ANALYSIS_SCHEMA

BACKOFF_BASE_SECONDS = 1.0
MAX_RETRY_AFTER_SECONDS = 10  # longer rate-limit waits are returned to the user instead
MIN_ATTEMPT_SECONDS = 5  # do not start an attempt with less time than this left


def _parse_json(text):
    cleaned = text.strip()
    if cleaned.startswith("```"):  # tolerate a fenced block even though JSON mode should not add one
        cleaned = cleaned.strip("`")
        cleaned = cleaned[4:] if cleaned.lower().startswith("json") else cleaned
    return json.loads(cleaned)


def _one_attempt(gemini, request_text, timeout_seconds):
    log = get_logger()
    raw_text = gemini.generate_json(
        SYSTEM_INSTRUCTION, build_contents(request_text), ANALYSIS_SCHEMA, timeout_seconds=timeout_seconds
    )
    try:
        raw = _parse_json(raw_text)
        analysis = normalise_analysis(raw, request_text)
    except (ValueError, TypeError, AttributeError) as error:
        # Log only the error type: the response may quote the client request.
        log.warning("analysis malformed_response error_type=%s", type(error).__name__)
        raise MalformedResponseError() from None
    if not analysis["requirements"] and not analysis["conflicts"]:
        log.warning("analysis malformed_response reason=no_items")
        raise MalformedResponseError("The AI did not return any requirements. Please try again.")
    return analysis


def backoff_delay(attempt, rng=random.random):
    """1s, 2s, 4s ... with +/-20% jitter."""
    return BACKOFF_BASE_SECONDS * (2 ** (attempt - 1)) * (0.8 + 0.4 * rng())


_sleep = time.sleep  # module-level so tests can replace it

# Errors caused by the request itself: another provider would fail the same way.
NO_FAILOVER = (InvalidRequestError, RequestTooLongError, BlockedResponseError)


def _run_provider(provider, request_text, *, budget_seconds, max_attempts, sleep, clock, rng, attempt_fn=None):
    """Try one provider with retries until it succeeds, fails permanently or its budget runs out.

    attempt_fn(provider, payload, timeout_seconds) runs one attempt (default: one requirement analysis;
    the clarification workflow passes its own). Returns (result, attempts). Raises the last AppError,
    tagged with the provider.
    """
    attempt_fn = attempt_fn or _one_attempt
    log = get_logger()
    sleep = sleep or _sleep
    started = clock()
    attempt = 0
    while True:
        attempt += 1
        remaining = budget_seconds - (clock() - started)
        attempt_timeout = min(provider.timeout_seconds, remaining)
        try:
            if attempt_timeout < MIN_ATTEMPT_SECONDS:
                raise UpstreamTimeoutError()
            return attempt_fn(provider, request_text, attempt_timeout), attempt
        except AppError as error:
            error.attempts = attempt
            error.provider = getattr(provider, "name", None)
            error.model = getattr(provider, "model", None)
            log.warning(
                "analysis provider=%s attempt=%d failed code=%s upstream_http=%s upstream_status=%s elapsed_ms=%d",
                error.provider, attempt, error.code, error.upstream_http, error.upstream_status,
                int((clock() - started) * 1000),
            )
            if not error.retryable or attempt >= max_attempts:
                raise
            if isinstance(error, RateLimitedError) and (error.retry_after or 0) > MAX_RETRY_AFTER_SECONDS:
                raise
            delay = max(backoff_delay(attempt, rng), float(error.retry_after or 0))
            if (clock() - started) + delay + MIN_ATTEMPT_SECONDS > budget_seconds:
                raise
            sleep(delay)


def analyse_request(gemini, request_text, *, deadline_seconds=50, max_attempts=3, sleep=None,
                    clock=time.monotonic, rng=random.random):
    """Single-provider analysis (no fallback)."""
    return analyse_with_failover(
        gemini, None, request_text, deadline_seconds=deadline_seconds, primary_max_attempts=max_attempts,
        sleep=sleep, clock=clock, rng=rng,
    )


def run_with_failover(primary, fallback, payload, *, attempt_fn=None, deadline_seconds=50, primary_budget_seconds=None,
                      primary_max_attempts=3, fallback_max_attempts=2, sleep=None, clock=time.monotonic,
                      rng=random.random):
    """Run attempt_fn with `primary`; on a provider failure switch to `fallback` (if configured).

    Shared by the requirement analysis and the clarification workflow, so both get the same retries,
    time budgets and Gemini -> Groq failover. Returns a dict with the result and what happened
    (provider, failures, trail, attempts, duration_ms). Raises AllProvidersFailedError when both fail.
    """
    log = get_logger()
    started = clock()
    use_fallback = fallback is not None and getattr(fallback, "configured", False)
    primary_budget = deadline_seconds
    if use_fallback and primary_budget_seconds:
        primary_budget = min(primary_budget_seconds, deadline_seconds)

    failures = []
    trail = []
    attempts_total = 0
    provider = primary
    result = None
    try:
        t0 = clock()
        result, attempts = _run_provider(primary, payload, budget_seconds=primary_budget,
                                         max_attempts=primary_max_attempts, sleep=sleep, clock=clock, rng=rng,
                                         attempt_fn=attempt_fn)
        attempts_total += attempts
        trail.append(_trail_entry(primary, "ok", attempts, clock() - t0))
    except AppError as error:
        attempts_total += error.attempts or 0
        trail.append(_trail_entry(primary, "failed", error.attempts, clock() - t0, error))
        if not use_fallback or isinstance(error, NO_FAILOVER):
            raise
        failures.append(error)

    if result is None:
        provider = fallback
        remaining = deadline_seconds - (clock() - started)
        log.warning(
            "analysis failover from=%s to=%s reason=%s remaining_ms=%d",
            getattr(primary, "name", "?"), fallback.name, failures[0].code, int(remaining * 1000),
        )
        try:
            t0 = clock()
            result, attempts = _run_provider(fallback, payload, budget_seconds=remaining,
                                             max_attempts=fallback_max_attempts, sleep=sleep, clock=clock, rng=rng,
                                             attempt_fn=attempt_fn)
            attempts_total += attempts
            trail.append(_trail_entry(fallback, "ok", attempts, clock() - t0))
        except AppError as error:
            trail.append(_trail_entry(fallback, "failed", error.attempts, clock() - t0, error))
            failures.append(error)
            raise AllProvidersFailedError(failures) from None
    return {"result": result, "provider": provider, "failures": failures, "trail": trail,
            "attempts": attempts_total, "duration_ms": int((clock() - started) * 1000)}


def provenance(run):
    """Provider fields returned to the frontend with every AI-backed response."""
    provider, failures = run["provider"], run["failures"]
    return {
        "provider": getattr(provider, "name", None),
        "providerLabel": getattr(provider, "label", None),
        "model": provider.model,
        "fallbackUsed": bool(failures),
        "fallbackReason": failures[0].code if failures else None,
        "providerAttempts": run["trail"],
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "attempts": run["attempts"],
        "durationMs": run["duration_ms"],
    }


def analyse_with_failover(primary, fallback, request_text, *, deadline_seconds=50, primary_budget_seconds=None,
                          primary_max_attempts=3, fallback_max_attempts=2, sleep=None,
                          clock=time.monotonic, rng=random.random):
    """Analyse with `primary`; on a provider failure switch to `fallback` (if configured).

    primary_budget_seconds caps the time the primary may use (retries included)
    when a fallback is available, so the fallback still has time inside the
    overall deadline. Without a fallback the primary gets the whole deadline.
    """
    log = get_logger()
    run = run_with_failover(primary, fallback, request_text, deadline_seconds=deadline_seconds,
                            primary_budget_seconds=primary_budget_seconds, primary_max_attempts=primary_max_attempts,
                            fallback_max_attempts=fallback_max_attempts, sleep=sleep, clock=clock, rng=rng)
    analysis, provider, failures = run["result"], run["provider"], run["failures"]
    attempt = run["attempts"]
    duration_ms = run["duration_ms"]
    usage = getattr(provider, "last_usage", {}) or {}
    log.info(
        "analysis ok provider=%s fallback=%s chars=%d duration_ms=%d attempts=%d thinking_tokens=%s output_tokens=%s requirements=%d "
        "conflicts=%d quotes_rejected=%d downgraded=%d",
        getattr(provider, "name", "?"),
        bool(failures),
        len(request_text),
        duration_ms,
        attempt,
        usage.get("thinking_tokens", "?"),
        usage.get("output_tokens", "?"),
        len(analysis["requirements"]),
        len(analysis["conflicts"]),
        analysis["validation"]["quotesRejected"],
        analysis["validation"]["downgradedToUnclear"],
    )
    if analysis["validation"].get("consistencyIssues"):
        # Count only: the issues quote the client's request, which is never logged.
        log.warning("analysis consistency_issues=%d", len(analysis["validation"]["consistencyIssues"]))
    return {"source": "ai", **provenance(run), **analysis}


def _trail_entry(provider, outcome, attempts, seconds, error=None):
    """What happened with one provider, without any request or response content."""
    entry = {
        "provider": getattr(provider, "name", None),
        "model": getattr(provider, "model", None),
        "outcome": outcome,
        "attempts": attempts or 0,
        "durationMs": int(seconds * 1000),
    }
    if error is not None:
        entry["code"] = error.code
        entry["upstream"] = {"http": error.upstream_http, "status": error.upstream_status}
    return entry
