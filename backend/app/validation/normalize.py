"""Turn the AI's JSON (from Gemini or Groq) into the analysis object the frontend expects.

The model's output is treated as untrusted, whichever provider produced it. In order:

1. Conflicts: kept only with two different verified quotes.
2. Requirements:
   - every evidence quote must be found word for word in the request;
   - "confirmed" needs a verified quote that actually supports the item
     (shared wording or a related concept), and must be specific enough to build,
     price or schedule: vague preferences ("attractive", "affordable", "ASAP") become "unclear";
   - confirmed items whose quote is part of a conflict leave the confirmed scope;
   - duplicates are removed; "missing" items that assume functionality the client
     never mentioned (payments, e-commerce, accounts, booking), that the client
     explicitly excluded, or that belong to a category irrelevant to this request are removed;
   - uncertain interpretations get a "review" note for the human.
3. ids are reassigned (c1.., u1.., m1.., x1.., q1.., d1..) and references fixed.
4. Completeness, brief, questions and checklist are built or checked against the
   validated items only, so every section agrees with the evidence.

The output shape matches frontend/src/data/mockAnalysis.js.
"""

import re

from . import coverage, quality
from .categories import (
    BRIEF_FIELDS,
    COMPLETENESS_CATEGORIES,
    PRIORITIES,
    REQUIREMENT_CATEGORIES,
    REQUIREMENT_STATUSES,
    STILL_TO_CONFIRM,
    TO_BE_CONFIRMED,
    TO_BE_CONFIRMED_CONFLICT,
)
from .consistency import consistency_issues
from .evidence import verify_quotes

LIMITS = {"title": 120, "detail": 600, "reason": 400, "note": 240, "question": 300, "impact": 300, "brief": 1500, "task": 200}
MAX_REQUIREMENTS, MAX_CONFLICTS, MAX_QUESTIONS, MAX_CHECKLIST = 24, 6, 12, 16
UNVERIFIED_REASON = "Marked as confirmed by the AI, but its supporting quote could not be found in the request. Check with the client."
UNSUPPORTED_REASON = "Marked as confirmed by the AI, but the quoted text does not clearly say this. Check with the client."
MIXED_REASON = "“{term}” is a subjective preference; the concrete parts of this statement are confirmed, but this word needs examples before it can be built."
CONFLICT_REASON = "Contradicted by another statement in the request (see Conflicts), so it is not part of the confirmed scope."
EXCLUDED_PREFIX = re.compile(r"^\s*(not required|not needed|out of scope|excluded|no)\b\s*[:\-–]?\s*", re.I)

GAP_REASON = "Not mentioned in the request; needed to plan and price the work."
GAP_DETAIL = {
    "goal": "What the project is for and who it serves.",
    "features": "Which features the project must include.",
    "pages": "Which pages or sections are needed.",
    "design": "Brand colours, logo or examples of the preferred style.",
    "content": "Who provides the text, photos and other content.",
    "timeline": "The target date or deadline.",
    "budget": "The budget or price range.",
    "payment": "How customers will pay.",
    "technical": "Whether a domain name and hosting exist or must be arranged.",
    "acceptance": "How the work will be judged complete and approved.",
}
# Concrete evidence that answers a category even when the statement was filed under another category.
COVERED_BY = {
    "goal": re.compile(r"\b(website|web ?site|web ?page|app|application|logo|brand|branding|system|platform|portal|"
                       r"store|shop|software|tool|video|campaign)\b", re.I),
    "budget": coverage.AMOUNT,
    "timeline": coverage.DATE,
    "technical": re.compile(r"\b(domain|hosting|hosted|server)\b", re.I),
    "content": coverage.RESPONSIBILITY,
    "acceptance": coverage.ACCEPTANCE,
    "design": re.compile(r"\b(colou?rs?|palette|fonts?|typeface|typography|logo|brand guidelines?|" +
                         "|".join(sorted(quality.COLOUR_NAMES)) + r")\b", re.I),
    "pages": re.compile(r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten)[- ]pages?\b|\bsingle[- ]page\b", re.I),
    "payment": re.compile(r"\b(cash|card|upi|online payment|pay online|payment gateway|bank transfer)\b", re.I),
}
# Title words that only name the category: a missing "Budget" is answered by any confirmed budget item.
_CATEGORY_NAMES = {
    "budget": {"budget", "cost", "price", "pricing", "amount", "range", "total", "project"},
    "timeline": {"timeline", "deadline", "date", "launch", "schedule", "delivery", "time", "target", "project", "go", "live"},
}


