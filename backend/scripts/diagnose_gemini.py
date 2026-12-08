"""Measure where Gemini time goes, step by step, on your own computer.

Usage (from the backend folder, with the virtual environment active):
    python scripts/diagnose_gemini.py              # 4 steps with your .env settings
    python scripts/diagnose_gemini.py --compare    # also try faster models / thinking levels
    python scripts/diagnose_gemini.py --compare --models gemini-3.8-flash,gemini-3.5-flash-lite --levels low,minimal

Steps:
  1. model check          (models.get)
  2. minimal text         ("Reply with OK")
  3. small structured JSON (tiny schema)
  4. full BriefReady analysis of a fictional request (real prompt + schema + validation)

Each generation is streamed so the report can separate "waiting before the first
token" (queueing + thinking) from "writing the answer" (output length).
The API key is never printed and no request or response text is shown or saved.
Every step makes one Gemini request; --compare makes one more per combination.
"""

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import Config  # noqa: E402
from app.errors import AppError  # noqa: E402
from app.services.gemini_client import GeminiService, translate_error, usage_summary  # noqa: E402
from app.services.prompt import SYSTEM_INSTRUCTION, build_contents  # noqa: E402
from app.services.response_schema import ANALYSIS_SCHEMA  # noqa: E402
from app.validation.normalize import normalise_analysis  # noqa: E402
from scripts.check_gemini import SAMPLE_REQUEST  # noqa: E402

SMALL_SCHEMA = {
    "type": "object",
    "properties": {"colours": {"type": "array", "items": {"type": "string"}}, "count": {"type": "string"}},
    "required": ["colours", "count"],
}
DEFAULT_COMPARE_MODELS = ["gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.8-flash"]
DEFAULT_COMPARE_LEVELS = ["minimal", "low"]
TARGET_SECONDS = 30


def stream_once(service, contents, config, wall_limit):
    """Stream one generation. Returns a result dict without any text content."""
    client = service._get_client()
    started = time.monotonic()
    first = None
    parts = []
    last = None
    try:
        for chunk in client.models.generate_content_stream(model=service.model, contents=contents, config=config):
            now = time.monotonic()
            text = getattr(chunk, "text", None)
            if text and first is None:
                first = now - started
            if text:
                parts.append(text)
            last = chunk
            if now - started > wall_limit:
                return {"ok": False, "code": "timeout", "seconds": round(now - started, 1),
                        "first_token_s": _r(first), "chars": sum(map(len, parts)), "note": "stopped by diagnostic wall limit"}
    except Exception as error:  # noqa: BLE001
        app_error = error if isinstance(error, AppError) else translate_error(error)
        return {"ok": False, "code": app_error.code, "seconds": round(time.monotonic() - started, 1),
                "first_token_s": _r(first), "chars": sum(map(len, parts)),
                "upstream_http": app_error.upstream_http, "upstream_status": app_error.upstream_status}
    usage = usage_summary(last) if last is not None else {}
    return {"ok": True, "seconds": round(time.monotonic() - started, 1), "first_token_s": _r(first),
            "chars": sum(map(len, parts)), "text": "".join(parts), **usage}


def _r(value):
    return None if value is None else round(value, 1)


def run_full_analysis(service, wall_limit):
    config = service.build_config(SYSTEM_INSTRUCTION, ANALYSIS_SCHEMA)
    result = stream_once(service, build_contents(SAMPLE_REQUEST), config, wall_limit)
    text = result.pop("text", "")
    if result["ok"]:
        try:
            analysis = normalise_analysis(json.loads(text), SAMPLE_REQUEST)
            statuses = [r["status"] for r in analysis["requirements"]]
            result["summary"] = {
                "confirmed": statuses.count("confirmed"), "unclear": statuses.count("unclear"),
                "missing": statuses.count("missing"), "conflicts": len(analysis["conflicts"]),
                "questions": len(analysis["questions"]), "checklist": len(analysis["checklist"]),
                **analysis["validation"],
            }
        except (ValueError, TypeError, AttributeError) as error:
            result.update(ok=False, code="malformed_response", note=type(error).__name__)
    return result


def describe(name, r):
    if r["ok"]:
        line = f"OK   {r['seconds']:>6.1f}s"
        if r.get("first_token_s") is not None:
            line += f"  first token {r['first_token_s']:.1f}s"
        if "thinking_tokens" in r:
            line += f"  thinking {r['thinking_tokens']} tok, answer {r['output_tokens']} tok, finish {r.get('finish_reason') or '?'}"
    else:
        line = f"FAIL {r['seconds']:>6.1f}s  {r['code']}"
        if r.get("upstream_status"):
            line += f" [HTTP {r.get('upstream_http')} {r['upstream_status']}]"
        if r.get("first_token_s") is not None:
            line += f" (first token {r['first_token_s']:.1f}s, {r['chars']} chars received)"
        if r.get("note"):
            line += f" - {r['note']}"
    print(f"  {name:<28} {line}")
    if r.get("summary"):
        s = r["summary"]
        print(f"  {'':<28} result: {s['confirmed']} confirmed, {s['unclear']} unclear, {s['missing']} missing, "
              f"{s['conflicts']} conflicts, {s['questions']} questions; quotes rejected {s['quotesRejected']}")


def service_for(model, level, timeout):
    return GeminiService(Config.GEMINI_API_KEY, model, timeout, thinking_level=level,
                         max_output_tokens=Config.GEMINI_MAX_OUTPUT_TOKENS)


