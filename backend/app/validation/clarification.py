"""Applying a client's clarification answers to an analysis (no AI call in this module).

The AI proposes, for every item a question is about, whether the client's answer resolves it
(services/clarifier.py). This module decides, with the same deterministic rules as the first
analysis, whether that proposal is accepted, and rebuilds every section from the result.

Principles
- The original request is never changed. Answers are separate evidence: an item confirmed by an
  answer quotes the answer word for word (`clarification.quotes`), and the request quotes it had
  before are kept as `originalEvidence` (history), so request highlighting stays exact.
- Nothing is upgraded beyond what the AI said, and an AI "resolved" is accepted only when the rules
  agree: the quote is really in the answer (and not in injected instructions), it supports the title,
  it is not vague, hedged, conditional or approximate, budgets and dates are single explicit values,
  page lists and payment decisions do not contradict themselves, and nothing contradicts a requirement
  that is already confirmed (by the request or by an earlier answer).
- State is rebuilt from the analysis returned by /api/analyze (the "base") and the ordered list of
  applied answers on every call. Applying the same answer again, revising it or removing it therefore
  never leaves duplicates or outdated decisions behind.
- Requirement, conflict, question and task ids from the base are kept, so references across the
  workspace (and the user's edits, ticks and answers in the browser) stay attached.
"""

import copy
import re

from . import contradictions, money, quality, recovery, scope
from .categories import COMPLETENESS_CATEGORIES, REQUIREMENT_CATEGORIES, REQUIREMENT_STATUSES
from .consistency import consistency_issues
from .evidence import verify_quotes
from .normalize import COVERED_BY, LIMITS, build_sections, is_excluded_item

OUTCOMES = ("resolved", "partial", "contradictory", "unrelated")
MAX_FOLLOW_UP_DEPTH = 4

NOT_FOUND = "BriefReady could not find the supporting words in the client's answer, so this stays open."
INJECTION_REASON = ("The answer contains instructions addressed to the tool rather than project information. "
                    "They were ignored.")
NOT_ASSESSED = "The AI did not assess this point. Check the answer yourself or ask the client again."
ASSUMED_REASON = "The proposed requirement adds functionality that neither the request nor the answer mentions."
UNSUPPORTED = "The answer does not clearly state this. Ask the client to confirm it."
NO_BUDGET = "The answer does not give one clear budget amount."
NO_DATE = "The answer does not give one definite date or duration."
NO_PAGES = "The answer does not give a clear list or number of pages."
NO_PAYMENT = "The answer does not say clearly how customers will pay."
ALTERNATIVES = "The answer offers alternatives instead of one decision."
PAGES_SELF = "The answer's page count and the pages it lists do not match."
PAYMENT_SELF = "The answer's payment statements contradict each other."
DATES_SELF = "The answer gives more than one deadline."
EXCLUDED_REASON = "The original request says this is not needed, so the answer contradicts it."

_FIRM_LATER = re.compile(r"\b(?:no|not) later than\b", re.I)
_ANSWER_ID = re.compile(r"^[A-Za-z0-9_.:-]{1,60}$")


def valid_id(value):
    return isinstance(value, str) and bool(_ANSWER_ID.match(value))


def _text(value, limit):
    if not isinstance(value, str):
        return ""
    return " ".join(value.split())[:limit].strip()


def _overlaps(a, b):
    return any(s1 < e2 and s2 < e1 for s1, e1 in a for s2, e2 in b)


def _spans(text, quotes):
    out = []
    for q in quotes:
        start = text.find(q)
        while start != -1:
            out.append((start, start + len(q)))
            start = text.find(q, start + 1)
    return out


def _sentences_with(text, quotes):
    """The sentences of `text` that contain any of `quotes` (hedges are judged in the whole sentence)."""
    spans = _spans(text, quotes)
    out = []
    for m in quality.SENTENCE.finditer(text):
        if any(s < m.end() and m.start() < e for s, e in spans):
            out.append(m.group(0))
    return " ".join(out) or " ".join(quotes)