def _restates_category(title, category):
    names = _CATEGORY_NAMES.get(category)
    tokens = [w for w in quality.words(title) if w not in quality.STOPWORDS]
    return bool(names and tokens and all(w in names for w in tokens))


# Category order used to sort questions within a priority: scope, cost and time first.
QUESTION_CATEGORY_ORDER = ["goal", "features", "pages", "budget", "timeline", "payment", "content", "design",
                           "technical", "acceptance", "maintenance", "other"]
# Deterministic question priority from what the answer affects.
HIGH_IMPACT = {"goal", "features", "pages", "budget", "timeline", "payment"}  # scope, cost, schedule
MEDIUM_IMPACT = {"content", "design", "technical", "acceptance"}  # implementation
IMPACT_TEXT = {
    "goal": "Defines what is being built and for whom, which sets the whole scope.",
    "features": "Decides what must be built, which drives scope, cost and time.",
    "pages": "Sets the number of pages, which changes effort and cost.",
    "budget": "Without a budget range the scope cannot be sized or priced.",
    "timeline": "Without a date the work cannot be planned or staffed.",
    "payment": "Decides whether payment integration is needed, which changes cost and setup.",
    "content": "Missing content is a common cause of delay; ownership must be agreed.",
    "design": "Subjective style wishes need examples before design work can start.",
    "technical": "Domain and hosting need to be arranged before launch.",
    "acceptance": "Agreed completion criteria avoid disputes at hand-over.",
    "maintenance": "Affects the support agreement after launch.",
    "other": "Clarifies a remaining detail.",
}
QUESTION_TEMPLATES = {
    "goal": "Who is the {thing} for, and what should it achieve for your business?",
    "features": "Which features must be included at launch?",
    "pages": "Which pages or sections do you need?",
    "budget": "What budget range do you have in mind for this project?",
    "timeline": "What is your target launch date, and is it a fixed deadline?",
    "payment": "How should customers pay?",
    "content": "Who will provide the text, photos and other content?",
    "design": "Can you share examples of designs you like, or your brand colours and logo?",
    "technical": "Do you already have a domain name and hosting, or should we arrange them?",
    "acceptance": "How will you decide that the work is complete and approved?",
    "maintenance": "Will you need updates or support after launch?",
}


def _text(value, limit, default=""):
    if not isinstance(value, str):
        return default
    value = " ".join(value.split())
    return value[:limit].strip() or default


def _list(value):
    return value if isinstance(value, list) else []


_LAYOUT_WORDS = re.compile(r"\b(mobile|responsive|phones?|tablets?|screens?|devices?)\b", re.I)
_HOSTING_WORDS = re.compile(r"\b(domain|hosting|host|server|e-?mail|ssl|dns|cloud)\b", re.I)


def _category(item):
    """The item's category, with mobile/responsive layout kept out of "Domain and hosting"."""
    category = item.get("category") if item.get("category") in REQUIREMENT_CATEGORIES else "other"
    if category == "technical":
        text = " ".join(str(item.get(k, "")) for k in ("title", "detail"))
        if _LAYOUT_WORDS.search(text) and not _HOSTING_WORDS.search(text):
            category = "design"
    return category


def _join_titles(items, limit=3):
    titles = [i["title"] for i in items[:limit]]
    more = len(items) - limit
    return ", ".join(titles) + (f" and {more} more" if more > 0 else "")


def is_excluded_item(item):
    """A confirmed item that records something the client said is NOT needed."""
    return item.get("status") == "confirmed" and bool(EXCLUDED_PREFIX.match(item.get("title", "")))


def _quote_text(quote, title, preference_quotes):
    """The quote without clauses that are listed separately as optional preferences."""
    if not preference_quotes:
        return quote
    keep = [quote[a:b].strip() for a, b in quality.clauses(quote)
            if not any(quote[a:b].strip(" .") in p or p in quote[a:b] for p in preference_quotes)]
    if not keep or len(keep) == len(quality.clauses(quote)):
        return quote
    return " … ".join(keep)