def main():
    parser = argparse.ArgumentParser(description="Time each Gemini step for BriefReady.")
    parser.add_argument("--compare", action="store_true", help="also time the full analysis with other models and thinking levels")
    parser.add_argument("--models", help="comma-separated models for --compare")
    parser.add_argument("--levels", help="comma-separated thinking levels for --compare (minimal, low, medium, high, default)")
    parser.add_argument("--limit", type=int, default=90, help="diagnostic wall-clock limit per step in seconds (default 90)")
    parser.add_argument("--report", default="gemini_diagnostics.json", help="where to save the JSON report (no secrets, no text)")
    parser.add_argument("--repeat", type=int, default=1, help="run the full analysis step N times to check reliability")
    args = parser.parse_args()

    level = Config.GEMINI_THINKING_LEVEL
    print(f"GEMINI_API_KEY: {'set' if Config.GEMINI_API_KEY else 'NOT SET'}")
    print(f"Model {Config.GEMINI_MODEL} · thinking {level or 'default'} · max output {Config.GEMINI_MAX_OUTPUT_TOKENS} tokens · "
          f"app timeout {Config.GEMINI_TIMEOUT_SECONDS}s · diagnostic limit {args.limit}s")
    if not Config.GEMINI_API_KEY:
        print("Add GEMINI_API_KEY to backend/.env first.")
        return 1

    report = {"model": Config.GEMINI_MODEL, "thinking_level": level or "default",
              "max_output_tokens": Config.GEMINI_MAX_OUTPUT_TOKENS, "steps": {}, "compare": []}
    service = service_for(Config.GEMINI_MODEL, level, args.limit)

    print("\nSteps with your current settings:")
    started = time.monotonic()
    try:
        service.verify_model()
        step1 = {"ok": True, "seconds": round(time.monotonic() - started, 1)}
    except AppError as error:
        step1 = {"ok": False, "code": error.code, "seconds": round(time.monotonic() - started, 1), "note": error.message,
                 "upstream_http": error.upstream_http, "upstream_status": error.upstream_status}
    describe("1. model check", step1)
    report["steps"]["model_check"] = step1
    if not step1["ok"]:
        _save(report, args.report)
        return 1

    def guarded(build):
        try:
            return build()
        except AppError as error:  # e.g. unsupported thinking level
            return {"ok": False, "code": error.code, "seconds": 0.0, "note": error.message}

    step2 = guarded(lambda: _strip(stream_once(service, "Reply with exactly: OK", service.build_config(max_output_tokens=2048), args.limit)))
    describe("2. minimal text", step2)
    step3 = guarded(lambda: _strip(stream_once(service, "Name three colours and how many you listed.",
                                               service.build_config(json_schema=SMALL_SCHEMA, max_output_tokens=2048), args.limit)))
    describe("3. small structured JSON", step3)
    step4 = guarded(lambda: run_full_analysis(service, args.limit))
    describe("4. full BriefReady analysis", step4)
    report["steps"].update(minimal_text=step2, small_json=step3, full_analysis=step4)
    if args.repeat > 1:
        runs = [step4] + [guarded(lambda: run_full_analysis(service, args.limit)) for _ in range(args.repeat - 1)]
        for i, run in enumerate(runs[1:], start=2):
            describe(f"4. full analysis run {i}", run)
        ok = [r for r in runs if r.get("ok")]
        print(f"  Reliability: {len(ok)}/{len(runs)} single attempts succeeded (the app retries failed attempts).")
        report["repeat"] = runs

    if args.compare:
        models = [m.strip() for m in (args.models or ",".join(DEFAULT_COMPARE_MODELS)).split(",") if m.strip()]
        levels = [lv.strip().lower() for lv in (args.levels or ",".join(DEFAULT_COMPARE_LEVELS)).split(",") if lv.strip()]
        print("\nFull analysis with other settings:")
        for model in models:
            for lv in levels:
                svc = service_for(model, lv, args.limit)
                res = guarded(lambda: (svc.verify_model(), run_full_analysis(svc, args.limit))[1])
                describe(f"{model} / {lv}", res)
                report["compare"].append({"model": model, "thinking_level": lv, **res})

    _recommend(report)
    _save(report, args.report)
    return 0 if step4.get("ok") else 1


def _strip(result):
    result.pop("text", None)
    return result


def _recommend(report):
    candidates = [{"model": report["model"], "thinking_level": report["thinking_level"], **report["steps"]["full_analysis"]}]
    candidates += report["compare"]
    good = [c for c in candidates if c.get("ok") and c.get("summary", {}).get("quotesRejected", 0) <= 2]
    print()
    if not good:
        steps = report["steps"]
        if steps["minimal_text"].get("ok") and not steps["full_analysis"].get("ok"):
            print("Minimal requests work but the full analysis does not. Run again with --compare to find faster settings.")
        elif not steps["minimal_text"].get("ok"):
            print("Even a minimal request failed: the problem is the connection, key, quota or Gemini availability, not the prompt.")
        return
    best = min(good, key=lambda c: c["seconds"])
    verdict = "within" if best["seconds"] <= TARGET_SECONDS else "above"
    print(f"Fastest working full analysis: {best['model']} / thinking {best['thinking_level']} in {best['seconds']}s "
          f"({verdict} the {TARGET_SECONDS}s target).")
    if best["model"] != report["model"] or best["thinking_level"] != report["thinking_level"]:
        print("To use it, set in backend/.env:")
        print(f"  GEMINI_MODEL={best['model']}")
        print(f"  GEMINI_THINKING_LEVEL={best['thinking_level']}")


def _save(report, path):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    print(f"\nReport saved to {os.path.abspath(path)} (contains timings and counts only, no key or text).")


if __name__ == "__main__":
    sys.exit(main())