def _hedge(category, sentence):
    """The hedge or condition in a sentence that makes an answer not definite, or None."""
    text = _FIRM_LATER.sub(" ", sentence)
    if category in ("budget", "timeline"):
        m = recovery.HEDGE.search(text)
    else:
        m = contradictions.HEDGE.search(text) or contradictions.CONDITION.search(text) or re.search(r"\?", text)
    return m.group(0) if m else None


def _amounts(quotes):
    return [a for q in quotes for a in money.budget_amounts(q)]


def _deadline_value(text):
    date = contradictions.parse_date(text)
    if date:
        return ("date", date[0], date[1], date[2])
    duration = contradictions.parse_duration(text)
    if duration:
        return ("days", duration[0])
    return None


def _item_quotes(item):
    """Everything that currently backs a confirmed item: request quotes and client-answer quotes."""
    clar = item.get("clarification") or {}
    answer = clar.get("quotes") if clar.get("outcome") == "resolved" else []
    return list(item.get("evidence") or []) + list(answer or [])


# ---------------------------------------------------------------- state
class State:
    """The analysis being rebuilt: requirements and conflicts by id, in the base order."""

    def __init__(self, base):
        self.requirements = [copy.deepcopy(r) for r in base["requirements"]]
        self.conflicts = [copy.deepcopy(c) for c in base["conflicts"]]

    def get(self, target_id):
        for r in self.requirements:
            if r["id"] == target_id:
                return r, "item"
        for c in self.conflicts:
            if c["id"] == target_id:
                return c, "conflict"
        return None, None

    def confirmed(self, category, exclude_id=None):
        return [r for r in self.requirements if r["status"] == "confirmed" and r["category"] == category
                and r["id"] != exclude_id and not is_excluded_item(r)]


# ---------------------------------------------------------------- validation of one proposal
def check_resolution(request, state, answer, target, kind, proposal):
    """Decide whether an AI "resolved" proposal is accepted.

    Returns (outcome, reason, title, detail, quotes). outcome is "resolved", "partial" or "contradictory".
    """
    category = target["category"]
    injected = quality.injection_spans(answer)
    quotes, _ = verify_quotes(answer, proposal.get("evidence") or [])
    quotes = [q for q in quotes if not _overlaps(_spans(answer, [q]), injected)]
    title = _text(proposal.get("title"), LIMITS["title"])
    detail = _text(proposal.get("detail"), LIMITS["detail"]) or title
    if not quotes:
        return "partial", (INJECTION_REASON if injected else NOT_FOUND), title, detail, []
    if not title or quality.title_from_injection(answer, title, injected):
        title = target.get("title") or ""
    if quality.assumed_functionality(request + "\n" + answer, title + " " + detail):
        return "partial", ASSUMED_REASON, title, detail, quotes

    sentence = _sentences_with(answer, quotes)
    hedge = _hedge(category, sentence)
    if hedge:
        return "partial", f"The answer is not definite (“{hedge}”), so it cannot be relied on yet.", title, detail, quotes

    # Budgets and deadlines: one explicit value, read by the same rules as the request.
    if category == "budget":
        found = recovery.explicit_budget(answer, injected)
        if not found:
            return "partial", NO_BUDGET, title, detail, quotes
        doubt = recovery.amount_doubt(answer, [found[0]])
        if doubt:
            return "partial", doubt.replace("The request gives", "The answer gives"), title, detail, quotes
        quote, fixed_title = found
        quotes = [quote]
        if not quality.supports(title, quotes, detail, category) or quality.contradicts_specifics(title, quotes):
            title = fixed_title
        if quality.contradicts_specifics(detail, quotes):
            detail = quote
    elif category == "timeline":
        statements = contradictions.deadline_statements(answer, injected)
        values = {v for _, v, _ in statements}
        if len(values) > 1:
            return "contradictory", DATES_SELF, title, detail, quotes
        found = recovery.explicit_deadline(answer, injected)
        if found:
            quote, fixed_title = found
            quotes = [quote]
        else:
            # A bare date ("15 March 2027") answers a deadline question: exactly one date or duration, no window.
            joined = " ".join(quotes)
            value = _deadline_value(joined)
            rest = _deadline_value(answer.replace(joined, " ", 1)) if value else None
            if not value or rest or re.search(r"\b(?:between|either|or)\b", sentence, re.I):
                return "partial", NO_DATE, title, detail, quotes
            fixed_title = "Deadline: " + joined[:60]
        if not quality.supports(title, quotes, detail, category) or quality.contradicts_specifics(title, quotes):
            title = fixed_title
    elif category == "pages":
        findings = [f for f in contradictions.detect(answer, (), injected) if f["category"] == "pages"]
        if findings:
            return "contradictory", PAGES_SELF, title, detail, quotes
        listed = contradictions.page_requests(answer, injected) or contradictions.page_counts(answer, injected) or \
            len(quality.PAGE_NAMES & set(quality.words(" ".join(quotes)))) >= 2
        if not listed:
            return "partial", NO_PAGES, title, detail, quotes
        if re.search(r"\b(?:or|either)\b", sentence, re.I):
            return "partial", ALTERNATIVES, title, detail, quotes
    elif category == "payment":
        findings = [f for f in contradictions.detect(answer, quality.exclusion_spans(answer), injected)
                    if f["category"] == "payment"]
        if findings:
            return "contradictory", PAYMENT_SELF, title, detail, quotes
        if not contradictions.payment_statements(answer, injected) and not contradictions._methods(" ".join(quotes)):
            return "partial", NO_PAYMENT, title, detail, quotes

    vague = quality.vague_reason(category, title, quotes)
    if vague:
        return "partial", vague, title, detail, quotes
    if not quality.supports(title, quotes, detail, category):
        return "partial", UNSUPPORTED, title, detail, quotes

    # Nothing may contradict what is already confirmed, by the request or by an earlier answer.
    clash = _clash_with_confirmed(state, target, category, quotes, answer, injected)
    if clash:
        return "contradictory", clash, title, detail, quotes
    if kind == "item" and quality.excluded_by_request(request, title):
        return "contradictory", EXCLUDED_REASON, title, detail, quotes
    return "resolved", "", title, detail, quotes


