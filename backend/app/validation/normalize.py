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

from . import contradictions, coverage, money, quality, recovery, scope
from .categories import (
    BRIEF_FIELDS,
    COMPLETENESS_CATEGORIES,
    COMPLETENESS_IDS,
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
RULE_REVIEW = "Flagged by BriefReady's contradiction rules: these statements may conflict. Check with the client."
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
    "budget": money.BUDGET_PATTERN,
    "timeline": coverage.DATE,
    "technical": re.compile(r"\b(domain|hosting|hosted|server)\b", re.I),
    "content": coverage.RESPONSIBILITY,
    "acceptance": coverage.ACCEPTANCE,
    "design": re.compile(r"\b(colou?rs?|palette|fonts?|typeface|typography|logo|brand guidelines?|" +
                         "|".join(sorted(quality.COLOUR_NAMES)) + r")\b", re.I),
    # A page count above one: "one-page" or "single page" says what kind of site it is, not which sections it has.
    "pages": re.compile(r"\b([2-9]|[1-9]\d|two|three|four|five|six|seven|eight|nine|ten)[- ]pages?\b", re.I),
    "payment": re.compile(r"\b(cash|card|upi|online payment|pay online|payment gateway|bank transfer)\b", re.I),
}
# Title words that only name the category: a missing "Budget" is answered by any confirmed budget item.
_CATEGORY_NAMES = {
    "budget": {"budget", "cost", "price", "pricing", "amount", "range", "total", "project"},
    "timeline": {"timeline", "deadline", "date", "launch", "schedule", "delivery", "time", "target", "project", "go", "live"},
    "goal": {"goal", "goals", "purpose", "objective", "objectives", "aim", "aims"},
    "features": {"core", "features", "feature", "functionality", "functionalities", "functions", "function"},
    "pages": {"pages", "page", "structure", "sitemap", "sections", "section", "navigation", "list"},
    "design": {"design", "style", "styling", "look", "feel", "visual", "visuals", "guidelines", "direction"},
    "content": {"content", "responsibility", "supply", "provision", "provider", "providers", "materials", "assets",
                "ownership", "provided", "supplied"},
    "payment": {"payment", "payments", "method", "methods", "options"},
    "technical": {"domain", "hosting", "setup", "host", "technical"},
    "acceptance": {"completion", "criteria", "acceptance", "sign", "off", "signoff", "approval", "process"},
}
# Words that add nothing to a category name ("Website design requirements", "Content details").
_FILLER = {"specific", "details", "detail", "information", "info", "requirements", "requirement", "preferences",
           "preference", "project", "website", "site", "app", "overall", "general", "basic", "key", "main",
           "defined", "clear", "missing", "needed", "required", "unspecified", "unknown", "and"}


def _restates_name(title):
    """True when a title asks only for the business name ("Business name", "Brand name"), nothing else."""
    rest = [w for w in quality.words(title) if w not in quality.STOPWORDS and w not in
            {"business", "company", "brand", "firm", "shop", "store", "studio", "restaurant", "cafe", "café", "clinic",
             "practice", "organisation", "organization", "venue", "name", "names", "s"}]
    return not rest


def _restates_category(title, category):
    """True when a title only names its category ("Design and style", "Content supply", "Budget")."""
    names = _CATEGORY_NAMES.get(category)
    tokens = [w for w in quality.words(title) if w not in quality.STOPWORDS]
    return bool(names and tokens and all(w in names or w in _FILLER for w in tokens)
                and any(w in names for w in tokens))


# Wording of tasks added for confirmed requirements the AI gave no task for (a budget is not "delivered").
TASK_TEMPLATES = {
    "budget": "Plan and price the work within the agreed budget: {title}",
    "timeline": "Schedule the work to meet: {title}",
    "payment": "Set up the agreed payment method: {title}",
    "pages": "Build the agreed pages: {title}",
    "content": "Collect the agreed content: {title}",
    "acceptance": "Agree sign-off using: {title}",
    "technical": "Arrange: {title}",
    "design": "Apply the agreed style: {title}",
    "maintenance": "Agree the support arrangement: {title}",
}


def _task_text(r):
    """An actionable task for a confirmed requirement that has no task yet.

    Budgets, dates, pages and the like are not "delivered": each category has its own wording. A budget
    title without the amount ("Budget limit") is replaced by the amount from the client's own words.
    """
    title = r["title"]
    if r["category"] == "budget" and not re.search(r"\d", title):
        amounts = [a for q in r.get("evidence", []) for a in money.budget_amounts(q)]
        if amounts:
            title = money.budget_title(amounts[0])
    return TASK_TEMPLATES.get(r["category"], "Deliver: {title}").format(title=title)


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


