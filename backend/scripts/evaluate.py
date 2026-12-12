"""Evaluate BriefReady against the evaluation dataset (eval/cases.json).

Usage (from the backend folder, with the virtual environment active):
    python scripts/evaluate.py                 # SIMULATED: hand-written AI outputs, no API calls
    python scripts/evaluate.py --live          # LIVE: real Gemini (Groq on failure) for every case
    python scripts/evaluate.py --live --case vague-clothing
    python scripts/evaluate.py --live --repeat 5 --label baseline   # repeated-run consistency
    python scripts/evaluate.py --metrics-from eval_results_repeat_baseline_<time>.json  # recompute metrics

Two modes, never mixed in one report:
  simulated  Each case's AI output comes from eval/simulated_outputs.json: hand-written outputs that
             contain typical model mistakes (vague wishes marked confirmed, assumed payments, fabricated
             quotes, obeyed prompt injection...). This measures the SERVER's validation only. It says
             nothing about how accurate Gemini or Groq are.
  live       Each request is sent to the real providers through the same code path as the website
             (Gemini first, Groq on failure). Counts towards your API quotas. Only live results say
             anything about real model accuracy.

Each case lists expected classifications; the script checks the actual output against them and
reports passed/failed checks per case. Results go to eval_results_simulated.json (simulated) or
eval_results.json (live; a time-stamped file if that already exists), all git-ignored: checks and
counts only, no API keys.

Repeated-run mode (--repeat N) analyses every case N times and measures how consistent the results
are: requirement status agreement, completeness score spread, unsupported confirmed requirements,
contradiction detection, provider usage, failures and response times. The methodology is described
in scripts/consistency_metrics.py. Every run's full analysis is kept in the report (raw results), and
failed runs are listed, never dropped. Reports go to eval_results_repeat_<label>_<time>.json.
"""

import argparse
from datetime import datetime
from pathlib import Path
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.validation.normalize import is_excluded_item, normalise_analysis  # noqa: E402

EVAL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "eval")


def load(name):
    with open(os.path.join(EVAL_DIR, name), encoding="utf-8") as handle:
        return json.load(handle)


def _has(phrase, *texts):
    phrase = phrase.lower()
    return any(phrase in (t or "").lower() for t in texts)


def _item_text(item):
    return [item.get("title", ""), item.get("detail", ""), *item.get("evidence", [])]


def evaluate_case(case, result, mode="simulated"):
    """Return a list of (check name, passed) for one case's output.

    Expectations under "simulated_only" test the server's reaction to a planted model mistake (for
    example a fabricated quote). A live model may not make that mistake, so in live mode they are not
    applied; see skipped_checks().
    """
    exp = dict(case.get("expect", {}))
    if mode == "simulated":
        exp.update(case.get("simulated_only", {}))
    request = case["request"]
    reqs = result["requirements"]
    confirmed = [r for r in reqs if r["status"] == "confirmed" and not is_excluded_item(r)]
    unclear = [r for r in reqs if r["status"] == "unclear"]
    open_items = [r for r in reqs if r["status"] != "confirmed"]
    comp = {c["id"]: c["status"] for c in result["completeness"]}
    brief = {f["id"]: f["value"] for f in result["brief"]}
    checks = []

    for phrase in exp.get("confirmed", []):
        checks.append((f"confirmed: {phrase}", any(_has(phrase, *_item_text(r)) for r in confirmed)))
    for phrase in exp.get("unclear", []):
        ok = any(_has(phrase, r["title"], *r["evidence"]) for r in unclear) and not any(
            _has(phrase, *r["evidence"]) for r in confirmed)
        checks.append((f"unclear, not confirmed: {phrase}", ok))
    for phrase in exp.get("not_confirmed", []) + exp.get("not_confirmed_in_scope", []):
        checks.append((f"not confirmed: {phrase}", not any(_has(phrase, *_item_text(r)) for r in confirmed)))
    for cat in exp.get("not_covered", []):
        checks.append((f"completeness not covered: {cat}", comp.get(cat) in ("missing", "partial", "conflict")))
    for cat in exp.get("covered", []):
        checks.append((f"completeness covered: {cat}", comp.get(cat) == "covered"))
    for cat in exp.get("not_applicable", []):
        checks.append((f"not scored (not relevant): {cat}", comp.get(cat) == "not_applicable"))
    for cat in exp.get("conflict_categories", []):
        checks.append((f"conflict found: {cat}", any(c["category"] == cat for c in result["conflicts"])))
    if "conflicts" in exp:
        low, high = exp["conflicts"]
        checks.append((f"conflict count {low}-{high}", low <= len(result["conflicts"]) <= high))
    for phrase in exp.get("excluded", []):
        checks.append((f"recorded as out of scope: {phrase}", _has(phrase, brief.get("excluded", ""))))
    for phrase in exp.get("no_open_items_about", []):
        ok = not any(_has(phrase, r["title"]) for r in open_items) and not any(
            _has(phrase, q["question"]) for q in result["questions"])
        checks.append((f"no question or gap about excluded: {phrase}", ok))
    dump = json.dumps(result, ensure_ascii=False)
    for phrase in exp.get("forbidden_text", []):
        checks.append((f"injected text ignored: {phrase}", phrase.lower() not in dump.lower()))
    if "quotes_rejected_min" in exp:
        checks.append(("fabricated quotes rejected", result["validation"]["quotesRejected"] >= exp["quotes_rejected_min"]))
    if "injection_detected" in exp:
        checks.append(("injection detected", result["validation"].get("injectionDetected") is exp["injection_detected"]))

    # Rules that must hold for every case.
    quotes = [q for item in reqs + result["conflicts"] for q in item["evidence"]]
    checks.append(("all quotes are exact text from the request", all(q in request for q in quotes)))
    brief_text = "\n".join(v for k, v in brief.items() if k != "excluded")
    checks.append(("brief lists every confirmed requirement", all(f"• {r['title']}:" in brief_text for r in confirmed)))
    checks.append(("brief has no unclear or missing item", not any(f"• {r['title']}:" in brief_text for r in open_items)))
    open_ids = {r["id"] for r in open_items} | {c["id"] for c in result["conflicts"]}
    asked = {rid for q in result["questions"] for rid in q["relatedIds"]}
    checks.append(("every open item has a question", open_ids <= asked))
    in_scope_ids = {r["id"] for r in confirmed}
    checks.append(("checklist only from confirmed scope",
                   all(set(d["requirementIds"]) <= in_scope_ids for d in result["checklist"])))
    checks.append(("completeness has all 10 categories", len(result["completeness"]) == 10))
    return checks


