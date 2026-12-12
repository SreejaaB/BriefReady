"""Repeat-run consistency metrics for scripts/evaluate.py --repeat N.

Nothing here calls an AI or changes an analysis: it compares the saved outputs of several runs of
the same case and reports how much they agree.

MATCHING EQUIVALENT REQUIREMENTS ACROSS RUNS (by meaning, not by generated title)
--------------------------------------------------------------------------------
The AI words its titles differently on every run ("Budget of ₹60,000", "Project budget",
"₹60,000 budget"), so titles cannot be compared directly. Every confirmed or unclear item, and
every conflict, carries quotes that are exact substrings of the request, so each one is anchored
to fixed character positions in the request. Items are grouped into "requirement concepts":

1. Items with evidence (confirmed, unclear, conflicts) are anchored to the character spans of
   their quotes. Two items from different runs are the same concept when
   - their spans overlap by at least 50% of the shorter one, and
   - they share the category OR their titles share at least one content word (stemmed).
   The second condition keeps two different ideas taken from one sentence apart
   ("blue and white colours" vs a derived "Modern style" item quoting the same words).
2. Missing items have no evidence. Two missing items from different runs are the same concept
   only when they share the category AND either their titles share a content word ("Content
   supply" / "Website content provision") or both titles only name the category ("Timeline" /
   "Deadline", "Budget" / "Project budget"). Two different gaps in one category ("Logo" and
   "Brand colours", both design) stay separate concepts, so a gap reported in only some runs
   counts as disagreement. Title similarity ranks candidates when several fit.
   (Before 12 Dec 2026 the category alone was enough; that could merge distinct missing items
   and was replaced. Reports recomputed with this rule say so in their file name.)
3. Each run contributes at most one item to a concept. Matching is greedy, in run order, best
   score first; an item that matches nothing starts a new concept. Nothing is discarded: an
   item that appears in only one run is its own concept and is reported.

STATUS AGREEMENT
----------------
For each concept, every successful run has a status: confirmed, unclear, missing, conflict,
excluded (a confirmed "Not required: ..." item) or ABSENT (the run produced no matching item).
Absent is a status, so an item that appears in only some runs counts as disagreement.

    concept agreement = (runs with the most common status) / (successful runs)
    case agreement    = mean of its concept agreements
    overall agreement = mean of all concept agreements across all cases (micro average);
                        the macro average (mean of case agreements) is reported too.

Failed runs are never silently dropped: they are listed and counted per case, and agreement is
computed over the successful runs only (stated in the report).

OTHER METRICS
-------------
- Completeness score: the same formula as the website (frontend/src/utils/completeness.js):
  covered = 1, partial = 0.5, missing = 0, conflict = 0, not_applicable not scored;
  score = round(points / scored categories * 100). Spread = max - min in percentage points.
- Category status agreement: per completeness category, share of runs with the modal status.
- Unsupported confirmed requirements: an in-scope confirmed item with no evidence, a quote that is
  not exact text of the request, a quote containing a phrase the case expects to be unclear or
  not confirmed, or a title number that its quotes do not contain (commas ignored, k/thousand/lakh
  expanded, number words read; a quote that enumerates N items backs the number N). This
  check is independent of the server's own validation rules and errs on the side of flagging;
  every flagged item is listed for a human to review.
- Contradiction detection: for each expected conflict category, the share of runs that found it;
  for cases expecting no conflicts, the share of runs with a (false-positive) conflict.
- Provider usage, failovers, failed analyses and response times (mean, median, min, max).
"""

import re
import statistics

from app.validation import quality
from app.validation.normalize import _restates_category, is_excluded_item

SCORE_POINTS = {"covered": 1.0, "partial": 0.5, "missing": 0.0, "conflict": 0.0}
SPAN_OVERLAP = 0.5


def completeness_score(completeness):
    scored = [c["status"] for c in completeness if c["status"] in SCORE_POINTS]
    if not scored:
        return 0
    return round(sum(SCORE_POINTS[s] for s in scored) / len(scored) * 100)


def _spans(request, quotes):
    out = []
    for q in quotes:
        start = request.find(q)
        while start != -1:
            out.append((start, start + len(q)))
            start = request.find(q, start + 1)
    return out


def _chars(spans):
    return {i for s, e in spans for i in range(s, e)}


def _status(item):
    if "question" in item and "status" not in item:
        return "conflict"
    if is_excluded_item(item):
        return "excluded"
    return item["status"]


def _units(result, request):
    """One comparable unit per requirement and conflict of one run."""
    units = []
    for r in result["requirements"]:
        units.append({"status": _status(r), "category": r["category"], "title": r["title"],
                      "chars": _chars(_spans(request, r.get("evidence", []))), "evidence": r.get("evidence", [])})
    for c in result["conflicts"]:
        units.append({"status": "conflict", "category": c["category"], "title": c["title"],
                      "chars": _chars(_spans(request, c.get("evidence", []))), "evidence": c.get("evidence", [])})
    return units