def _clash_with_confirmed(state, target, category, quotes, answer, injected):
    others = state.confirmed(category, exclude_id=target["id"])
    if not others:
        return None
    where = lambda r: "an earlier answer" if (r.get("clarification") or {}).get("outcome") == "resolved" else "the request"
    if category == "budget":
        new = _amounts(quotes)
        for r in others:
            old = _amounts(_item_quotes(r))
            if new and old and not any(money.same_amount(a, b) for a in new for b in old):
                return f"The answer gives a different budget from {where(r)} (“{r['title']}”)."
    if category == "timeline":
        new = _deadline_value(" ".join(quotes))
        for r in others:
            old = _deadline_value(" ".join(_item_quotes(r)))
            if new and old and contradictions._same_deadline(new, old) is False:
                return f"The answer gives a different deadline from {where(r)} (“{r['title']}”)."
    if category in ("pages", "payment"):
        sentence = _sentences_with(answer, quotes)
        for r in others:
            text = ". ".join(q.rstrip(". ") for q in _item_quotes(r)) + ". " + sentence
            start = len(text) - len(sentence)
            for f in contradictions.detect(text):
                if f["category"] == category and f["kind"] == "conflict" and \
                        any(text.find(q) >= start for q in f["evidence"]):
                    return f"The answer contradicts {where(r)} (“{r['title']}”)."
    return None


def _same_decision(existing, title, quotes):
    """True if a new decision says the same as an item that an earlier answer already confirmed."""
    old_quotes = _item_quotes(existing)
    if existing["category"] == "budget":
        new, old = _amounts(quotes), _amounts(old_quotes)
        return bool(new and old and any(money.same_amount(a, b) for a in new for b in old))
    if existing["category"] == "timeline":
        new, old = _deadline_value(" ".join(quotes)), _deadline_value(" ".join(old_quotes))
        return bool(new and old and contradictions._same_deadline(new, old))
    return quality.similar(existing["title"], title, 0.6) and not quality.contradicts_specifics(title, old_quotes)


# ---------------------------------------------------------------- applying one answer
def _follow_up_text(proposal, answer, target, request):
    text = _text(proposal.get("followUpQuestion"), LIMITS["question"])
    if text and text.endswith("?") and not quality.INJECTION.search(text) and len(text) >= 12:
        return text
    profile = scope.project_profile(request)
    if target.get("detailKind"):  # the open rules of a confirmed feature
        return "Your answer did not settle this yet. " + scope.detail_question(target, profile, request)["question"]
    template = scope.question_template(target["category"], profile, quality.is_single_page(request))
    if template:
        return "Your answer did not settle this yet. " + template
    return f"Could you clarify: {target['title']}?"