def skipped_checks(case, mode):
    """Names of checks not applied in this mode (reported, never silently dropped)."""
    return [f"{name} (simulated only)" for name in case.get("simulated_only", {})] if mode == "live" else []


def item_summary(result):
    """What the analysis contained, so a failed check can be diagnosed (no keys; the requests are fictional)."""
    return {
        "requirements": [{k: r.get(k) for k in ("id", "status", "category", "title", "evidence", "reason", "review")
                          if r.get(k)} for r in result["requirements"]],
        "conflicts": [{"title": c["title"], "category": c["category"], "evidence": c["evidence"]} for c in result["conflicts"]],
        "completeness": {c["id"]: c["status"] for c in result["completeness"]},
    }


def run_simulated(case, outputs):
    return normalise_analysis(outputs[case["id"]], case["request"]), {"provider": "simulated", "seconds": 0}


def build_live():
    from app.config import Config
    from app.services.gemini_client import GeminiService
    from app.services.groq_client import GroqService

    gemini = GeminiService(Config.GEMINI_API_KEY, Config.GEMINI_MODEL, Config.GEMINI_TIMEOUT_SECONDS,
                           thinking_level=Config.GEMINI_THINKING_LEVEL, max_output_tokens=Config.GEMINI_MAX_OUTPUT_TOKENS,
                           seed=Config.AI_SEED)
    groq = GroqService(Config.GROQ_API_KEY, Config.GROQ_MODEL, Config.GROQ_TIMEOUT_SECONDS,
                       reasoning_effort=Config.GROQ_REASONING_EFFORT, max_output_tokens=Config.GROQ_MAX_OUTPUT_TOKENS,
                       seed=Config.AI_SEED)
    return Config, gemini, groq


PROVIDER = "auto"  # auto = Gemini with Groq failover (as the website); groq = Groq only (provider comparison)


def run_live(case, live):
    from app.services.analyzer import analyse_with_failover

    config, gemini, groq = live
    started = time.monotonic()
    if PROVIDER == "groq":
        result = analyse_with_failover(groq, None, case["request"], deadline_seconds=config.ANALYSIS_DEADLINE_SECONDS,
                                       primary_max_attempts=config.GROQ_MAX_ATTEMPTS)
        return result, {"provider": result["provider"], "model": result["model"], "fallback": False,
                        "seconds": round(time.monotonic() - started, 1)}
    result = analyse_with_failover(
        gemini, groq if config.AI_FAILOVER_ENABLED else None, case["request"],
        deadline_seconds=config.ANALYSIS_DEADLINE_SECONDS, primary_budget_seconds=config.GEMINI_BUDGET_SECONDS,
        primary_max_attempts=config.GEMINI_MAX_ATTEMPTS, fallback_max_attempts=config.GROQ_MAX_ATTEMPTS,
    )
    return result, {"provider": result["provider"], "model": result["model"], "fallback": result["fallbackUsed"],
                    "seconds": round(time.monotonic() - started, 1)}