_PAGE_CUE = re.compile(r"\b(pages?|sections?|sitemap|site map|navigation|tabs)\b", re.I)
# Phrases that only say what kind of website it is ("a landing page", "a one-page site", "a single web page").
_PROJECT_TYPE_PAGE = re.compile(r"\b(?:landing|one|single|1|web)[- ]?pager?\b(?!\s+(?:for each|for every|per|each)\b)", re.I)


def _design_noun(title):
    """The title is about the design options themselves ("Three logo options"), not a wider package."""
    return any(coverage._QUANTITY_NOUNS.get(w) == "design" for w in quality.words(title))


def _design_quantity(text):
    """A count of design deliverables: "three options", "2 logo concepts", "four variations"."""
    return any(coverage._QUANTITY_NOUNS[m.group("noun").lower()] == "design" for m in coverage.QUANTITY.finditer(text))


def _stable_category(category, title, evidence, excluded, kind):
    """The same statement lands in the same category on every run.

    - An exclusion ("Not required: blog") is filed by what is excluded: payment, hosting, or features.
    - On a website, "pages" is kept for statements about pages or sections (a page count, a list of
      page names, the word page or section in the quote); displaying information ("see our menu",
      "list class timings") is a feature. A feature quoted from a page count or list becomes pages.
    """
    if excluded:
        if quality.PAYMENT_TOPIC.search(title):
            return "payment"
        if _HOSTING_WORDS.search(title):
            return "technical"
        return "features" if kind != "other" else "other"
    if not evidence:
        return category
    joined = " ".join(evidence)
    if kind == "other" and category in ("features", "other") and _design_quantity(joined) and _design_noun(title):
        # "I need three options to choose from" on a logo, titled by those options: the number of design
        # options is a design deliverable, the same category the rule-based check files it under, whichever provider answered.
        return "design"
    if kind != "website" or category not in ("features", "pages"):
        return category
    page_names = len(quality.PAGE_NAMES & set(quality.words(joined)))
    if category == "pages" and not (_PAGE_CUE.search(joined) or page_names >= 2):
        return "features"
    if category == "pages" and _PROJECT_TYPE_PAGE.search(joined):
        # "Landing page for my yoga classes" names the kind of project, not its structure: without sections,
        # several page names, a page count above one or a named page, it is the goal, and the page
        # structure stays an open question.
        rest = _PROJECT_TYPE_PAGE.sub(" ", joined)
        if not (_PAGE_CUE.search(rest) or len(quality.PAGE_NAMES & set(quality.words(rest))) >= 2):
            return "goal"
    if category == "features" and (contradictions.PAGE_COUNT.search(joined) or (page_names >= 3 and "," in joined)):
        return "pages"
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


def answer_evidence(item):
    """Quotes from the client's clarification answer that confirmed this item (empty for request-only items)."""
    clar = item.get("clarification") if isinstance(item, dict) else None
    if not isinstance(clar, dict) or clar.get("outcome") != "resolved":
        return []
    return [q for q in clar.get("quotes") or [] if isinstance(q, str) and q]