def apply_answer(request, state, entry, depth=0):
    """Apply one applied answer (with its AI judgement) to `state`. Returns its outcome summary."""
    answer = entry["answer"]
    targets_out = []
    follow_targets = []
    proposals = {}
    for t in (entry.get("judgement") or {}).get("targets") or []:
        if isinstance(t, dict) and isinstance(t.get("targetId"), str) and t["targetId"] not in proposals:
            proposals[t["targetId"]] = t
    follow_text = None
    for target_id in entry["relatedIds"]:
        target, kind = state.get(target_id)
        if target is None:
            continue
        proposal = proposals.get(target_id)
        ai_outcome = proposal.get("outcome") if proposal else None
        ai_reason = _text((proposal or {}).get("reason"), LIMITS["reason"])
        if target.get("status") == "confirmed" and kind == "item":
            # Already confirmed (by an earlier answer, or the question was about a confirmed item).
            outcome, reason = "already_resolved", "Already confirmed."
            if ai_outcome == "resolved":
                verdict, why, title, _, quotes = check_resolution(request, state, answer, target, kind, proposal)
                if verdict == "resolved" and not _same_decision(target, title, quotes):
                    source = (target.get("clarification") or {}).get("question")
                    outcome = "contradictory"
                    reason = (f"This answer differs from the confirmed “{target['title']}”"
                              + (f" (from the answer to “{source}”)." if source else "."))
            targets_out.append({"targetId": target_id, "title": target["title"], "outcome": outcome, "reason": reason,
                                "status": "confirmed"})
            if outcome == "contradictory":
                follow_targets.append(target_id)
                follow_text = follow_text or (f"Two answers give different information about “{target['title']}”. "
                                              "Which one is correct?")
            continue
        if ai_outcome not in OUTCOMES:
            verdict, reason, title, detail, quotes = "unrelated", NOT_ASSESSED, "", "", []
        elif ai_outcome == "resolved":
            verdict, reason, title, detail, quotes = check_resolution(request, state, answer, target, kind, proposal)
        else:
            verdict = ai_outcome
            reason = ai_reason or {"partial": "The answer is not specific enough yet.",
                                   "contradictory": "The answer contains contradictory information.",
                                   "unrelated": "The answer does not address this point."}[ai_outcome]
            injected = quality.injection_spans(answer)
            quotes, _ = verify_quotes(answer, proposal.get("evidence") or [])
            quotes = [q for q in quotes if not _overlaps(_spans(answer, [q]), injected)]
            if injected and not quotes:
                reason = INJECTION_REASON if ai_outcome == "unrelated" else reason
            title, detail = target.get("title", ""), target.get("detail", "")
        clar = {"answerId": entry["answerId"], "questionId": entry["questionId"], "question": entry["question"][:300],
                "quotes": quotes, "outcome": "resolved" if verdict == "resolved" else verdict, "reason": reason}
        if verdict == "resolved":
            new_id = _resolve(state, target, kind, title, detail, clar)
            targets_out.append({"targetId": target_id, "title": title, "outcome": "resolved", "reason": "",
                                "itemId": new_id, "status": "confirmed"})
            continue
        # Still open: record the attempt on the item so it can be reviewed, and ask again.
        if kind == "item":
            if verdict == "partial" and target["status"] == "missing" and quotes:
                # Mentioned now, but not specifically enough: from missing to unclear, quoting the answer.
                target["status"] = "unclear"
                target["reason"] = f"The client answered, but not specifically enough: {reason}"
            target["clarification"] = clar
        else:
            target["clarification"] = clar
        targets_out.append({"targetId": target_id, "title": target["title"], "outcome": verdict, "reason": reason,
                            "status": "conflict" if kind == "conflict" else target["status"]})
        follow_targets.append(target_id)
        if follow_text is None and proposal:
            follow_text = _follow_up_text(proposal, answer, target, request)
        elif follow_text is None:
            follow_text = _follow_up_text({}, answer, target, request)

    resolved = [t for t in targets_out if t["outcome"] in ("resolved", "already_resolved")]
    if targets_out and len(resolved) == len(targets_out):
        status = "resolved"
    elif resolved:
        status = "partial"
    else:
        status = "needs_clarification"
    follow_up = None
    if follow_targets and depth < MAX_FOLLOW_UP_DEPTH:
        follow_up = {"id": f"{entry['questionId']}-f"[:40], "question": follow_text, "impact": "",
                     "relatedIds": follow_targets, "followUpOf": entry["questionId"], "answerId": entry["answerId"]}
    return {"status": status, "targets": targets_out, "followUp": follow_up}