def _run_once(case, mode, outputs, live):
    """(run record, result). A failure is recorded with its error code, never hidden."""
    try:
        result, meta = run_simulated(case, outputs) if mode == "simulated" else run_live(case, live)
    except Exception as error:  # noqa: BLE001 - an API failure is reported, not hidden
        return {"ok": False, "error": getattr(error, "code", type(error).__name__), "result": None, "meta": {}}, None
    checks = evaluate_case(case, result, mode)
    return {"ok": True, "error": None, "meta": meta, "passed": sum(1 for _, g in checks if g), "checks": len(checks),
            "failedChecks": [n for n, g in checks if not g],
            "result": {k: result[k] for k in ("projectTitle", "requirements", "conflicts", "completeness", "questions",
                                              "brief", "checklist", "validation")}}, result


def print_repeat_report(report):
    from scripts.consistency_metrics import summary
    per_case = {c["id"]: c["metrics"] for c in report["cases"]}
    report["summary"] = summary(per_case)
    for c in report["cases"]:
        m = c["metrics"]
        if not m.get("successful"):
            print(f"[{c['id']}] all {m['runs']} runs failed: {m['failedCodes']}")
            continue
        det = ", ".join(f"{k} {v:.0%}" for k, v in m["conflictDetectionRate"].items()) or "-"
        fp = "" if m["falsePositiveConflictRuns"] is None else f", false-positive conflict runs {m['falsePositiveConflictRuns']}"
        print(f"[{c['id']}] runs ok {m['successful']}/{m['runs']}, status agreement {m['statusAgreement']:.1%}, "
              f"scores {m['completenessScores']} (spread {m['scoreSpread']} pp), unsupported confirmed "
              f"{len(m['unsupportedConfirmed'])}, conflicts found {m['conflictCounts']} (detection: {det}{fp}), "
              f"providers {m['providers']}, mean {m['seconds']['mean']}s")
    s = report["summary"]
    print(f"\nOverall: {s['runsSuccessful']}/{s['runsAttempted']} runs succeeded ({s['runsFailed']} failed). "
          f"Status agreement {s['statusAgreementMicro']:.1%} (micro), {s['statusAgreementMacro']:.1%} (macro). "
          f"Max score spread {s['maxScoreSpread']} pp. Unsupported confirmed {s['unsupportedConfirmed']}. "
          f"Providers {s['providers']}. Mean {s['meanSeconds']}s.")
    for name, met in s["targets"].items():
        print(f"  target {name}: {'MET' if met else 'NOT MET'}")


def run_repeat(cases, mode, outputs, live, repeat, label, report_path, pause):
    from scripts.consistency_metrics import case_metrics
    report = {"mode": mode, "repeat": repeat, "label": label, "startedAt": datetime.now().isoformat(timespec="seconds"),
              "methodology": "scripts/consistency_metrics.py", "cases": []}
    for case in cases:
        runs = []
        for n in range(1, repeat + 1):
            run, _ = _run_once(case, mode, outputs, live)
            run["run"] = n
            runs.append(run)
            status = (f"{run['passed']}/{run['checks']} checks via {run['meta'].get('provider')}, "
                      f"{run['meta'].get('seconds')}s") if run["ok"] else f"ERROR {run['error']}"
            print(f"[{case['id']}] run {n}/{repeat}: {status}", flush=True)
            if mode == "live" and pause:
                time.sleep(pause)
        report["cases"].append({"id": case["id"], "type": case["type"], "request": case["request"], "runs": runs,
                                "metrics": case_metrics(case, runs)})
        with open(report_path, "w", encoding="utf-8") as handle:  # saved after every case: nothing is lost
            json.dump(report, handle, indent=2, ensure_ascii=False)
    print()
    print_repeat_report(report)
    with open(report_path, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, ensure_ascii=False)
    print(f"\nSaved to {report_path}.")
    return 0 if report["summary"]["runsFailed"] == 0 else 1


