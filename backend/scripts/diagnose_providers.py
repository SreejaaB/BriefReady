"""Test both AI providers and the automatic failover, on your own computer.

Usage (from the backend folder, with the virtual environment active):
    python scripts/diagnose_providers.py                 # Gemini once, Groq once, then a forced failover
    python scripts/diagnose_providers.py --repeat 3      # each provider 3 times (reliability)
    python scripts/diagnose_providers.py --provider groq # only Groq
    python scripts/diagnose_providers.py --end-to-end    # also run the website's exact path once

What each part does:
  provider runs  One full BriefReady analysis of a fictional request per run, sent to ONE
                 provider with a single attempt (no retries, no failover). Shows whether
                 that provider works on its own, how long it takes and why it fails.
  failover test  Runs the real failover logic with Gemini deliberately made to fail
                 (no Gemini request is sent), so it proves that Groq takes over and that
                 its answer passes the same evidence validation.
  end-to-end     (--end-to-end) The exact path the website uses: real Gemini first,
                 Groq only if Gemini fails, within ANALYSIS_DEADLINE_SECONDS.

Keys are read from backend/.env and never printed. No request or response text is shown or
saved: the report (provider_diagnostics.json, git-ignored) holds timings, error codes and counts.
Every run sends one request to that provider and counts towards its quota.
"""

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import Config  # noqa: E402
from app.errors import AppError, UpstreamUnavailableError  # noqa: E402
from app.services import analyzer  # noqa: E402
from app.services.gemini_client import GeminiService  # noqa: E402
from app.services.groq_client import GroqService  # noqa: E402
from scripts.check_gemini import SAMPLE_REQUEST  # noqa: E402


def build_services():
    gemini = GeminiService(
        Config.GEMINI_API_KEY, Config.GEMINI_MODEL, Config.GEMINI_TIMEOUT_SECONDS,
        thinking_level=Config.GEMINI_THINKING_LEVEL, max_output_tokens=Config.GEMINI_MAX_OUTPUT_TOKENS,
    )
    groq = GroqService(
        Config.GROQ_API_KEY, Config.GROQ_MODEL, Config.GROQ_TIMEOUT_SECONDS,
        reasoning_effort=Config.GROQ_REASONING_EFFORT, max_output_tokens=Config.GROQ_MAX_OUTPUT_TOKENS,
    )
    return {"gemini": gemini, "groq": groq}


def summarise(analysis):
    """Counts only: nothing from the request or the response text."""
    reqs = analysis["requirements"]
    return {
        "confirmed": sum(r["status"] == "confirmed" for r in reqs),
        "unclear": sum(r["status"] == "unclear" for r in reqs),
        "missing": sum(r["status"] == "missing" for r in reqs),
        "conflicts": len(analysis["conflicts"]),
        "questions": len(analysis["questions"]),
        "checklist": len(analysis["checklist"]),
        "quotes_checked": analysis["validation"]["quotesChecked"],
        "quotes_rejected": analysis["validation"]["quotesRejected"],
        "downgraded": analysis["validation"]["downgradedToUnclear"],
    }


def run_single(service):
    """One attempt with one provider, no retries. Returns a result dict without content."""
    started = time.monotonic()
    try:
        analysis = analyzer._one_attempt(service, SAMPLE_REQUEST, service.timeout_seconds)
    except AppError as error:
        return {"ok": False, "seconds": round(time.monotonic() - started, 1), "code": error.code,
                "upstream_http": error.upstream_http, "upstream_status": error.upstream_status}
    usage = dict(getattr(service, "last_usage", {}) or {})
    return {"ok": True, "seconds": round(time.monotonic() - started, 1), **usage, "summary": summarise(analysis)}


class ForcedGeminiFailure:
    """Stands in for Gemini and fails like an overloaded Gemini (HTTP 503), without any network call."""

    name, label, configured = "gemini", "Google Gemini", True

    def __init__(self, model, timeout_seconds):
        self.model, self.timeout_seconds, self.last_usage = model, timeout_seconds, {}

    def generate_json(self, *args, **kwargs):
        error = UpstreamUnavailableError()
        error.upstream_http, error.upstream_status = 503, "UNAVAILABLE (simulated)"
        raise error


def run_failover(primary, groq, label):
    started = time.monotonic()
    try:
        result = analyzer.analyse_with_failover(
            primary, groq, SAMPLE_REQUEST,
            deadline_seconds=Config.ANALYSIS_DEADLINE_SECONDS,
            primary_budget_seconds=Config.GEMINI_BUDGET_SECONDS,
            primary_max_attempts=Config.GEMINI_MAX_ATTEMPTS,
            fallback_max_attempts=Config.GROQ_MAX_ATTEMPTS,
        )
    except AppError as error:
        body = error.to_dict()
        body.pop("error", None)
        return {"test": label, "ok": False, "seconds": round(time.monotonic() - started, 1), **body}
    return {
        "test": label, "ok": True, "seconds": round(time.monotonic() - started, 1),
        "provider": result["provider"], "model": result["model"], "fallback_used": result["fallbackUsed"],
        "fallback_reason": result["fallbackReason"], "attempts": result["attempts"],
        "provider_attempts": result["providerAttempts"], "summary": summarise(result),
        "within_deadline": result["durationMs"] <= Config.ANALYSIS_DEADLINE_SECONDS * 1000,
    }