def _brief_line(r, preference_quotes=(), title=None):
    """'• Title: description (“quote”; “quote”)' from the validated item and all of its evidence.

    The description is used only when it adds wording that is backed by the quotes and contradicts
    none of their numbers, colours or materials; otherwise only the quotes are shown.
    """
    title = title or r["title"]
    quotes = [_quote_text(q, r["title"], [p for p in preference_quotes if p not in r["evidence"]]) for q in r["evidence"]]
    answer_quotes = answer_evidence(r)
    quoted = "; ".join([f"“{q}”" for q in quotes] + [f"client answer: “{q}”" for q in answer_quotes])
    detail = (r.get("detail") or "").strip()
    joined = " ".join(list(r["evidence"]) + answer_quotes)
    useful = (detail and detail.rstrip(".").lower() != r["title"].lower()
              and not quality.similar(detail, r["title"], 0.9)
              and not quality.contradicts_specifics(detail, list(r["evidence"]) + answer_quotes)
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


def _quote_fits(item, quote):
    """True if the quote is about the item: shared wording or concept, or the same figure ("60 second" for
    "Video length: exactly 60 seconds")."""
    if quality.supports(item["title"], [quote], item.get("detail", ""), item["category"]):
        return True
    figures = {n.replace(",", "") for n in _NUMBER.findall(quote)}
    return bool(figures & {n.replace(",", "") for n in _NUMBER.findall(f"{item['title']} {item.get('detail', '')}")})


_ASKS_FOR_BUDGET = re.compile(r"\b(?:what|how much|which)\b[^?]*\bbudget\b|\bbudget range\b|\bhow much\b[^?]*\b(?:spend|pay)\b",
                              re.I)


def _reasks_budget(text, items):
    """True if a question asks for a budget amount that the client already gave in the linked items."""
    stated = any(i["category"] == "budget" and money.budget_amounts(q) for i in items for q in i.get("evidence") or [])
    plain = re.sub(r"“[^”]*”", " ", text or "")
    return stated and bool(_ASKS_FOR_BUDGET.search(plain)) and not money.budget_amounts(plain)


def _question_for_group(category, items, request, profile=None, confirmed_categories=()):
    """One specific question for open items that ask for the same decision and have no question yet.

    Worded for the project type (a logo job is asked when it needs the final files, not its launch
    date), and quoting the client's own words when an item is unclear.
    """
    profile = profile or scope.project_profile(request)
    if all("question" in i for i in items):  # conflicts carry their own resolving question
        conflict = items[0]
        return {"question": conflict["question"], "impact": "Resolves contradictory statements in the request.",
                "relatedIds": [i["id"] for i in items]}
    detail_item = next((i for i in items if i.get("detailKind") and i.get("status") == "missing"), None)
    if detail_item is not None:  # the open rules of a confirmed feature, asked by name
        return {**scope.detail_question(detail_item, profile, request), "relatedIds": [i["id"] for i in items]}
    unclear = [i for i in items if i.get("status") == "unclear"]
    # Only words that support the item are quoted: a quote the AI attached to the wrong item ("Members should
    # pay…" on "Class booking") would make the question read as if it were about something else.
    quoted = next(((i, q) for i in unclear for q in i.get("evidence", []) if _quote_fits(i, q)), None)
    quote = quoted[1] if quoted else None
    template = scope.question_template(category, profile, quality.is_single_page(request))
    specific = [i for i in items if i.get("status") == "missing" and not _restates_category(i["title"], category)
                and i["title"] != scope.DELIVERABLE_TITLE]
    if category == "budget" and quote and money.budget_amounts(quote):
        # The client gave an amount ("Monthly budget is ₹20,000"): asking for a budget range again would ask
        # for what they already said. What is open is whether that amount is the whole, fixed budget.
        question = "Is that the full budget for all the work, and is it fixed?"
    elif category in ("features", "other", "maintenance") and quote and _NUMBER.search(quote):
        # The client gave a figure ("60 second", "500 flyers"): ask whether it is final, not for the figure.
        question = f"Is that final for {quoted[0]['title'].rstrip('.').lower()}, or could it still change?"
    elif category in ("features", "other", "maintenance") and unclear and not quote and not specific:
        # An unclear feature with no usable quote is asked about by name, not with the generic template.
        question = f"What should {_join_titles(unclear).rstrip('.').lower()} include, and how should it work?"
    elif category in ("features", "other", "maintenance") and specific and not quote:
        # A named missing topic ("Customer accounts") is asked about by name, not with the generic template.
        question = f"Do you need {_join_titles(specific).rstrip('.').lower()}, and if so, what should be included?"
    elif specific and not quote and category in confirmed_categories:
        # Part of this topic is already confirmed ("₹20,000 per month"): ask for the named open detail
        # ("Ad spend split"), never again for what the client already gave.
        question = f"Could you confirm the {_join_titles(specific).rstrip('.').lower()}?"
    elif template:
        question = template
    else:
        question = f"Can you tell us more about: {_join_titles(items).rstrip('.')}?"
    if quote:
        quote = quote.rstrip()
        question = f"You said “{quote}”{'' if quote[-1:] in '.!?' else '.'} {question}"
    return {"question": question, "impact": scope.impact_text(category, profile),
            "relatedIds": [i["id"] for i in items]}


_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _invented_numbers(text, request, items):
    """Numbers in a question or impact that neither the request nor its items contain (an AI estimate)."""
    known = request + " " + " ".join(" ".join(i.get("evidence") or []) for i in items)
    known_numbers = {n.replace(",", "") for n in _NUMBER.findall(known)}
    return any(n.replace(",", "") not in known_numbers for n in _NUMBER.findall(text or ""))


def build_sections(request, requirements, conflicts, *, relevant, covered_by, raw_questions, raw_checklist,
                   id_map, stats, keep_ids=False, max_checklist=MAX_CHECKLIST):
    """Completeness, questions, brief and checklist from validated requirements and conflicts.

    Used by normalise_analysis (first analysis) and by the clarification workflow (after client answers
    are applied), so both build every section with the same rules.

    keep_ids: questions and tasks that already have an id keep it (so the user's edits, answers and ticks
    stay attached across updates); new ones get ids derived from the items they belong to.
    """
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
    profile = scope.project_profile(request)
    for cid, label in COMPLETENESS_CATEGORIES:
        label = scope.category_label(cid, profile, label)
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
        confirmed = [r for r in confirmed if r["id"] not in excluded_ids]
        if cid in covered_by and not (confirmed or unclear or missing or conflicting):
            completeness.append({"id": cid, "label": label, "status": "covered",
                                 "note": f"Covered by: {_join_titles(covered_by[cid])}."[: LIMITS["note"]]})
            continue
        if cid not in relevant and not (confirmed or unclear or missing or conflicting):
            completeness.append({"id": cid, "label": label, "status": "not_applicable",
                                 "note": scope.not_relevant_note(cid, profile, quality.NOT_RELEVANT_NOTES.get(
                                     cid, "Not relevant to this request."))})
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

    # ---- Questions: tied to open items, specific, one per decision, prioritised by dependencies ----
    profile = scope.project_profile(request)
    confirmed_categories = {r["category"] for r in by_status["confirmed"] if r["id"] not in excluded_ids}
    for key in ("questionsRewritten", "impactsReplaced", "duplicateQuestionsMerged"):
        stats.setdefault(key, 0)

    def item_key(rid):
        return scope.decision_key(open_items[rid])

    def covers(keys_a, keys_b):
        """Every decision in keys_b is already asked for in keys_a."""
        return all(any(scope.same_decision(a, b) for a in keys_a) for b in keys_b)

    questions = []
    for item in raw_questions:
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
        items = [open_items[r] for r in related]
        impact = _text(item.get("impact"), LIMITS["impact"])
        if not scope.question_relevant(text, items, profile) or _invented_numbers(text, request, items) \
                or quality.INJECTION.search(text) or _reasks_budget(text, items) \
                or (not profile["known"] and items[0]["category"] == "goal"):
            # (An unknown project's first decision, what is being made, is always asked in the same words,
            # whichever provider answered, so it is never lost in a provider's own wording.)
            # Generic, about another topic, or with figures nobody gave: ask specifically about the linked items,
            # using every open item of the same decision (so the client's own words can be quoted).
            keys = {item_key(r) for r in related}
            context = items + [i for iid, i in open_items.items() if iid not in related and "question" not in i
                               and any(scope.same_decision(item_key(iid), k) for k in keys)]
            # The new wording asks for the first decision only, so it is linked only to that decision's items;
            # the other items are asked about by their own question.
            first = item_key(related[0])
            related = [r for r in related if scope.same_decision(item_key(r), first)]
            items = [open_items[r] for r in related]
            context = [i for i in context if scope.same_decision(item_key(i["id"]), first)]
            generated = _question_for_group(items[0]["category"], context, request, profile, confirmed_categories)
            text = generated["question"]
            impact = generated["impact"]
            stats["questionsRewritten"] += 1
        if impact and (_invented_numbers(impact, request, items) or len(quality.content_stems(impact)) < 3):
            impact = ""  # an estimate or an empty phrase: replaced by the deterministic impact below
            stats["impactsReplaced"] += 1
        keys = [item_key(r) for r in related]
        same = next((q for q in questions if set(q["relatedIds"]) == set(related)), None)
        # The same decision asked twice in different words: merged, keeping every requirement link.
        # Different decisions in one category ("online booking" and "customer accounts") stay apart.
        same = same or next((q for q in questions if covers(q["_keys"], keys)), None)
        if same is None:
            wider = next((q for q in questions if covers(keys, q["_keys"])), None)
            if wider is not None:
                # The new question asks for more: it takes the earlier one's place (and keeps its id).
                wider.update({"question": text, "impact": impact or wider["impact"],
                              "relatedIds": related + [r for r in wider["relatedIds"] if r not in related],
                              "_keys": keys + [k for k in wider["_keys"] if k not in keys]})
                stats["questionsMerged"] += 1
                stats["duplicateQuestionsMerged"] += 1
                continue
        if same is not None:
            same["relatedIds"] += [r for r in related if r not in same["relatedIds"]]
            same["_keys"] += [k for k in keys if k not in same["_keys"]]
            stats["questionsMerged"] += 1
            stats["duplicateQuestionsMerged"] += 1
            continue
        entry = {"question": text, "impact": impact, "relatedIds": related, "_keys": keys}
        if keep_ids and isinstance(item.get("id"), str) and item["id"]:
            entry["id"] = item["id"][:40]
            for key in ("followUpOf", "answerId"):
                if isinstance(item.get(key), str):
                    entry[key] = item[key][:40]
        questions.append(entry)
    # Each open item is asked about by one question only (the first one that names it).
    linked = set()
    for q in questions:
        q["relatedIds"] = [r for r in q["relatedIds"] if not (r in linked or linked.add(r))]
    questions = [q for q in questions if q["relatedIds"]]
    covered = {rid for q in questions for rid in q["relatedIds"]}
    uncovered = [i for iid, i in open_items.items() if iid not in covered]
    for conflict in [i for i in uncovered if "question" in i]:
        questions.append({**_question_for_group(conflict["category"], [conflict], request, profile),
                          "_keys": [item_key(conflict["id"])]})
        stats["questionsAdded"] += 1
    groups = []
    rank = lambda i: QUESTION_CATEGORY_ORDER.index(i["category"]) if i["category"] in QUESTION_CATEGORY_ORDER else 99
    for item in sorted([i for i in uncovered if "question" not in i], key=rank):
        key = item_key(item["id"])
        asked = next((q for q in questions if any(scope.same_decision(k, key) for k in q["_keys"])), None)
        if asked is not None:
            # Already asked under another item of the same decision: linked there, not asked twice.
            asked["relatedIds"].append(item["id"])
            continue
        group = next((g for g in groups if scope.same_decision(g[0], key)), None)
        if group is None:
            groups.append((key, [item]))
        else:
            group[1].append(item)
    for key, group in groups:
        questions.append({**_question_for_group(group[0]["category"], group, request, profile, confirmed_categories),
                          "_keys": [key]})
        stats["questionsAdded"] += 1
    scope.plan_questions(questions, open_items, profile)
    for q in questions:
        items = [open_items[r] for r in q["relatedIds"]]
        if not q["impact"]:
            q["impact"] = scope.impact_text(items[0]["category"], profile)
        q["_rank"] = min(rank(i) for i in items)
    questions.sort(key=lambda q: (PRIORITIES.index(q["priority"]), not q["_conflict"], -q["_blocks"], q["_rank"]))
    extra_keys = ("blocks", "affects", "priorityReason")
    if keep_ids:
        used = set()
        kept_questions = []
        for q in questions[:MAX_QUESTIONS]:
            qid = q.get("id") or "q-" + "-".join(q["relatedIds"])  # stable: derived from the items it asks about
            qid = qid[:40]
            if qid in used:
                continue
            used.add(qid)
            entry = {"id": qid, "priority": q["priority"], "question": q["question"], "impact": q["impact"],
                     "relatedIds": q["relatedIds"], **{k: q[k] for k in extra_keys}}
            for key in ("followUpOf", "answerId"):
                if q.get(key):
                    entry[key] = q[key]
            kept_questions.append(entry)
        questions = kept_questions
    else:
        questions = [
            {"id": f"q{n}", "priority": q["priority"], "question": q["question"], "impact": q["impact"],
             "relatedIds": q["relatedIds"], **{k: q[k] for k in extra_keys}}
            for n, q in enumerate(questions[:MAX_QUESTIONS], start=1)
        ]

    # ---- Brief: every confirmed requirement, with its verified quote, and nothing else ----
    # Sections follow the project type: a branding job gets no Pages or hosting section, and a
    # single-page site lists sections, not pages. A section is left out only when its topic is not
    # relevant AND nothing (confirmed, unclear, missing or conflicting) belongs to it, so a confirmed
    # requirement is never dropped.
    brief = []
    kind = quality.project_kind(quality.without_exclusions(request))
    labels = {"features": "Confirmed features" if kind != "other" else "Confirmed deliverables",
              "technical": scope.category_label("technical", profile, "Domain and hosting")}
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
            # For a logo job "logo" names the deliverable, not a style: the same type-aware pattern as completeness.
            pattern = scope.design_answer_pattern(profile, COVERED_BY[fid]) if fid == "design" else COVERED_BY[fid]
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
            # The open rules of a confirmed feature are named, so the brief says what is still to be agreed.
            details = [r for r in open_here if r.get("detailKind") and r["status"] == "missing"]
            if details:
                lines.append(f"Still to be agreed: {_join_titles(details).rstrip('.')}")
            if len(details) < len(open_here):
                lines.append(STILL_TO_CONFIRM)
        brief.append({"id": fid, "label": labels.get(fid, label), "value": "\n".join(lines)[: LIMITS["brief"]] or TO_BE_CONFIRMED})

    # ---- Checklist: tasks backed by confirmed, in-scope requirements only ----
    checklist = []
    in_scope_ids = confirmed_ids - excluded_ids
    for item in raw_checklist:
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
        task = {"text": text, "requirementIds": ids}
        if keep_ids and isinstance(item.get("id"), str) and item["id"]:
            task["id"] = item["id"][:40]
        checklist.append(task)
    tasked = {rid for task in checklist for rid in task["requirementIds"]}
    for r in in_scope:
        if r["id"] not in tasked:
            task = {"text": _task_text(r)[: LIMITS["task"]], "requirementIds": [r["id"]]}
            if keep_ids:
                task["id"] = f"d-{r['id']}"  # stable for the requirement, so ticks and edits stay attached
            checklist.append(task)
            stats["tasksAdded"] += 1
    if keep_ids:
        seen_ids = set()
        checklist = [t for t in checklist if not (t.get("id") in seen_ids or seen_ids.add(t.get("id")))][:max_checklist]
        checklist = [{"id": t.get("id") or f"d-{t['requirementIds'][0]}", "text": t["text"], "requirementIds": t["requirementIds"]}
                     for t in checklist]
    else:
        checklist = [{"id": f"d{n}", **task} for n, task in enumerate(checklist[:max_checklist], start=1)]

    scope_summary = scope.build_scope(requirements, conflicts, questions, profile, is_excluded_item)
    return {"completeness": completeness, "questions": questions, "brief": brief, "checklist": checklist,
            "scope": scope_summary}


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
    # Rule-based contradictions (page counts, payment methods, deadlines) found in the client's own words,
    # so they do not depend on the AI noticing them. An AI conflict about the same statements is kept as is.
    stats["ruleConflicts"] = stats["ruleReviews"] = 0
    rule_reviews = []
    # Only on top of a real AI answer: an empty or unusable answer stays an error (never filled in here).
    ai_items = [i for i in _list(raw.get("requirements")) if isinstance(i, dict) and i.get("status") in REQUIREMENT_STATUSES
                and _text(i.get("title"), LIMITS["title"])]
    findings = contradictions.detect(request, quality.exclusion_spans(request), injected_spans) \
        if (ai_items or conflicts) else []
    for finding in findings:
        finding_spans = [_spans(request, [q]) for q in finding["evidence"]]
        same = any(c["category"] == finding["category"] and any(_overlaps(fs, _spans(request, c["evidence"]))
                                                                 for fs in finding_spans)
                   or all(_overlaps(fs, _spans(request, c["evidence"])) for fs in finding_spans) for c in conflicts)
        if same:
            continue
        if finding["kind"] == "conflict" and len(conflicts) < MAX_CONFLICTS:
            conflicts.append({"id": f"x{len(conflicts) + 1}", "category": finding["category"], "title": finding["title"],
                              "explanation": finding["explanation"], "evidence": finding["evidence"],
                              "question": finding["question"]})
            stats["ruleConflicts"] += 1
        elif finding["kind"] == "review":
            rule_reviews.append(finding)
    conflict_spans = [_spans(request, c["evidence"]) for c in conflicts]
    kind = quality.project_kind(quality.without_exclusions(request))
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
        category = _stable_category(category, title, evidence, excluded, kind)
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
            elif category == "budget" and recovery.amount_doubt(request, evidence):
                # "If you add a shop, the budget is ₹80,000", "our old site cost ₹30,000": not a confirmed budget.
                status, reason = "unclear", recovery.amount_doubt(request, evidence)
                stats["budgetDoubted"] = stats.get("budgetDoubted", 0) + 1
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

    # Recovery: a budget or deadline the request states explicitly is confirmed from the client's own words
    # when the AI left it unclear (or titled it so that it failed the evidence check).
    stats["recovered"] = 0
    blocked = injected + [s for spans in conflict_spans for s in spans] + quality.exclusion_spans(request)
    for cat, finder in recovery.FINDERS.items():
        if not real_answer or any(c["status"] == "confirmed" and c["category"] == cat and not c.get("excluded")
                                  for c in candidates):
            continue
        found = finder(request, blocked)
        if not found:
            continue
        quote, new_title = found
        quote_spans = _spans(request, [quote])
        if cat == "goal" and any(c["evidence"] and _overlaps(_spans(request, c["evidence"]), quote_spans)
                                 for c in candidates):
            continue  # the AI used this statement for another item: its reading stands
        same = [c for c in candidates if c["status"] == "unclear" and c["evidence"] and not c.get("derived_term")
                and (c["category"] == cat or c["category"] == "other")
                and _overlaps(_spans(request, c["evidence"]), quote_spans)]
        if same:
            keep = same[0]
            ok_title = quality.supports(keep["title"], [quote], keep["detail"], cat) and \
                not quality.contradicts_specifics(keep["title"], [quote])
            keep.update({"status": "confirmed", "category": cat, "evidence": [quote], "reason": "",
                         "title": keep["title"] if ok_title else new_title, "review": recovery.RECOVERED_REVIEW,
                         "detail": keep["detail"] if ok_title else quote})
            for extra in same[1:]:
                candidates.remove(extra)
                stats["duplicatesRemoved"] += 1
                if extra["model_id"]:
                    id_map.setdefault(extra["model_id"], keep)
        else:
            candidates.append({"model_id": "", "status": "confirmed", "category": cat, "title": new_title,
                               "detail": quote, "reason": "", "evidence": [quote], "review": recovery.RECOVERED_REVIEW,
                               "preference": False, "excluded": False, "coverage": cat})
        stats["recovered"] += 1

    # Possible contradictions the rules could not settle: shown as unclear items for the person to check.
    for finding in rule_reviews:
        candidates.append({"model_id": "", "status": "unclear", "category": finding["category"], "title": finding["title"],
                           "detail": finding["explanation"],
                           "reason": f"Possible contradiction: {finding['explanation']} Check with the client.",
                           "evidence": finding["evidence"], "review": RULE_REVIEW, "preference": False,
                           "excluded": False, "rule_review": True})
        stats["ruleReviews"] += 1

    # An unclear item that only restates one side of a conflict is the conflict itself: the conflict keeps
    # both quotes and asks the question, so the item is merged into it (same result on every run).
    stats["conflictMerged"] = 0
    for r in list(candidates):
        if r["status"] != "unclear" or not r["evidence"] or r.get("rule_review"):
            continue
        r_spans = _spans(request, r["evidence"])
        target = next((c for c, spans in zip(conflicts, conflict_spans)
                       if all(_mostly_inside([s], spans, 0.6) for s in r_spans)), None)
        if target is not None:
            candidates.remove(r)
            stats["conflictMerged"] += 1
            if r["model_id"]:
                id_map.setdefault(r["model_id"], target["id"])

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
    # Refined by the project type: an unknown or software-only project is not given website topics.
    profile = scope.project_profile(request)
    relevant = scope.adjust_relevant(relevant, profile, candidates + [{**c, "status": "conflict"} for c in conflicts],
                                     request)
    covered_patterns = dict(COVERED_BY, design=scope.design_answer_pattern(profile, COVERED_BY["design"]))
    if "branding" in profile["types"]:
        # "We need a logo" filed under Design names what is made, not how it should look: it is the goal, so the
        # style direction (the core decision of a logo job) is still listed and asked about.
        for r in candidates:
            if r["category"] == "design" and r["status"] == "confirmed" and r["evidence"] \
                    and not any(covered_patterns["design"].search(q) for q in r["evidence"]) \
                    and any(re.search(r"\blogo\b", q, re.I) for q in r["evidence"]) \
                    and not quality.CONCRETE_DESIGN.search(re.sub(r"\blogos?\b", " ", " ".join(r["evidence"]), flags=re.I)):
                r["category"] = "goal"
    kept = []
    for r in candidates:
        if r["status"] == "missing" and r["category"] in COMPLETENESS_IDS and r["category"] not in relevant:
            stats["assumptionsRemoved"] += 1
            continue
        if r["status"] == "missing" and profile["named"] and scope.asks_for_name(r["title"]) \
                and _restates_name(r["title"]):
            stats["answeredRemoved"] += 1  # the request already names the business
            continue
        if r["status"] == "missing":
            # Already answered: a confirmed quote in the same category gives what this "missing" item asks for
            # (e.g. "Completion criteria" when measurable criteria are stated, "Brand colours" when colours are given).
            quotes = [q for c in candidates if c["status"] == "confirmed" and c["category"] == r["category"]
                      and not EXCLUDED_PREFIX.match(c["title"]) for q in c["evidence"]]
            start_date = r["category"] == "timeline" and re.search(r"\bstart", r["title"], re.I) and \
                not any(contradictions.parse_date(q) for q in quotes)  # "for 3 months" does not say when it starts
            if not start_date and (quality.already_answered(r["title"], quotes)
                                   or (quotes and _restates_category(r["title"], r["category"]))):
                stats["answeredRemoved"] += 1
                continue
            # Answered by a confirmed statement filed under another category ("I already own the domain" under
            # Other answers a missing "Domain name"): needs both the category's concrete evidence and shared wording.
            pattern = covered_patterns.get(r["category"])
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
    # An exclusion says what is NOT built, so it does not answer its category (excluded topics that are not
    # relevant at all are marked not_applicable below).
    present = {r["category"] for r in seen if not r.get("excluded")} | {c["category"] for c in conflicts}
    for cid, label in COMPLETENESS_CATEGORIES:
        if cid in present or cid not in relevant or not real_answer:
            continue
        pattern = covered_patterns.get(cid)
        answering = [r for r in buckets["confirmed"] if not r.get("excluded") and pattern
                     and any(pattern.search(q) for q in r["evidence"])]
        if answering:
            covered_by[cid] = answering
            continue
        if quality.excluded_by_request(request, label):
            continue
        unknown_goal = cid == "goal" and not profile["known"]  # the first decision: what should be made
        gap = {"model_id": "", "status": "missing", "category": cid,
               "title": scope.DELIVERABLE_TITLE if unknown_goal else scope.category_label(cid, profile, label),
               "detail": scope.DELIVERABLE_DETAIL if unknown_goal else scope.gap_detail(cid, profile, GAP_DETAIL[cid]),
               "reason": GAP_REASON, "evidence": [], "review": None, "preference": False}
        buckets["missing"].append(gap)
        seen.append(gap)
        stats["gapsAdded"] = stats.get("gapsAdded", 0) + 1

    # Unknown project type: what is being made is the first open decision, unless a confirmed statement names it.
    if real_answer and scope.needs_deliverable(profile, [q for r in buckets["confirmed"] for q in r["evidence"]]) \
            and not any(r["category"] == "goal" and r["status"] != "confirmed" for r in seen):
        gap = {"model_id": "", "status": "missing", "category": "goal", "title": scope.DELIVERABLE_TITLE,
               "detail": scope.DELIVERABLE_DETAIL, "reason": GAP_REASON, "evidence": [], "review": None,
               "preference": False}
        buckets["missing"].insert(0, gap)
        seen.append(gap)
        stats["gapsAdded"] = stats.get("gapsAdded", 0) + 1

    # Confirmed features named without the rules that change the work (booking, ordering, loyalty, accounts,
    # connections, payment methods), and a start date when only a duration is given: the feature stays
    # confirmed and the missing detail becomes its own open decision, linked to it.
    if real_answer:
        details = scope.detail_decisions(
            [r for r in buckets["confirmed"]], [r for r in seen if r["status"] != "confirmed"], conflicts,
            request, profile, blocked=injected + quality.exclusion_spans(request))
        for feature, kind, title, detail in details:
            gap = {"model_id": "", "status": "missing", "category": feature["category"], "title": title,
                   "detail": detail, "reason": scope.DETAIL_REASON, "evidence": [], "review": None,
                   "preference": False, "detail_of": feature, "detail_kind": kind}
            buckets["missing"].append(gap)
            seen.append(gap)
            stats["detailsAdded"] = stats.get("detailsAdded", 0) + 1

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
            if r.get("detail_of"):
                entry["detailOf"] = r["detail_of"]["id"]  # the confirmed feature whose rules are still open
                entry["detailKind"] = r["detail_kind"]
            requirements.append(entry)
    for r in seen:
        if r["model_id"]:
            id_map[r["model_id"]] = r["id"]
    for model_id, target in list(id_map.items()):
        if isinstance(target, dict):  # duplicate -> kept item
            id_map[model_id] = target["id"]

    project_title = _text(raw.get("projectTitle"), LIMITS["title"], "Client project")
    if quality.title_from_injection(request, project_title, injected):
        project_title = "Client project"
        stats["injectionIgnored"] += 1
    sections = build_sections(request, requirements, conflicts, relevant=relevant, covered_by=covered_by,
                              raw_questions=_list(raw.get("questions")), raw_checklist=_list(raw.get("checklist")),
                              id_map=id_map, stats=stats)
    result = {"projectTitle": project_title, "requirements": requirements, "conflicts": conflicts, **sections,
              "validation": stats}
    # Final cross-check between sections; reported, never hidden (the tests require it to be empty).
    stats["consistencyIssues"] = consistency_issues(result, request)
    return result