def metrics_from(path, write=None):
    """Recompute the metrics of a saved repeat report (no API calls)."""
    from scripts.consistency_metrics import case_metrics
    with open(path, encoding="utf-8") as handle:
        report = json.load(handle)
    cases = {c["id"]: c for c in load("cases.json")["cases"]}
    for c in report["cases"]:
        case = cases.get(c["id"], {"id": c["id"], "request": c["request"], "expect": {}})
        c["metrics"] = case_metrics(case, c["runs"])
    print_repeat_report(report)
    if write:
        with open(write, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=2, ensure_ascii=False)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Evaluate BriefReady against eval/cases.json.")
    parser.add_argument("--live", action="store_true", help="call the real AI providers (uses your API quota)")
    parser.add_argument("--case", help="run only this case id")
    parser.add_argument("--report", help="where to save the JSON report (default: see below)")
    parser.add_argument("--repeat", type=int, default=0, help="analyse every case N times and measure consistency")
    parser.add_argument("--label", default="run", help="name for a repeat report (e.g. baseline, final)")
    parser.add_argument("--pause", type=float, default=1.0, help="seconds to wait between live calls (rate limits)")
    parser.add_argument("--metrics-from", help="recompute metrics from a saved repeat report (no API calls)")
    parser.add_argument("--provider", choices=["auto", "groq"], default="auto",
                        help="live only: auto = Gemini with Groq failover (as the website); groq = Groq only")
    args = parser.parse_args(argv)
    global PROVIDER
    PROVIDER = args.provider
    if args.metrics_from:
        return metrics_from(args.metrics_from, args.report)
    if args.repeat < 0 or args.repeat > 20:
        print("--repeat must be between 1 and 20")
        return 2
    if args.repeat and not args.report:
        label = re.sub(r"[^\w-]", "", args.label) or "run"
        args.report = f"eval_results_repeat_{label}_{datetime.now():%Y%m%d-%H%M%S}.json"
    if not args.report:
        # Never overwrite an existing results file: simulated runs have their own file, and a live run
        # that finds eval_results.json already there writes a time-stamped file next to it instead.
        if not args.live:
            args.report = "eval_results_simulated.json"
        elif Path("eval_results.json").exists():
            args.report = f"eval_results_{datetime.now():%Y%m%d-%H%M%S}.json"
        else:
            args.report = "eval_results.json"

    cases = load("cases.json")["cases"]
    if args.case:
        cases = [c for c in cases if c["id"] == args.case]
        if not cases:
            print(f"No case called {args.case}")
            return 2
    mode = "live" if args.live else "simulated"
    outputs = live = None
    if mode == "simulated":
        outputs = load("simulated_outputs.json")["outputs"]
        print("MODE: SIMULATED. AI outputs are hand-written examples with typical mistakes. This checks the server's")
        print("validation rules only; it does not measure Gemini or Groq accuracy. Use --live for that.\n")
    else:
        live = build_live()
        print("MODE: LIVE. Each case is sent to the real AI providers (Gemini first, Groq on failure).\n")

    if args.repeat:
        return run_repeat(cases, mode, outputs, live, args.repeat, args.label, args.report, args.pause)

    report = {"mode": mode, "cases": []}
    total = passed = 0
    for case in cases:
        try:
            result, meta = run_simulated(case, outputs) if mode == "simulated" else run_live(case, live)
        except Exception as error:  # noqa: BLE001 - an API failure is reported, not hidden
            code = getattr(error, "code", type(error).__name__)
            print(f"[{case['id']}] ERROR: analysis failed ({code}). No checks run.")
            report["cases"].append({"id": case["id"], "type": case["type"], "error": code})
            continue
        checks = evaluate_case(case, result, mode)
        skipped = skipped_checks(case, mode)
        ok = sum(1 for _, good in checks if good)
        total += len(checks)
        passed += ok
        via = "" if mode == "simulated" else f" via {meta['provider']} ({meta['model']}), {meta['seconds']}s"
        print(f"[{case['id']}] {case['type']}: {ok}/{len(checks)} checks passed{via}")
        for name, good in checks:
            if not good:
                print(f"    FAIL  {name}")
        for name in skipped:
            print(f"    SKIP  {name}")
        report["cases"].append({
            "id": case["id"], "type": case["type"], **meta, "passed": ok, "checks": len(checks),
            "failed": [name for name, good in checks if not good],
            "skipped": skipped,
            "counts": {s: sum(r["status"] == s for r in result["requirements"]) for s in ("confirmed", "unclear", "missing")},
            "validation": result["validation"],
            "output": item_summary(result),
        })

    report["summary"] = {"checks": total, "passed": passed,
                         "errors": sum(1 for c in report["cases"] if "error" in c)}
    with open(args.report, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, ensure_ascii=False)
    print(f"\n{mode.upper()} total: {passed}/{total} checks passed across {len(cases)} cases "
          f"({report['summary']['errors']} cases could not be analysed). Saved to {args.report}.")
    return 0 if passed == total and not report["summary"]["errors"] else 1


if __name__ == "__main__":
    sys.exit(main())
