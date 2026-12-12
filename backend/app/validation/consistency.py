"""Final consistency check over a normalised analysis (no AI call).

Run on every result after normalisation. It does not change anything: it lists contradictions
between sections (a confirmed item missing from the brief, an open item without a question, a
"covered" category with open items, an excluded topic that is still asked about...). The list is
returned as validation.consistencyIssues and logged, and the tests require it to be empty.
"""

from . import quality
from .scope import scope_issues

EXCLUDED_FIELD = "excluded"
PREFERENCES_FIELD = "preferences"


def _answer_quotes(item):
    clar = item.get("clarification")
    if not isinstance(clar, dict) or clar.get("outcome") != "resolved":
        return []
    return [q for q in clar.get("quotes") or [] if isinstance(q, str)]


def consistency_issues(analysis, request, answers=None):
    """answers: {answerId: answer text} for an analysis updated with client clarification answers.

    An item confirmed by a client answer has no quote in the request: it must instead have quotes that are
    found word for word in that answer. Without answers (a first analysis) such an item is an issue.
    """
    issues = []
    answers = answers or {}
    reqs = analysis["requirements"]
    conflicts = analysis["conflicts"]
    if not reqs and not conflicts:
        return issues  # an empty answer is rejected as malformed before it reaches anyone
    by_id = {r["id"]: r for r in reqs}
    if len(by_id) != len(reqs):
        issues.append("Duplicate requirement ids.")
    excluded = {r["id"] for r in reqs if r["status"] == "confirmed" and r["title"].lower().startswith(
        ("not required", "not needed", "out of scope", "excluded", "no "))}
    open_ids = {r["id"] for r in reqs if r["status"] != "confirmed"} | {c["id"] for c in conflicts}

    for r in reqs:
        answer_quotes = _answer_quotes(r)
        if r["status"] == "confirmed" and not r["evidence"] and not answer_quotes:
            issues.append(f"Confirmed item without evidence: {r['title']}")
        if answer_quotes:
            text = answers.get((r.get("clarification") or {}).get("answerId"), "")
            for q in answer_quotes:
                if q not in text:
                    issues.append(f"Quote not in the client's answer: {q[:40]}")
        if r["status"] == "missing" and r["evidence"]:
            issues.append(f"Missing item with evidence: {r['title']}")
        for q in r["evidence"]:
            if q not in request:
                issues.append(f"Quote not in the request: {q[:40]}")

    # Brief: every confirmed in-scope item once, preferences apart, exclusions only under Out of scope.
    brief = {f["id"]: f["value"] for f in analysis["brief"]}
    scope_text = "\n".join(v for k, v in brief.items() if k not in (EXCLUDED_FIELD, PREFERENCES_FIELD))
    for r in reqs:
        line = f"• {r['title']}:"
        if r["status"] != "confirmed":
            if line in "\n".join(brief.values()):
                issues.append(f"Open item listed in the brief: {r['title']}")
            continue
        if r["id"] in excluded:
            if line in scope_text:
                issues.append(f"Excluded item listed as scope: {r['title']}")
            continue
        field = brief.get(PREFERENCES_FIELD, "") if r.get("preference") else scope_text
        if line not in field:
            issues.append(f"Confirmed item missing from the brief: {r['title']}")
        if r.get("preference") and line in scope_text:
            issues.append(f"Preference listed as mandatory: {r['title']}")
        for q in list(r["evidence"]) + _answer_quotes(r):
            text = "\n".join(brief.values())
            if q not in text and not any(q[a:b].strip() in text for a, b in quality.clauses(q)):
                issues.append(f"Brief omits evidence of {r['title']}")

    # Questions: every open item asked, nothing else.
    asked = {rid for q in analysis["questions"] for rid in q["relatedIds"]}
    for rid in open_ids - asked:
        if len(analysis["questions"]) < 12:  # questions are capped; past the cap some can be unasked
            issues.append(f"Open item without a question: {rid}")
    for rid in asked - open_ids:
        issues.append(f"Question about a confirmed or unknown item: {rid}")
    for q in analysis["questions"]:
        related = [by_id.get(i) for i in q["relatedIds"]]
        if related and all(r and r["status"] == "missing" for r in related) and \
                quality.excluded_by_request(request, " ".join(r["title"] for r in related)):
            issues.append(f"Question about an excluded topic: {q['question'][:50]}")

    # Checklist: in-scope confirmed items only.
    in_scope = {r["id"] for r in reqs if r["status"] == "confirmed"} - excluded
    for task in analysis["checklist"]:
        for rid in task["requirementIds"]:
            if rid not in in_scope:
                issues.append(f"Checklist task for an item outside the confirmed scope: {task['text'][:40]}")

    # Completeness agrees with the items.
    for c in analysis["completeness"]:
        here = [r for r in reqs if r["category"] == c["id"]]
        conf = [r for r in here if r["status"] == "confirmed"]
        open_here = [r for r in here if r["status"] != "confirmed"] + [x for x in conflicts if x["category"] == c["id"]]
        if c["status"] == "covered" and open_here:
            issues.append(f"{c['label']} is covered but has open items")
        if c["status"] == "missing" and not [r for r in here if r["status"] == "missing"]:
            issues.append(f"{c['label']} is missing but no missing item is listed")
        if c["status"] == "conflict" and not [x for x in conflicts if x["category"] == c["id"]]:
            issues.append(f"{c['label']} is in conflict without a conflict")
        if c["status"] == "partial" and not (conf or [r for r in here if r["status"] == "unclear"]):
            issues.append(f"{c['label']} is partial without confirmed or unclear items")
        if c["status"] == "not_applicable" and [r for r in here if r["id"] not in excluded]:
            issues.append(f"{c['label']} is not relevant but has items")

    # Scope summary (Round 3 Improvement 3): confirmed scope only from confirmed items, every open item
    # in the unresolved scope, every scope-critical decision asked.
    issues.extend(scope_issues(analysis))
    return issues