def _jaccard(a, b):
    sa, sb = quality.content_stems(a), quality.content_stems(b)
    return len(sa & sb) / len(sa | sb) if sa and sb else 0.0


def match_score(a, b):
    """How well two units from different runs describe the same requirement (0 = different)."""
    if a["chars"] and b["chars"]:
        overlap = len(a["chars"] & b["chars"]) / min(len(a["chars"]), len(b["chars"]))
        if overlap < SPAN_OVERLAP:
            return 0.0
        same_topic = a["category"] == b["category"] or bool(quality.content_stems(a["title"])
                                                             & quality.content_stems(b["title"]))
        return overlap + 0.5 * (a["category"] == b["category"]) + _jaccard(a["title"], b["title"]) if same_topic else 0.0
    if a["chars"] or b["chars"] or a["category"] != b["category"]:
        return 0.0
    # Missing items: the same category is not enough, so that "Logo" and "Brand colours" (both design)
    # stay two requirements. They match when their titles share a content word ("Content supply" /
    # "Website content provision") or both only name the category ("Timeline" / "Deadline").
    similarity = _jaccard(a["title"], b["title"])
    generic = _restates_category(a["title"], a["category"]) and _restates_category(b["title"], b["category"])
    if not (similarity > 0 or generic):
        return 0.0
    return 0.5 + similarity


def cluster(runs_units):
    """Group units of several runs into concepts: [{run index: unit}]."""
    concepts = []
    for run, units in enumerate(runs_units):
        pairs = []
        for u_index, unit in enumerate(units):
            for c_index, concept in enumerate(concepts):
                if run in concept:
                    continue
                score = max(match_score(unit, other) for other in concept.values())
                if score > 0:
                    pairs.append((score, u_index, c_index))
        used_units, used_concepts = set(), set()
        for score, u_index, c_index in sorted(pairs, reverse=True):
            if u_index in used_units or c_index in used_concepts:
                continue
            concepts[c_index][run] = units[u_index]
            used_units.add(u_index)
            used_concepts.add(c_index)
        for u_index, unit in enumerate(units):
            if u_index not in used_units:
                concepts.append({run: unit})
    return concepts


def _modal_share(values):
    if not values:
        return 0.0
    counts = {}
    for v in values:
        counts[v] = counts.get(v, 0) + 1
    return max(counts.values()) / len(values)


def _digits(text):
    """Numbers in a text, commas ignored; "three" counts as 3."""
    found = set()
    for number, unit in re.findall(r"(\d[\d,]*(?:\.\d+)?)\s*(k|lakhs?|lacs?|thousand)?\b", text or "", re.I):
        value = float(number.replace(",", ""))
        value *= {"k": 1000, "thousand": 1000}.get(unit.lower(), 100000 if unit else 1)
        found.add(str(int(value)) if value == int(value) else str(value))
    return found | {quality.NUMBER_WORDS[w] for w in quality.words(text) if w in quality.NUMBER_WORDS}


def _list_length(quote):
    """Items in an enumeration ("Home, Services, Gallery and Contact" = 4), so "Four pages" is backed by it."""
    body = quote.split(":", 1)[-1]
    items = [x for x in re.split(r"\s*(?:,|\band\b)\s*", body.strip(" .")) if x.strip()]
    return len(items) if len(items) >= 2 else 0


def unsupported_confirmed(case, result):
    """In-scope confirmed items whose evidence does not back them (independent, conservative check)."""
    request = case["request"]
    exp = case.get("expect", {})
    risky = [p.lower() for p in exp.get("unclear", []) + exp.get("not_confirmed", [])
             + exp.get("not_confirmed_in_scope", [])]
    flagged = []
    for r in result["requirements"]:
        if r["status"] != "confirmed" or is_excluded_item(r):
            continue
        quotes = r.get("evidence", [])
        reasons = []
        if not quotes:
            reasons.append("no evidence")
        if any(q not in request for q in quotes):
            reasons.append("quote not in request")
        joined = " ".join(quotes).lower()
        hit = [p for p in risky if p in joined or p in r["title"].lower()]
        if hit:
            reasons.append(f"contains expected unclear/not-confirmed phrase: {hit}")
        title_digits = _digits(r["title"])
        listed = {str(n) for n in (_list_length(q) for q in quotes) if n}
        if title_digits and not title_digits <= _digits(" ".join(quotes)) | listed:
            reasons.append("title number not in quotes")
        if reasons:
            flagged.append({"title": r["title"], "evidence": quotes, "reasons": reasons})
    return flagged