def _brief_line(r, preference_quotes=(), title=None):
    """'• Title: description (“quote”; “quote”)' from the validated item and all of its evidence.

    The description is used only when it adds wording that is backed by the quotes and contradicts
    none of their numbers, colours or materials; otherwise only the quotes are shown.
    """
    title = title or r["title"]
    quotes = [_quote_text(q, r["title"], [p for p in preference_quotes if p not in r["evidence"]]) for q in r["evidence"]]
    quoted = "; ".join(f"“{q}”" for q in quotes)
    detail = (r.get("detail") or "").strip()
    joined = " ".join(r["evidence"])
    useful = (detail and detail.rstrip(".").lower() != r["title"].lower()
              and not quality.similar(detail, r["title"], 0.9)
              and not quality.contradicts_specifics(detail, r["evidence"])
              and len(quality.content_stems(detail) & quality.content_stems(joined)) >= 1
              and not quality.similar(detail, joined, 0.7) and detail.strip(" .") not in joined)
    return f"• {title}: {detail.rstrip('.')}. ({quoted})" if useful else f"• {title}: {quoted}"


def _spans(request, quotes):
    spans = []
    for q in quotes:
        start = request.find(q)
        while start != -1:
            spans.append((start, start + len(q)))
            start = request.find(q, start + 1)
    return spans


def _overlaps(a, b):
    return any(s1 < e2 and s2 < e1 for s1, e1 in a for s2, e2 in b)


def _mostly_inside(a, b, share=0.5):
    """True if at least `share` of the characters of some span in `a` lie inside spans of `b`.

    Used for conflicts: a confirmed item that only touches the edge of a contradictory statement
    ("custom cake orders" next to "around 3 pages") keeps its confirmed status.
    """
    for s1, e1 in a:
        covered = sum(max(0, min(e1, e2) - max(s1, s2)) for s2, e2 in b)
        if e1 > s1 and covered / (e1 - s1) >= share:
            return True
    return False


def _priority_for(items):
    if any("question" in i for i in items):  # a conflict
        return "high"
    cats = {i["category"] for i in items}
    if cats & HIGH_IMPACT:
        return "high"
    if cats & MEDIUM_IMPACT:
        return "medium"
    return "low"


def _project_word(request):
    low = request.lower()
    for word in ("website", "app", "logo", "store", "shop", "system", "platform"):
        if word in low:
            return word
    return "project"


def _question_for_group(category, items, request):
    """One specific question for the open items of one category that have no question yet."""
    if all("question" in i for i in items):  # conflicts carry their own resolving question
        conflict = items[0]
        return {"question": conflict["question"], "impact": "Resolves contradictory statements in the request.",
                "relatedIds": [i["id"] for i in items]}
    quote = next((q for i in items if i.get("status") == "unclear" for q in i.get("evidence", [])), None)
    template = QUESTION_TEMPLATES.get(category)
    if category == "pages" and quality.is_single_page(request):
        template = "Which sections should the page include, and in what order?"
    if template:
        question = template.format(thing=_project_word(request))
    else:
        question = f"Can you tell us more about: {_join_titles(items).rstrip('.')}?"
    if quote:
        question = f"You said “{quote}”. {question}"
    return {"question": question, "impact": IMPACT_TEXT.get(category, IMPACT_TEXT["other"]),
            "relatedIds": [i["id"] for i in items]}


