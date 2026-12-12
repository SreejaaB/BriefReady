"""Scope-intelligence evaluation (Round 3, Improvement 3).

    python -X utf8 scripts/evaluate_scope.py                    # SIMULATED: hand-written AI outputs, no API calls
    python -X utf8 scripts/evaluate_scope.py --live [--pause 4] [--provider groq] [--label name]
    python -X utf8 scripts/evaluate_scope.py --case branding-logo

Dataset: eval/scope_cases.json (23 scenarios: websites, apps, software, logo, print, video, marketing,
writing, mixed and unknown project types, vague, contradictory, already-answered and duplicate-heavy
requests). Each case has a ground truth written from the request alone:
  types     the project types a person reads in the request ([] = not stated)
  critical  unresolved decisions that change scope, budget or deadline (must all be covered)
  other     further open decisions that are legitimate to ask about
  forbidden topics that must not be asked (already answered, or irrelevant for this kind of project)

Scoring (transparent and keyword based; the code under test is never consulted for the labels):
  A question "matches" a decision when one of the decision's keywords (see KEYWORDS, or the case's own
  keywords) appears in the question text (client quotes “…” removed) or in the titles of the items it
  is linked to.
  relevant   linked to at least one item, has an impact sentence, matches at least one listed decision
             (critical or other), and its text matches no forbidden topic.
  duplicate  a question whose matched decisions were all matched by one earlier question.
  coverage   a critical decision is covered when a question matches it AND it appears in the scope
             summary's unresolved decisions (matched on decision title, category label and item titles).
Targets (Round 3 commitments): relevance >= 90%, duplicates <= 5%, coverage = 100%.
Also reported: project-type accuracy, confirmed scope backed by the client's words, impacts and questions
without invented figures, and consistency issues.

Simulated mode measures BriefReady's validation on top of a fixed, imperfect AI output. It says nothing
about Gemini or Groq. The same metrics on the raw AI questions (before BriefReady) are shown for
comparison. Live mode sends each request through the real providers (same code path as the website)
and counts towards API quotas. Results: eval_results_scope_<mode>[_label]_<time>.json (git-ignored).
"""

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.validation.normalize import normalise_analysis  # noqa: E402

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASES_FILE = os.path.join(BACKEND, "eval", "scope_cases.json")

KEYWORDS = {
    "budget": ["budget", "cost", "price", "spend", "afford", "cheap", "₹"],
    "timeline": ["deadline", "date", "when ", "when?", "launch date", "ready", "timeline", "schedule", "start", "released",
                 "go live", "in hand", "by when", "month end", "quickly", "festive"],
    "pages": ["page", "section", "sitemap"],
    "payment": ["pay", "payment", "card", "cash", "upi", "checkout", "gateway"],
    "content": ["photo", "text", "content", "footage", "script", "material", "images", "copy", "printed on",
                "details", "data", "sources", "facts", "background information", "videos"],
    "design": ["design", "style", "colour", "color", "look", "feel", "tone", "simple", "premium",
               "formal", "earthy", "attractive", "modern"],
    "technical": ["domain", "hosting", "host", "server", "app store", "publish", "deploy", "cloud"],
    "acceptance": ["complete", "approv", "sign-off", "sign off", "accept", "success", "measure", "revision", "test"],
    "deliverable": ["deliver", "what exactly", "what should be made", "what do you need", "what would you like us to",
                    "what kind of"],
    "features": ["feature", "function", "able to", "include", "must have", "must the app", "should the app",
                 "should the system", "should customers"],
    "deliverables": ["format", "files", "concepts", "deliverable"],
    "sizes": ["size", "dimension"],
}
GENERIC = re.compile(r"\b(any other requirements|anything else|more details|more information|tell us more)\b", re.I)
_QUOTE = re.compile(r"“[^”]*”")
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def load_cases():
    with open(CASES_FILE, encoding="utf-8") as fh:
        return json.load(fh)["cases"]


def _matches(text, words):
    low = text.lower()
    return any(w.lower() in low for w in words)


def score_questions(case, questions, titles):
    """Per-question relevance and duplicate flags. `titles` maps item ids to titles (may be empty for raw output)."""
    exp = case["expect"]
    kw = dict(KEYWORDS)
    kw.update(exp.get("keywords", {}))
    listed = exp["critical"] + exp["other"]
    forbidden = exp["forbidden"]
    earlier = []  # the decision set of every earlier question
    rows = []
    for q in questions:
        text = _QUOTE.sub(" ", q.get("question", ""))
        linked = " ".join(titles.get(r, "") for r in q.get("relatedIds", []))
        decisions = {d for d in listed if _matches(text + " " + linked, kw.get(d, [d]))}
        bad = [f for f in forbidden if _matches(text, kw.get(f, [f]) if f in exp.get("keywords", {}) else [f])]
        relevant = bool(q.get("relatedIds")) and bool((q.get("impact") or "").strip()) and bool(decisions) \
            and not bad and not GENERIC.search(text)
        # A duplicate asks nothing that one earlier question did not already ask.
        duplicate = bool(decisions) and any(decisions <= e for e in earlier)
        earlier.append(decisions)
        rows.append({"question": q.get("question", ""), "decisions": sorted(decisions), "forbidden": bad,
                     "relevant": relevant, "duplicate": duplicate})
    return rows