def _resolve(state, target, kind, title, detail, clar):
    """Confirm an item or replace a conflict with the decided requirement. Returns the item id."""
    if kind == "item":
        previous = target["status"]
        history = {"status": previous, "title": target["title"], "evidence": list(target.get("evidence") or [])}
        if target.get("reason"):
            history["reason"] = target["reason"]
        target.update({"status": "confirmed", "title": title, "detail": detail, "evidence": [],
                       "originalEvidence": history["evidence"], "history": history,
                       "clarification": {**clar, "resolvedFrom": previous}})
        target.pop("reason", None)
        target.pop("review", None)
        return target["id"]
    state.conflicts.remove(target)
    state.requirements.append({
        "id": target["id"], "status": "confirmed", "category": target["category"], "title": title, "detail": detail,
        "evidence": [], "originalEvidence": list(target["evidence"]),
        "history": {"status": "conflict", "title": target["title"], "evidence": list(target["evidence"]),
                    "explanation": target.get("explanation", "")},
        "clarification": {**clar, "resolvedFrom": "conflict"},
    })
    return target["id"]


# ---------------------------------------------------------------- rebuilding the analysis
def rebuild(request, base, applied):
    """The current analysis: `base` with every applied answer, in order. Returns (analysis, outcomes)."""
    state = State(base)
    outcomes = {}
    follow_ups = []
    answered = set()
    depth = {}
    generated = set()
    for entry in applied:
        if entry["questionId"].endswith("-f") and entry["questionId"] not in generated:
            # An answer to a follow-up question that no longer exists (the answer it followed up was revised
            # or removed): it is withdrawn instead of being applied to a question nobody asked.
            outcomes[entry["answerId"]] = {"status": "withdrawn", "targets": [], "followUp": None}
            continue
        d = depth.get(entry["questionId"], 0)
        result = apply_answer(request, state, entry, d)
        outcomes[entry["answerId"]] = result
        answered.add(entry["questionId"])
        if result["followUp"]:
            depth[result["followUp"]["id"]] = d + 1
            generated.add(result["followUp"]["id"])
            follow_ups.append(result["followUp"])

    order = {s: i for i, s in enumerate(REQUIREMENT_STATUSES)}
    requirements = sorted(state.requirements, key=lambda r: order.get(r["status"], 9))  # stable within a status
    conflicts = state.conflicts

    relevant = {c["id"] for c in base["completeness"] if c.get("status") != "not_applicable"}
    relevant |= {r["category"] for r in requirements if r["status"] != "missing" and not is_excluded_item(r)}
    relevant |= {c["category"] for c in conflicts}
    present = {r["category"] for r in requirements if not is_excluded_item(r)} | {c["category"] for c in conflicts}
    covered_by = {}
    for cid, _ in COMPLETENESS_CATEGORIES:
        if cid in present or cid not in relevant:
            continue
        pattern = COVERED_BY.get(cid)
        answering = [r for r in requirements if r["status"] == "confirmed" and not is_excluded_item(r) and pattern
                     and any(pattern.search(q) for q in _item_quotes(r))]
        if answering:
            covered_by[cid] = answering

    # Questions: answered ones are replaced by their follow-ups (when something is still open).
    raw_questions = [q for q in base["questions"] if q["id"] not in answered]
    raw_questions += [f for f in follow_ups if f["id"] not in answered]
    base_scope = {r["id"] for r in base["requirements"] if r["status"] == "confirmed" and not is_excluded_item(r)}
    stats = {"itemsDropped": 0, "questionsMerged": 0, "questionsAdded": 0, "tasksAdded": 0}
    sections = build_sections(request, requirements, conflicts, relevant=relevant, covered_by=covered_by,
                              raw_questions=raw_questions, raw_checklist=base["checklist"], id_map={}, stats=stats,
                              keep_ids=True, max_checklist=24)
    # Tasks are added only for requirements that clarification confirmed, never for unrelated ones.
    sections["checklist"] = [t for t in sections["checklist"]
                             if not t["id"].startswith("d-") or t["requirementIds"][0] not in base_scope]
    answers = {e["answerId"]: e["answer"] for e in applied if outcomes[e["answerId"]]["status"] != "withdrawn"}
    validation = dict(base.get("validation") or {})
    summary = {
        "applied": len(answers),
        "resolved": sum(1 for out in outcomes.values() for t in out["targets"] if t["outcome"] == "resolved"),
        "open": sum(1 for out in outcomes.values() for t in out["targets"]
                    if t["outcome"] not in ("resolved", "already_resolved")),
    }
    analysis = {
        "projectTitle": base.get("projectTitle") or "Client project",
        "requirements": requirements,
        "conflicts": conflicts,
        **sections,
        "validation": validation,
        "clarification": summary,
    }
    validation["consistencyIssues"] = consistency_issues(analysis, request, answers)
    return analysis, outcomes