def print_run(name, n, r):
    if r["ok"]:
        s = r["summary"]
        print(f"  {name} run {n}: OK in {r['seconds']}s  "
              f"(confirmed {s['confirmed']}, unclear {s['unclear']}, missing {s['missing']}, conflicts {s['conflicts']}, "
              f"quotes rejected {s['quotes_rejected']}/{s['quotes_checked']}, output tokens {r.get('output_tokens', '?')})")
    else:
        print(f"  {name} run {n}: FAILED after {r['seconds']}s  code={r['code']} "
              f"upstream_http={r['upstream_http']} upstream_status={r['upstream_status']}")


def main():
    parser = argparse.ArgumentParser(description="Test Gemini, Groq and the automatic failover.")
    parser.add_argument("--provider", choices=["both", "gemini", "groq"], default="both")
    parser.add_argument("--repeat", type=int, default=1, help="runs per provider (default 1)")
    parser.add_argument("--skip-failover", action="store_true", help="skip the forced-failover test")
    parser.add_argument("--end-to-end", action="store_true", help="also run the website's exact Gemini-then-Groq path")
    parser.add_argument("--report", default="provider_diagnostics.json")
    args = parser.parse_args()

    services = build_services()
    print("Settings (keys are never shown):")
    print(f"  Gemini: key {'set' if Config.GEMINI_API_KEY else 'NOT SET'}, model {Config.GEMINI_MODEL}, "
          f"thinking {Config.GEMINI_THINKING_LEVEL or 'default'}, {Config.GEMINI_TIMEOUT_SECONDS}s per attempt, "
          f"{Config.GEMINI_BUDGET_SECONDS}s budget before switching")
    print(f"  Groq:   key {'set' if Config.GROQ_API_KEY else 'NOT SET'}, model {Config.GROQ_MODEL}, "
          f"reasoning {Config.GROQ_REASONING_EFFORT or 'default'}, {Config.GROQ_TIMEOUT_SECONDS}s per attempt")
    print(f"  Overall deadline {Config.ANALYSIS_DEADLINE_SECONDS}s, failover "
          f"{'on' if Config.AI_FAILOVER_ENABLED else 'OFF'}")

    report = {"settings": {
        "gemini_model": Config.GEMINI_MODEL, "gemini_thinking": Config.GEMINI_THINKING_LEVEL,
        "groq_model": Config.GROQ_MODEL, "groq_reasoning": Config.GROQ_REASONING_EFFORT,
        "deadline_s": Config.ANALYSIS_DEADLINE_SECONDS, "gemini_budget_s": Config.GEMINI_BUDGET_SECONDS,
    }, "providers": {}, "failover": []}
    all_ok = True

    names = ["gemini", "groq"] if args.provider == "both" else [args.provider]
    for name in names:
        service = services[name]
        print(f"\n{service.label} ({service.model}), {args.repeat} run(s), single attempt each:")
        if not service.configured:
            print(f"  skipped: {name.upper()}_API_KEY is not set in backend/.env")
            report["providers"][name] = {"skipped": "no key"}
            all_ok = False
            continue
        runs = []
        for n in range(1, args.repeat + 1):
            r = run_single(service)
            runs.append(r)
            print_run(name, n, r)
        ok = [r for r in runs if r["ok"]]
        times = sorted(r["seconds"] for r in ok)
        report["providers"][name] = {"model": service.model, "runs": runs, "succeeded": len(ok), "total": len(runs),
                                     "median_s": times[len(times) // 2] if times else None}
        print(f"  => {len(ok)}/{len(runs)} succeeded" + (f", median {times[len(times) // 2]}s" if times else ""))
        all_ok &= len(ok) == len(runs)

    groq = services["groq"]
    if not args.skip_failover and args.provider in ("both", "groq"):
        print("\nFailover test: Gemini made to fail (simulated 503, nothing sent to Gemini), Groq should take over:")
        if not groq.configured:
            print("  skipped: GROQ_API_KEY is not set")
        else:
            fake_gemini = ForcedGeminiFailure(Config.GEMINI_MODEL, Config.GEMINI_TIMEOUT_SECONDS)
            r = run_failover(fake_gemini, groq, "forced_failover")
            report["failover"].append(r)
            if r["ok"] and r["provider"] == "groq" and r["fallback_used"]:
                print(f"  PASS: Groq answered in {r['seconds']}s after the simulated Gemini failure "
                      f"(quotes rejected {r['summary']['quotes_rejected']}/{r['summary']['quotes_checked']})")
            else:
                print(f"  FAIL: {json.dumps({k: v for k, v in r.items() if k != 'summary'})}")
                all_ok = False

    if args.end_to_end:
        print("\nEnd-to-end: real Gemini first, Groq only if Gemini fails (same path as the website):")
        r = run_failover(services["gemini"], groq if Config.AI_FAILOVER_ENABLED else None, "end_to_end")
        report["failover"].append(r)
        if r["ok"]:
            via = f"Groq (fallback after Gemini {r['fallback_reason']})" if r["fallback_used"] else "Gemini"
            print(f"  OK via {via} in {r['seconds']}s, {r['attempts']} attempt(s), within deadline: {r['within_deadline']}")
        else:
            print(f"  FAILED after {r['seconds']}s: code={r.get('code')} providers={json.dumps(r.get('providers'))}")
            all_ok = False

    with open(args.report, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
    print(f"\nReport saved to {args.report} (timings and codes only, no keys or text).")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