def coverage(case, analysis, rows):
    exp = case["expect"]
    kw = dict(KEYWORDS)
    kw.update(exp.get("keywords", {}))
    asked = {d for r in rows for d in r["decisions"]}
    titles = {i["id"]: i["title"] for i in analysis["requirements"] + analysis["conflicts"]}
    unresolved = analysis.get("scope", {}).get("unresolved", [])
    out = {}
    for d in exp["critical"]:
        in_scope = any(_matches(" ".join([u["title"], u.get("categoryLabel", "")] + [titles.get(i, "") for i in u["itemIds"]]),
                                kw.get(d, [d])) for u in unresolved)
        out[d] = {"asked": d in asked, "inScope": in_scope, "covered": d in asked and in_scope}
    return out


def evaluate(case, analysis, raw=None):
    titles = {i["id"]: i["title"] for i in analysis["requirements"] + analysis["conflicts"]}
    rows = score_questions(case, analysis["questions"], titles)
    cov = coverage(case, analysis, rows)
    scope = analysis.get("scope") or {}
    request = case["request"]
    known = {n.replace(",", "") for n in _NUMBER.findall(request)}
    invented = [q["question"] for q in analysis["questions"]
                if any(n.replace(",", "") not in known for n in _NUMBER.findall(q["question"] + " " + q.get("impact", "")))]
    by_id = {r["id"]: r for r in analysis["requirements"]}
    unbacked = [c["title"] for c in scope.get("confirmed", [])
                if not by_id.get(c["id"]) or by_id[c["id"]]["status"] != "confirmed"
                or not all(q in request for q in by_id[c["id"]]["evidence"]) or not by_id[c["id"]]["evidence"]]
    out = {
        "id": case["id"], "tags": case["tags"],
        "projectType": {"expected": sorted(case["expect"]["types"]),
                        "actual": sorted(scope.get("projectType", {}).get("types", [])),
                        "label": scope.get("projectType", {}).get("label")},
        "questions": rows, "coverage": cov,
        "inventedFigures": invented, "unbackedConfirmed": unbacked,
        "consistencyIssues": analysis.get("validation", {}).get("consistencyIssues", []),
        "scopeSummary": scope.get("summary"),
    }
    out["projectType"]["correct"] = out["projectType"]["expected"] == out["projectType"]["actual"]
    if raw is not None:
        out["rawQuestions"] = score_questions(case, raw.get("questions") or [], {})
    return out


def totals(results, key="questions"):
    qs = [q for r in results for q in r.get(key, [])]
    crit = [c for r in results for c in r["coverage"].values()] if key == "questions" else []
    t = {"questions": len(qs), "relevant": sum(q["relevant"] for q in qs), "duplicates": sum(q["duplicate"] for q in qs)}
    t["relevance"] = round(100 * t["relevant"] / t["questions"], 1) if qs else None
    t["duplicateRate"] = round(100 * t["duplicates"] / t["questions"], 1) if qs else None
    if key == "questions":
        t["criticalDecisions"] = len(crit)
        t["criticalCovered"] = sum(c["covered"] for c in crit)
        t["coverage"] = round(100 * t["criticalCovered"] / len(crit), 1) if crit else None
        t["typeCorrect"] = sum(r["projectType"]["correct"] for r in results)
        t["cases"] = len(results)
        t["inventedFigures"] = sum(len(r["inventedFigures"]) for r in results)
        t["unbackedConfirmed"] = sum(len(r["unbackedConfirmed"]) for r in results)
        t["consistencyIssues"] = sum(len(r["consistencyIssues"]) for r in results)
    return t


