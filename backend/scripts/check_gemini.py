"""Check the live Gemini connection from your own computer.

Usage (from the backend folder, with the virtual environment active):
    python scripts/check_gemini.py             # key present? model available?
    python scripts/check_gemini.py --analyze   # also run one real analysis of a fictional sample request

The API key is read from backend/.env and is never printed.
Each --analyze run makes one Gemini request and counts towards your quota.
"""

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import Config  # noqa: E402
from app.errors import AppError, ModelUnavailableError  # noqa: E402
from app.services.analyzer import analyse_request  # noqa: E402
from app.services.gemini_client import GeminiService  # noqa: E402

# Fictional request, safe to send to an external API.
SAMPLE_REQUEST = (
    "Hi! I run a small bakery called Sweet Crumbs in Chennai. I need a modern website for my bakery with online "
    "ordering. Customers should be able to browse our menu with prices and place orders for pickup from our shop. "
    "Please also add a contact page with our address, phone number and opening hours.\n\n"
    "Keep it simple, around 3 pages. We would also like separate pages for cakes, breads, cookies, custom cake "
    "orders and a blog.\n\n"
    "Payment should be cash on pickup only, but customers must be able to pay online by card when they order.\n\n"
    "The site must look good on mobile phones. Our budget is limited. Complete it ASAP, ideally before our "
    "anniversary sale."
)


def main():
    parser = argparse.ArgumentParser(description="Check the BriefReady Gemini connection.")
    parser.add_argument("--analyze", action="store_true", help="run one real analysis of the fictional sample request")
    args = parser.parse_args()

    print(f"GEMINI_API_KEY: {'set' if Config.GEMINI_API_KEY else 'NOT SET'}")
    print(f"GEMINI_MODEL:   {Config.GEMINI_MODEL}")
    print(f"Timeout:        {Config.GEMINI_TIMEOUT_SECONDS}s per attempt")
    print(f"Thinking level: {Config.GEMINI_THINKING_LEVEL or 'default'}")
    print(f"Max output:     {Config.GEMINI_MAX_OUTPUT_TOKENS} tokens")
    print(f"Deadline:       {Config.GEMINI_DEADLINE_SECONDS}s overall, up to {Config.GEMINI_MAX_ATTEMPTS} attempts")
    if not Config.GEMINI_API_KEY:
        print("\nAdd GEMINI_API_KEY to backend/.env first.")
        return 1

    gemini = GeminiService(
        Config.GEMINI_API_KEY,
        Config.GEMINI_MODEL,
        Config.GEMINI_TIMEOUT_SECONDS,
        thinking_level=Config.GEMINI_THINKING_LEVEL,
        max_output_tokens=Config.GEMINI_MAX_OUTPUT_TOKENS,
    )

    print("\n[1/2] Checking model availability…")
    try:
        gemini.verify_model()
        print(f"OK: '{gemini.model}' is available and supports text generation.")
    except ModelUnavailableError as error:
        print(f"FAILED: {error.message}")
        try:
            names = gemini.list_text_models()
            print("Models your key can use for text generation:")
            for name in names[:25]:
                print(f"  - {name}")
            print("Set one of these as GEMINI_MODEL in backend/.env.")
        except AppError as list_error:
            print(f"Could not list models: {list_error.message}")
        return 1
    except AppError as error:
        upstream = f" [upstream HTTP {error.upstream_http} {error.upstream_status}]" if error.upstream_status else ""
        print(f"FAILED ({error.code}){upstream}: {error.message}")
        return 1

    if not args.analyze:
        print("\nSkipped the test analysis. Run with --analyze to send the fictional sample request.")
        return 0

    print("\n[2/2] Running one analysis of the fictional sample request…")
    started = time.monotonic()
    try:
        result = analyse_request(
            gemini,
            SAMPLE_REQUEST,
            deadline_seconds=Config.GEMINI_DEADLINE_SECONDS,
            max_attempts=Config.GEMINI_MAX_ATTEMPTS,
        )
    except AppError as error:
        upstream = f" [upstream HTTP {error.upstream_http} {error.upstream_status}]" if error.upstream_status else ""
        print(f"FAILED ({error.code}) after {time.monotonic() - started:.1f}s and {error.attempts or 1} attempt(s){upstream}: "
              f"{error.message}")
        if error.code == "timeout":
            print("Run `python scripts/diagnose_gemini.py --compare` to see where the time goes.")
        return 1
    seconds = time.monotonic() - started

    reqs = result["requirements"]
    count = lambda s: sum(1 for r in reqs if r["status"] == s)  # noqa: E731
    v = result["validation"]
    u = gemini.last_usage
    print(f"OK in {seconds:.1f}s ({result['attempts']} attempt(s)) using {result['model']} "
          f"(thinking {u.get('thinking_tokens', '?')} tokens, answer {u.get('output_tokens', '?')} tokens)")
    print(f"  Project title: {result['projectTitle']}")
    print(f"  Confirmed {count('confirmed')} · Unclear {count('unclear')} · Missing {count('missing')} · Conflicts {len(result['conflicts'])}")
    print(f"  Questions {len(result['questions'])} · Checklist tasks {len(result['checklist'])}")
    print(f"  Evidence: {v['quotesChecked']} quotes checked, {v['quotesRejected']} rejected, "
          f"{v['downgradedToUnclear']} items downgraded, {v['conflictsDropped']} conflicts dropped")
    for q in result["questions"][:3]:
        print(f"  [{q['priority']}] {q['question']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