# ---------------------------------------------------------------- input checks for the base analysis
def check_base(request, base):
    """Raise ValueError when the analysis sent back by the browser is not a valid BriefReady analysis
    of this request (unknown shape, unknown ids, or quotes that are not in the request)."""
    if not isinstance(base, dict):
        raise ValueError("analysis must be an object")
    for key in ("requirements", "conflicts", "completeness", "questions", "checklist"):
        if not isinstance(base.get(key), list):
            raise ValueError(f"analysis.{key} must be a list")
    if len(base["requirements"]) > 40 or len(base["conflicts"]) > 10 or len(base["questions"]) > 20 \
            or len(base["checklist"]) > 30:
        raise ValueError("analysis is too large")
    ids = set()
    for r in base["requirements"]:
        if not isinstance(r, dict) or not valid_id(r.get("id")) or r.get("status") not in REQUIREMENT_STATUSES \
                or r.get("category") not in REQUIREMENT_CATEGORIES or not isinstance(r.get("title"), str) \
                or not isinstance(r.get("evidence"), list):
            raise ValueError("invalid requirement")
        if r.get("clarification") or r.get("history"):
            raise ValueError("send the analysis from /api/analyze, not an updated one")
        for q in r["evidence"]:
            if not isinstance(q, str) or q not in request:
                raise ValueError("a requirement quote is not in the request")
        if r["status"] == "confirmed" and not r["evidence"]:
            raise ValueError("a confirmed requirement has no quote")
        r.setdefault("detail", r["title"])
        ids.add(r["id"])
    for c in base["conflicts"]:
        if not isinstance(c, dict) or not valid_id(c.get("id")) or c.get("category") not in REQUIREMENT_CATEGORIES \
                or not isinstance(c.get("evidence"), list) or len(c["evidence"]) < 2:
            raise ValueError("invalid conflict")
        for q in c["evidence"]:
            if not isinstance(q, str) or q not in request:
                raise ValueError("a conflict quote is not in the request")
        c.setdefault("title", "Conflict")
        c.setdefault("question", "Which of these statements is correct?")
        c.setdefault("explanation", "")
        ids.add(c["id"])
    if len(ids) != len(base["requirements"]) + len(base["conflicts"]):
        raise ValueError("duplicate ids")
    for q in base["questions"]:
        if not isinstance(q, dict) or not valid_id(q.get("id")) or not isinstance(q.get("question"), str) \
                or not isinstance(q.get("relatedIds"), list):
            raise ValueError("invalid question")
    for t in base["checklist"]:
        if not isinstance(t, dict) or not valid_id(t.get("id")) or not isinstance(t.get("text"), str) \
                or not isinstance(t.get("requirementIds"), list):
            raise ValueError("invalid checklist task")
    for c in base["completeness"]:
        if not isinstance(c, dict) or not isinstance(c.get("id"), str):
            raise ValueError("invalid completeness")
    return ids