def run_live(case, provider_mode):
    """The website's analysis path, keeping the raw AI output for the before/after comparison."""
    from scripts.evaluate import build_live
    import app.services.analyzer as analyzer
    from app.services.analyzer import analyse_with_failover

    config, gemini, groq = build_live()
    captured = {}
    original = analyzer.normalise_analysis

    def capture(raw, request_text):
        captured["raw"] = raw
        return original(raw, request_text)

    analyzer.normalise_analysis = capture
    try:
        if provider_mode == "groq":
            result = analyse_with_failover(groq, None, case["request"], deadline_seconds=config.ANALYSIS_DEADLINE_SECONDS,
                                           primary_max_attempts=config.GROQ_MAX_ATTEMPTS)
        else:
            result = analyse_with_failover(
                gemini, groq if config.AI_FAILOVER_ENABLED else None, case["request"],
                deadline_seconds=config.ANALYSIS_DEADLINE_SECONDS, primary_budget_seconds=config.GEMINI_BUDGET_SECONDS,
                primary_max_attempts=config.GEMINI_MAX_ATTEMPTS, fallback_max_attempts=config.GROQ_MAX_ATTEMPTS)
    finally:
        analyzer.normalise_analysis = original
    return result, captured.get("raw")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="call the real AI providers (uses your API quota)")
    parser.add_argument("--provider", choices=["auto", "groq"], default="auto")
    parser.add_argument("--case", help="run one case")
    parser.add_argument("--pause", type=float, default=4.0, help="seconds between live calls")
    parser.add_argument("--label", default="")
    args = parser.parse_args(argv)
    sys.path.insert(0, BACKEND)
    cases = [c for c in load_cases() if not args.case or c["id"] == args.case]
    mode = "live" if args.live else "simulated"
    print(f"Mode: {mode.upper()}" + (" (hand-written AI outputs: measures BriefReady's checks, not Gemini or Groq)"
                                     if mode == "simulated" else f" (provider: {args.provider})"))
    results, failures = [], []
    for n, case in enumerate(cases):
        started = time.monotonic()
        try:
            if mode == "simulated":
                raw = case["simulated"]
                analysis = normalise_analysis(json.loads(json.dumps(raw)), case["request"])
                meta = {"provider": "simulated"}
            else:
                analysis, raw = run_live(case, args.provider)
                meta = {"provider": analysis.get("provider"), "model": analysis.get("model"),
                        "fallback": analysis.get("fallbackUsed")}
        except Exception as error:  # noqa: BLE001 - reported, never hidden
            failures.append({"id": case["id"], "error": getattr(error, "code", type(error).__name__)})
            print(f"[{case['id']}] FAILED: {failures[-1]['error']}")
            continue
        r = evaluate(case, analysis, raw)
        r["meta"] = {**meta, "seconds": round(time.monotonic() - started, 1)}
        r["analysis"] = {k: analysis.get(k) for k in ("requirements", "conflicts", "questions", "completeness", "scope")}
        results.append(r)
        qs = r["questions"]
        cov = r["coverage"]
        print(f"[{case['id']}] type {'ok' if r['projectType']['correct'] else 'WRONG'} ({r['projectType']['label']}); "
              f"relevant {sum(q['relevant'] for q in qs)}/{len(qs)}; duplicates {sum(q['duplicate'] for q in qs)}; "
              f"critical covered {sum(c['covered'] for c in cov.values())}/{len(cov)}")
        for q in qs:
            if not q["relevant"] or q["duplicate"]:
                print(f"    {'DUPLICATE' if q['duplicate'] else 'NOT RELEVANT'}: {q['question'][:110]} "
                      f"(decisions {q['decisions']}, forbidden {q['forbidden']})")
        for d, c in cov.items():
            if not c["covered"]:
                print(f"    NOT COVERED: {d} (asked {c['asked']}, in scope {c['inScope']})")
        if mode == "live" and n < len(cases) - 1:
            time.sleep(args.pause)
    after = totals(results)
    before = totals(results, "rawQuestions")
    print()
    print(f"{mode.upper()} results over {after['cases']} cases ({len(failures)} failed to run)")
    print(f"  Question relevance:      {after['relevance']}%  ({after['relevant']}/{after['questions']})   target >= 90%")
    print(f"  Duplicate questions:     {after['duplicateRate']}%  ({after['duplicates']}/{after['questions']})   target <= 5%")
    print(f"  Critical coverage:       {after['coverage']}%  ({after['criticalCovered']}/{after['criticalDecisions']})   target 100%")
    print(f"  Project type correct:    {after['typeCorrect']}/{after['cases']}")
    print(f"  Invented figures: {after['inventedFigures']}; confirmed scope not backed by the request: "
          f"{after['unbackedConfirmed']}; consistency issues: {after['consistencyIssues']}")
    if before["questions"]:
        print(f"  Raw AI questions before BriefReady's checks: relevance {before['relevance']}% "
              f"({before['relevant']}/{before['questions']}), duplicates {before['duplicateRate']}% "
              f"({before['duplicates']}/{before['questions']})")
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    name = f"eval_results_scope_{mode}{'_' + args.label if args.label else ''}_{stamp}.json"
    with open(os.path.join(BACKEND, name), "w", encoding="utf-8") as fh:
        json.dump({"mode": mode, "provider": args.provider if mode == "live" else "simulated",
                   "generatedAt": datetime.now().isoformat(timespec="seconds"), "totals": after, "rawTotals": before,
                   "failures": failures, "cases": results}, fh, ensure_ascii=False, indent=1)
    print(f"Saved to {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