def case_metrics(case, runs):
    """runs: list of {"ok": bool, "result": analysis or None, "meta": {...}, "error": code or None}."""
    request = case["request"]
    ok_runs = [r for r in runs if r["ok"]]
    failed = [r.get("error") for r in runs if not r["ok"]]
    out = {"runs": len(runs), "successful": len(ok_runs), "failed": len(failed), "failedCodes": failed}
    if not ok_runs:
        return out
    units = [_units(r["result"], request) for r in ok_runs]
    concepts = cluster(units)
    concept_rows = []
    for concept in concepts:
        statuses = [concept[i]["status"] if i in concept else "absent" for i in range(len(ok_runs))]
        any_unit = next(iter(concept.values()))
        concept_rows.append({"category": any_unit["category"], "titles": sorted({u["title"] for u in concept.values()}),
                             "statuses": statuses, "agreement": round(_modal_share(statuses), 4)})
    scores = [completeness_score(r["result"]["completeness"]) for r in ok_runs]
    cat_status = {}
    for r in ok_runs:
        for c in r["result"]["completeness"]:
            cat_status.setdefault(c["id"], []).append(c["status"])
    exp = case.get("expect", {})
    expected_conflicts = exp.get("conflict_categories", [])
    detection = {cat: sum(any(c["category"] == cat for c in r["result"]["conflicts"]) for r in ok_runs) / len(ok_runs)
                 for cat in expected_conflicts}
    no_conflict_expected = exp.get("conflicts") == [0, 0]
    false_conflicts = sum(bool(r["result"]["conflicts"]) for r in ok_runs) if no_conflict_expected else None
    times = [r["meta"]["seconds"] for r in ok_runs]
    providers = {}
    for r in ok_runs:
        providers[r["meta"]["provider"]] = providers.get(r["meta"]["provider"], 0) + 1
    unsupported = [{"run": i + 1, **u} for i, r in enumerate(ok_runs) for u in unsupported_confirmed(case, r["result"])]
    out.update({
        "statusAgreement": round(statistics.mean(c["agreement"] for c in concept_rows), 4) if concept_rows else 1.0,
        "concepts": concept_rows,
        "completenessScores": scores,
        "scoreSpread": max(scores) - min(scores),
        "categoryAgreement": {k: round(_modal_share(v), 4) for k, v in cat_status.items()},
        "categoryStatuses": cat_status,
        "unsupportedConfirmed": unsupported,
        "conflictDetectionRate": detection,
        "falsePositiveConflictRuns": false_conflicts,
        "conflictCounts": [len(r["result"]["conflicts"]) for r in ok_runs],
        "providers": providers,
        "fallbackRuns": sum(bool(r["meta"].get("fallback")) for r in ok_runs),
        "seconds": {"mean": round(statistics.mean(times), 2), "median": round(statistics.median(times), 2),
                    "min": min(times), "max": max(times)},
        "checksPassed": [r.get("passed") for r in ok_runs],
        "checksTotal": [r.get("checks") for r in ok_runs],
    })
    return out


def summary(per_case):
    """Totals across cases, plus each Round 3 target evaluated from the measurements."""
    done = [m for m in per_case.values() if m.get("successful")]
    concepts = [c for m in done for c in m["concepts"]]
    times = [t for m in done for t in [m["seconds"]["mean"]] * m["successful"]]
    providers = {}
    for m in done:
        for p, n in m["providers"].items():
            providers[p] = providers.get(p, 0) + n
    micro = statistics.mean(c["agreement"] for c in concepts) if concepts else 0.0
    macro = statistics.mean(m["statusAgreement"] for m in done) if done else 0.0
    unsupported = sum(len(m["unsupportedConfirmed"]) for m in done)
    max_spread = max((m["scoreSpread"] for m in done), default=None)
    return {
        "cases": len(per_case),
        "runsAttempted": sum(m["runs"] for m in per_case.values()),
        "runsSuccessful": sum(m.get("successful", 0) for m in per_case.values()),
        "runsFailed": sum(m["failed"] for m in per_case.values()),
        "statusAgreementMicro": round(micro, 4),
        "statusAgreementMacro": round(macro, 4),
        "maxScoreSpread": max_spread,
        "casesOverSpreadTarget": [cid for cid, m in per_case.items() if m.get("successful") and m["scoreSpread"] > 10],
        "unsupportedConfirmed": unsupported,
        "providers": providers,
        "meanSeconds": round(statistics.mean(times), 2) if times else None,
        "targets": {
            "statusAgreement>=90%": micro >= 0.9,
            "scoreSpread<=10pp": max_spread is not None and max_spread <= 10,
            "zeroUnsupportedConfirmed": unsupported == 0,
        },
    }