def normalise_analysis(raw, request):
    if not isinstance(raw, dict):
        raise ValueError("Analysis must be a JSON object")
    stats = {"quotesChecked": 0, "quotesRejected": 0, "downgradedToUnclear": 0, "conflictsDropped": 0, "itemsDropped": 0,
             "questionsAdded": 0, "tasksAdded": 0, "vagueDowngraded": 0, "unsupportedDowngraded": 0,
             "conflictDowngraded": 0, "duplicatesRemoved": 0, "assumptionsRemoved": 0, "excludedRemoved": 0,
             "questionsMerged": 0, "flaggedForReview": 0, "answeredRemoved": 0, "mixedSplit": 0}
    id_map = {}  # model id -> our id

    injected_spans = quality.injection_spans(request)

    # ---- Conflicts (first, so confirmed items can be checked against them) ----
    conflicts = []
    for item in _list(raw.get("conflicts"))[:MAX_CONFLICTS]:
        if not isinstance(item, dict):
            continue
        quotes = _list(item.get("evidence"))
        stats["quotesChecked"] += len(quotes)
        evidence, rejected = verify_quotes(request, quotes)
        stats["quotesRejected"] += rejected
        title = _text(item.get("title"), LIMITS["title"])
        if injected_spans and any(_overlaps(_spans(request, [q]), injected_spans) for q in evidence):
            evidence = []  # a "conflict" with injected instructions is not a client requirement
        if len(evidence) < 2 or not title:
            stats["conflictsDropped"] += 1
            continue
        new_id = f"x{len(conflicts) + 1}"
        if item.get("id"):
            id_map.setdefault(str(item["id"]), new_id)
        conflicts.append(
            {
                "id": new_id,
                "category": _category(item),
                "title": title,
                "explanation": _text(item.get("explanation"), LIMITS["detail"], "These statements contradict each other."),
                "evidence": evidence,
                "question": _text(item.get("question"), LIMITS["question"], "Which of these statements is correct?"),
            }
        )
    conflict_spans = [_spans(request, c["evidence"]) for c in conflicts]
    injected = injected_spans
    stats["injectionDetected"] = bool(injected)
    stats["injectionIgnored"] = 0

    # ---- Requirements ----
    candidates = []

    def consider(item):
        if not isinstance(item, dict):
            stats["itemsDropped"] += 1
            return
        status = item.get("status")
        title = _text(item.get("title"), LIMITS["title"])
        if status not in REQUIREMENT_STATUSES or not title:
            stats["itemsDropped"] += 1
            return
        category = _category(item)
        quotes = _list(item.get("evidence"))
        reason = _text(item.get("reason"), LIMITS["reason"])
        review = None
        evidence = []
        if status != "missing":
            stats["quotesChecked"] += len(quotes)
            evidence, rejected = verify_quotes(request, quotes)
            stats["quotesRejected"] += rejected
        if injected and evidence and all(_overlaps(_spans(request, [q]), injected) for q in evidence):
            # The item is built only on text that tries to instruct the AI: ignore it.
            stats["injectionIgnored"] += 1
            return
        detail = _text(item.get("detail"), LIMITS["detail"], title)
        excluded = status == "confirmed" and EXCLUDED_PREFIX.match(title) and evidence
        if not excluded and quality.assumed_functionality(request, title + " " + _text(item.get("detail"), 200)):
            # e.g. "Online store with payments" when the client never mentioned selling or paying.
            stats["assumptionsRemoved"] += 1
            return
        if status == "confirmed" and not evidence:
            status, reason = "unclear", UNVERIFIED_REASON
            stats["downgradedToUnclear"] += 1
        elif status == "confirmed" and not excluded:
            vague = quality.vague_reason(category, title, evidence)
            if vague:
                status, reason = "unclear", vague
                stats["vagueDowngraded"] += 1
            elif not quality.supports(title, evidence, detail, category):
                status, reason = "unclear", UNSUPPORTED_REASON
                review = "The AI's interpretation is not clearly backed by the quote."
                stats["unsupportedDowngraded"] += 1
            elif any(_mostly_inside(_spans(request, evidence), spans) for spans in conflict_spans):
                status, reason = "unclear", CONFLICT_REASON
                stats["conflictDowngraded"] += 1
        elif status == "unclear" and evidence and not quality.supports(title, evidence, detail, category):
            review = "The quote may not refer to this point. Check the interpretation."
        elif status == "missing":
            if quality.excluded_by_request(request, title):
                stats["excludedRemoved"] += 1
                return
            if quality.mentioned_in_request(request, title):
                review = "The request may already mention this. Check before asking the client."
        if status in ("unclear",) and quality.excluded_by_request(request, title) and not evidence:
            stats["excludedRemoved"] += 1
            return
        candidates.append(
            {
                "model_id": str(item.get("id", "")),
                "status": status,
                "category": category,
                "title": title,
                "detail": detail,
                "reason": reason,
                "evidence": evidence,
                "review": review,
                "preference": status == "confirmed" and not excluded and quality.is_preference(evidence, title),
                "excluded": bool(excluded),
                "coverage": item.get("coverage"),
            }
        )
        # Mixed statement ("a modern design with blue and white colours"): keep the concrete part
        # confirmed and record only the subjective word as unclear.
        term = quality.mixed_vague_term(category, evidence) if status == "confirmed" and not excluded else None
        if term:
            candidates.append({"model_id": "", "status": "unclear", "category": category,
                               "title": f"“{term[0].upper() + term[1:]}” style", "detail": f"What “{term}” should look like.",
                               "reason": MIXED_REASON.format(term=term), "evidence": evidence, "review": None,
                               "preference": False, "derived_term": term})

    for item in _list(raw.get("requirements"))[:MAX_REQUIREMENTS]:
        consider(item)

    # Coverage check: statements in the request that no item quotes (budget, deadline, exclusion...).
    stats["coverageAdded"] = 0
    before = len(candidates)
    # Only on top of a real AI answer: an empty answer stays an error and is never filled in here.
    real_answer = bool(candidates or conflicts)
    for item in (coverage.find_uncovered(request, candidates, conflicts, injected) if real_answer else []):
        consider(item)
    for r in candidates[before:]:
        if r.get("coverage"):
            r["review"] = r["review"] or coverage.ADDED_REVIEW
            stats["coverageAdded"] += 1

    # Statements of preference inside a mandatory item's quote ("..., ideally on recycled paper")
    # become their own optional items, so the brief keeps musts and preferences apart.
    for r in list(candidates):
        if r["status"] != "confirmed" or r.get("excluded") or r.get("preference"):
            continue
        for q in r["evidence"]:
            for clause in quality.preference_clauses(q, r["title"]):
                if any(c is not r and any(clause in e or e in clause for e in c["evidence"]) for c in candidates):
                    continue
                candidates.append({"model_id": "", "status": "confirmed", "category": r["category"],
                                   "title": (clause[:1].upper() + clause[1:])[: LIMITS["title"]],
                                   "detail": clause, "reason": "",
                                   "evidence": [clause], "review": None, "preference": True, "excluded": False,
                                   "derived_pref": True})

    # Irrelevant categories: a "missing" item there is an assumption (e.g. payment for a brochure site).
    relevant = quality.relevant_categories(request, candidates + [{**c, "status": "conflict"} for c in conflicts])
    kept = []
    for r in candidates:
        if r["status"] == "missing" and r["category"] in quality.NOT_RELEVANT_NOTES and r["category"] not in relevant:
            stats["assumptionsRemoved"] += 1
            continue
        if r["status"] == "missing":
            # Already answered: a confirmed quote in the same category gives what this "missing" item asks for
            # (e.g. "Completion criteria" when measurable criteria are stated, "Brand colours" when colours are given).
            quotes = [q for c in candidates if c["status"] == "confirmed" and c["category"] == r["category"]
                      and not EXCLUDED_PREFIX.match(c["title"]) for q in c["evidence"]]
            if quality.already_answered(r["title"], quotes) or (quotes and _restates_category(r["title"], r["category"])):
                stats["answeredRemoved"] += 1
                continue
            # Answered by a confirmed statement filed under another category ("I already own the domain" under
            # Other answers a missing "Domain name"): needs both the category's concrete evidence and shared wording.
            pattern = COVERED_BY.get(r["category"])
            others = [q for c in candidates if c["status"] == "confirmed" and c["category"] != r["category"]
                      and not c.get("excluded") for q in c["evidence"] if pattern and pattern.search(q)]
            if others and quality.already_answered(r["title"], others):
                stats["answeredRemoved"] += 1
                continue
        if r.get("derived_term"):
            # Skip if the AI already listed this subjective word as unclear.
            term = r["derived_term"].lower()
            if any(c["status"] == "unclear" and not c.get("derived_term") and c["category"] in ("design", "other")
                   and (term in c["title"].lower() or any(term in q.lower() for q in c["evidence"])) for c in candidates):
                continue
            stats["mixedSplit"] += 1
        kept.append(r)

    # Duplicates: same idea twice (similar titles, or same quotes in the same category). Keep the first,
    # checking confirmed before unclear before missing.
    buckets = {s: [] for s in REQUIREMENT_STATUSES}
    seen = []
    for status in REQUIREMENT_STATUSES:
        for r in (k for k in kept if k["status"] == status):
            same_quotes = lambda s: (r["evidence"] and s["category"] == r["category"] and set(r["evidence"]) == set(s["evidence"])
                                     and not r.get("derived_term") and not s.get("derived_term"))
            duplicate_of = next((s for s in seen if quality.similar(s["title"], r["title"], 0.75) or same_quotes(s)), None)
            if duplicate_of is not None:
                stats["duplicatesRemoved"] += 1
                if r["model_id"]:
                    id_map.setdefault(r["model_id"], duplicate_of)  # resolved below to the kept item's new id
                continue
            seen.append(r)
            buckets[status].append(r)

    # Completeness gaps: a relevant category that nothing was said about is either answered by a confirmed
    # statement filed elsewhere ("Covered by"), excluded by the client, or listed as a missing item, so the
    # score, the Missing list and the questions always agree.
    covered_by = {}
    present = {r["category"] for r in seen} | {c["category"] for c in conflicts}
    for cid, label in COMPLETENESS_CATEGORIES:
        if cid in present or cid not in relevant or not real_answer:
            continue
        pattern = COVERED_BY.get(cid)
        answering = [r for r in buckets["confirmed"] if not r.get("excluded") and pattern
                     and any(pattern.search(q) for q in r["evidence"])]
        if answering:
            covered_by[cid] = answering
            continue
        if quality.excluded_by_request(request, label):
            continue
        gap = {"model_id": "", "status": "missing", "category": cid, "title": label, "detail": GAP_DETAIL[cid],
               "reason": GAP_REASON, "evidence": [], "review": None, "preference": False}
        buckets["missing"].append(gap)
        seen.append(gap)
        stats["gapsAdded"] = stats.get("gapsAdded", 0) + 1

    requirements = []
    prefix = {"confirmed": "c", "unclear": "u", "missing": "m"}
    for status in REQUIREMENT_STATUSES:
        for n, r in enumerate(buckets[status], start=1):
            r["id"] = f"{prefix[status]}{n}"
            entry = {"id": r["id"], **{k: r[k] for k in ("status", "category", "title", "detail", "evidence")}}
            if r["reason"] and status != "confirmed":
                entry["reason"] = r["reason"]
            if r["review"]:
                entry["review"] = r["review"]
                stats["flaggedForReview"] += 1
            if r.get("preference"):
                entry["preference"] = True  # stated as a preference ("ideally", "if possible"), not a must
            requirements.append(entry)
    for r in seen:
        if r["model_id"]:
            id_map[r["model_id"]] = r["id"]
    for model_id, target in list(id_map.items()):
        if isinstance(target, dict):  # duplicate -> kept item
            id_map[model_id] = target["id"]

    by_status = {s: [r for r in requirements if r["status"] == s] for s in REQUIREMENT_STATUSES}
    confirmed_ids = {r["id"] for r in by_status["confirmed"]}
    excluded_ids = {r["id"] for r in by_status["confirmed"] if is_excluded_item(r)}
    # Topics the client ruled out: only excluded items there, or (for payment) mentioned only inside an exclusion.
    excluded_categories = {cid for cid in REQUIREMENT_CATEGORIES
                           if cid not in relevant
                           and any(r["id"] in excluded_ids and r["category"] == cid for r in requirements)
                           and not any(r["id"] not in excluded_ids and r["category"] == cid for r in requirements)
                           and not any(c["category"] == cid for c in conflicts)}
    open_items = {r["id"]: r for r in by_status["unclear"] + by_status["missing"]}
    open_items.update({c["id"]: c for c in conflicts})

    def in_category(items, categories):
        return [i for i in items if i["category"] in categories]

    # ---- Completeness: deterministic, from the validated items; irrelevant categories are not scored ----
    completeness = []
    for cid, label in COMPLETENESS_CATEGORIES:
        confirmed = in_category(by_status["confirmed"], (cid,))
        unclear = in_category(by_status["unclear"], (cid,))
        missing = in_category(by_status["missing"], (cid,))
        conflicting = in_category(conflicts, (cid,))
        parts = []
        if cid in excluded_categories:
            completeness.append({"id": cid, "label": label, "status": "not_applicable",
                                 "note": ("Excluded by the client: " + ", ".join(EXCLUDED_PREFIX.sub("", r["title"]) or r["title"]
                                                                   for r in confirmed[:3]) + ".")[: LIMITS["note"]]})
            continue
        confirmed = [r for r in confirmed if r["id"] not in excluded_ids] or confirmed
        if cid in covered_by and not (confirmed or unclear or missing or conflicting):
            completeness.append({"id": cid, "label": label, "status": "covered",
                                 "note": f"Covered by: {_join_titles(covered_by[cid])}."[: LIMITS["note"]]})
            continue
        if cid not in relevant and not (confirmed or unclear or missing or conflicting):
            completeness.append({"id": cid, "label": label, "status": "not_applicable",
                                 "note": quality.NOT_RELEVANT_NOTES.get(cid, "Not relevant to this request.")})
            continue
        if conflicting:
            status = "conflict"
            parts.append(f"Conflicting: {_join_titles(conflicting)}")
        elif confirmed and not (unclear or missing):
            status = "covered"
        elif confirmed or unclear:
            status = "partial"
        else:
            status = "missing"
        if confirmed:
            parts.append(f"Confirmed: {_join_titles(confirmed)}")
        if unclear:
            parts.append(f"Unclear: {_join_titles(unclear)}")
        if missing:
            parts.append(f"Missing: {_join_titles(missing)}")
        note = ". ".join(p.rstrip(".") for p in parts) + "." if parts else "Not mentioned."
        completeness.append({"id": cid, "label": label, "status": status, "note": note[: LIMITS["note"]]})

    # ---- Questions: tied to open items, deduplicated, prioritised by impact ----
    questions = []
    for item in _list(raw.get("questions")):
        if not isinstance(item, dict):
            continue
        text = _text(item.get("question"), LIMITS["question"])
        if not text:
            continue
        related = []
        for rid in _list(item.get("relatedIds")):
            mapped = id_map.get(str(rid), str(rid))
            if mapped in open_items and mapped not in related:
                related.append(mapped)
        if not related:  # not tied to any open item (or only to confirmed/dropped ones)
            stats["itemsDropped"] += 1
            continue
        same = next((q for q in questions if quality.similar(q["question"], text) or set(q["relatedIds"]) == set(related)), None)
        if same is not None:
            same["relatedIds"] += [r for r in related if r not in same["relatedIds"]]
            stats["questionsMerged"] += 1
            continue
        questions.append({"question": text, "impact": _text(item.get("impact"), LIMITS["impact"]), "relatedIds": related})
    covered = {rid for q in questions for rid in q["relatedIds"]}
    uncovered = [i for iid, i in open_items.items() if iid not in covered]
    for conflict in [i for i in uncovered if "question" in i]:
        questions.append(_question_for_group(conflict["category"], [conflict], request))
        stats["questionsAdded"] += 1
    for category in QUESTION_CATEGORY_ORDER:
        group = [i for i in uncovered if "question" not in i and i["category"] == category]
        if group:
            questions.append(_question_for_group(category, group, request))
            stats["questionsAdded"] += 1
    for q in questions:
        items = [open_items[r] for r in q["relatedIds"]]
        q["priority"] = _priority_for(items)
        if not q["impact"]:
            q["impact"] = IMPACT_TEXT.get(items[0]["category"], IMPACT_TEXT["other"])
        q["_rank"] = min(QUESTION_CATEGORY_ORDER.index(i["category"]) if i["category"] in QUESTION_CATEGORY_ORDER else 99
                         for i in items)
    questions.sort(key=lambda q: (PRIORITIES.index(q["priority"]), q["_rank"]))
    questions = [
        {"id": f"q{n}", "priority": q["priority"], "question": q["question"], "impact": q["impact"], "relatedIds": q["relatedIds"]}
        for n, q in enumerate(questions[:MAX_QUESTIONS], start=1)
    ]

    # ---- Brief: every confirmed requirement, with its verified quote, and nothing else ----
    # Sections follow the project type: a branding job gets no Pages or hosting section, and a
    # single-page site lists sections, not pages. A section is left out only when its topic is not
    # relevant AND nothing (confirmed, unclear, missing or conflicting) belongs to it, so a confirmed
    # requirement is never dropped.
    brief = []
    kind = quality.project_kind(quality.without_exclusions(request))
    labels = {"features": "Confirmed features" if kind != "other" else "Confirmed deliverables"}
    if quality.is_single_page(request):
        labels["pages"] = "Page sections (single-page website)"
    in_scope = [r for r in by_status["confirmed"] if r["id"] not in excluded_ids]
    preferences = [r for r in in_scope if r.get("preference")]
    mandatory = [r for r in in_scope if not r.get("preference")]
    preference_quotes = [q for r in preferences for q in r["evidence"]]
    for fid, label, categories in BRIEF_FIELDS:
        if fid == "excluded":
            lines = [_brief_line(r, title=EXCLUDED_PREFIX.sub("", r["title"]) or r["title"])
                     for r in by_status["confirmed"] if r["id"] in excluded_ids]
            brief.append({"id": fid, "label": label, "value": "\n".join(lines) or "Nothing excluded by the client."})
            continue
        if fid == "preferences":
            if preferences:
                brief.append({"id": fid, "label": label,
                              "value": "\n".join(_brief_line(r) for r in preferences)[: LIMITS["brief"]]})
            continue
        lines = [_brief_line(r, preference_quotes) for r in in_category(mandatory, categories)]
        if not lines and fid in COVERED_BY:
            # Nothing filed here, but a confirmed item elsewhere states it ("Use pastel green and cream colours"
            # inside a deliverables item): point to it instead of showing only "To be confirmed".
            pattern = COVERED_BY[fid]
            lines = [f"• From “{r['title']}”: “{q}”" for r in mandatory if r["category"] not in categories
                     for q in r["evidence"] if pattern.search(q)][:3]
        open_here = in_category(by_status["unclear"] + by_status["missing"], categories)
        conflicting_here = in_category(conflicts, categories)
        prefs_here = in_category(preferences, categories)
        if not lines and not open_here and not conflicting_here and (prefs_here or not (set(categories) & relevant)):
            continue  # not relevant (or only optional wishes, listed under Preferences) and nothing else was said
        if not lines and not open_here and not conflicting_here and set(categories) <= excluded_categories:
            continue  # the client excluded this topic: it is listed under Out of scope, not "To be confirmed"
        if conflicting_here:
            lines.append(TO_BE_CONFIRMED_CONFLICT)
        elif lines and open_here:
            lines.append(STILL_TO_CONFIRM)
        brief.append({"id": fid, "label": labels.get(fid, label), "value": "\n".join(lines)[: LIMITS["brief"]] or TO_BE_CONFIRMED})

    # ---- Checklist: tasks backed by confirmed, in-scope requirements only ----
    checklist = []
    in_scope_ids = confirmed_ids - excluded_ids
    for item in _list(raw.get("checklist")):
        if not isinstance(item, dict):
            continue
        text = _text(item.get("text"), LIMITS["task"])
        ids = []
        for rid in _list(item.get("requirementIds")):
            mapped = id_map.get(str(rid), str(rid))
            if mapped in in_scope_ids and mapped not in ids:
                ids.append(mapped)
        if not text or not ids:
            stats["itemsDropped"] += 1
            continue
        checklist.append({"text": text, "requirementIds": ids})
    tasked = {rid for task in checklist for rid in task["requirementIds"]}
    for r in in_scope:
        if r["id"] not in tasked:
            checklist.append({"text": f"Deliver: {r['title']}", "requirementIds": [r["id"]]})
            stats["tasksAdded"] += 1
    checklist = [{"id": f"d{n}", **task} for n, task in enumerate(checklist[:MAX_CHECKLIST], start=1)]

    project_title = _text(raw.get("projectTitle"), LIMITS["title"], "Client project")
    if quality.title_from_injection(request, project_title, injected):
        project_title = "Client project"
        stats["injectionIgnored"] += 1
    result = {
        "projectTitle": project_title,
        "requirements": requirements,
        "conflicts": conflicts,
        "completeness": completeness,
        "questions": questions,
        "brief": brief,
        "checklist": checklist,
        "validation": stats,
    }
    # Final cross-check between sections; reported, never hidden (the tests require it to be empty).
    stats["consistencyIssues"] = consistency_issues(result, request)
    return result
