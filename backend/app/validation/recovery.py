"""Evidence-based recovery of explicitly stated budgets and deadlines (no AI call).

The AI sometimes marks a clearly stated budget or deadline as unclear, or titles it so that the
evidence check downgrades it ("Budget of 60000 INR" for "Our budget is ₹60,000" before the money
parser existed). When that happens the request still says it plainly, so it is recovered from the
client's own words:

- budget: one statement with a budget word (or a currency) and an amount that is clearly money
  ("₹60,000", "60k", "1.5 lakh rupees", "between ₹40,000 and ₹60,000", "up to $5,000");
- deadline: one statement with a deadline word and an explicit date or duration
  ("launch by 30 January", "live within 6 weeks");
- goal: one statement asking for a named deliverable ("I need a website for my clothing business"),
  only when no confirmed goal exists.

Never recovered: hedged or approximate amounts and dates ("around 50k, maybe less", "next month or
so"), conditional ones ("if the budget allows"), amounts that are not this project's budget (a past
cost, a monthly or per-item price, the price of what the client sells, "excluding GST"), statements
inside an exclusion, a conflict or
injected instructions, and requests that state two different budgets or deadlines (that is a
question for the client, not something to pick for them). A relative date ("next month") is not
explicit enough to recover.
"""

import re

from . import contradictions, money, quality

RECOVERED_REVIEW = "Confirmed by BriefReady: the request states this explicitly. Check the wording."
HEDGE = re.compile(r"\b(maybe|perhaps|possibly|probably|or so|flexible|negotiable|not sure|depends|depending|ish|tbd|"
                   r"tbc|to be decided|to be confirmed|roughly|around|about|approximately|approx|something like|"
                   r"give or take|ballpark|if|unless|subject to|provided that|could|might|later|eventually)\b|\?",
                   re.I)


# Amounts that are not the one-off budget for this project: what was paid before or elsewhere,
# recurring or per-unit prices, and prices of what the client sells.
OTHER_AMOUNT = re.compile(
    r"\b(?:per|each|a|an|every)\s+(?:month|year|week|day|hour|product|item|unit|piece|page|post|person|plate|"
    r"kg|class|session|order|revision)\b|\b(?:monthly|yearly|annual|annually|weekly|daily|hourly|retainer)\b|"
    r"\b(?:spent|paid|cost us|cost me|used to|last|previous|old|current|existing|competitors?|charged|quoted|"
    r"sell|sells|selling|sold|mrp)\b",
    re.I)
# Amounts with something added or left out ("excluding hosting", "plus GST"): explicit, but the title
# would drop the qualifier, so they are not confirmed automatically (the AI's reading stands).
QUALIFIED_AMOUNT = re.compile(r"\b(?:excluding|exclusive of|including|inclusive of|plus|gst|tax|taxes)\b", re.I)
NOT_PROJECT_BUDGET = re.compile(OTHER_AMOUNT.pattern + "|" + QUALIFIED_AMOUNT.pattern, re.I)
_CONDITION_WORD = re.compile(r"\b(?:if|unless|provided|in case|depending|depends|only when|once)\b", re.I)
_SEGMENT = re.compile(r"[^,;]+")

CONDITIONAL_AMOUNT = "The amount depends on a condition; confirm the budget with the client."
OTHER_AMOUNT_REASON = ("The amount may not be this project's budget (a past cost, a recurring or per-item price); "
                       "confirm the budget with the client.")
ALTERNATIVE_AMOUNTS = "The request gives alternative amounts or currencies; confirm which budget applies."


def amount_doubt(request, quotes):
    """Why a budget quoted from `quotes` should not be confirmed as the project's budget, or None.

    Checked in the statement around each quoted amount: a condition on it ("If you add a shop, the
    budget is ₹80,000"; "₹70,000 if you include a shop"), an amount that is not the project budget
    ("our old site cost ₹30,000", "₹500 per page"), and alternatives ("₹50,000, or ₹70,000 with a
    shop", "$2,000 or ₹1,60,000"). Plain explicit budgets, small ones included, are not doubted.
    """
    for quote in quotes:
        start = request.find(quote)
        if start == -1:
            continue
        end = start + len(quote)
        for part in contradictions.parts(request):
            if not (part[0] < end and start < part[1]):
                continue
            text = request[part[0]:part[1]]
            amounts = money.budget_amounts(text)
            inside = [a for a in amounts if part[0] + a.start < end and start < part[0] + a.end]
            if not inside:
                continue
            segments = [(m.start(), m.end()) for m in _SEGMENT.finditer(text)]
            for a in inside:
                i = next((n for n, (s, e) in enumerate(segments) if s <= a.start < e), None)
                if i is None:
                    continue
                here = text[segments[i][0]:segments[i][1]]
                before = text[segments[i - 1][0]:segments[i - 1][1]].strip() if i > 0 else ""
                after = text[segments[i + 1][0]:segments[i + 1][1]].strip() if i + 1 < len(segments) else ""
                if (_CONDITION_WORD.search(here) or re.match(r"(?:if|unless|provided|in case|once)\b", before, re.I)
                        or re.match(r"(?:if|unless|provided|in case)\b", after, re.I)):
                    return CONDITIONAL_AMOUNT
                if OTHER_AMOUNT.search(here):
                    return OTHER_AMOUNT_REASON
            values = {(a.currency, a.low, a.high) for a in amounts}
            currencies = {a.currency for a in amounts if a.currency}
            if len(currencies) > 1 or (len(values) > 1 and re.search(r"\bor\b", text, re.I)):
                return ALTERNATIVE_AMOUNTS
    return None


def _overlaps(span, spans):
    return any(span[0] < e and s < span[1] for s, e in spans)


def _subclause(request, part, span):
    """The clause of a statement around `span` (cut at ", " or " and " between full clauses)."""
    s, e = part
    for m in re.finditer(r",\s+|\s+and\s+(?=(?:we|i|it|the|our|my|you|they|launch|deadline|budget)\b)", request[s:e], re.I):
        cut_start, cut_end = s + m.start(), s + m.end()
        left, right = request[s:cut_start], request[cut_end:e]
        if len(quality.words(left)) < 3 or len(quality.words(right)) < 3:
            continue
        if cut_end <= span[0]:
            s = cut_end
        elif cut_start >= span[1]:
            e = cut_start
            break
    return s, e


def _sentence(request, span):
    for m in quality.SENTENCE.finditer(request):
        if m.start() <= span[0] < m.end():
            return m.group(0)
    return request[span[0]:span[1]]


def explicit_budget(request, blocked):
    """(quote, title) of the one explicit budget statement, or None."""
    found = []
    for part in contradictions.parts(request):
        text = request[part[0]:part[1]]
        amounts = [a for a in money.parse_amounts(text) if a.unit or money.BUDGET_CUE.search(text)]
        if not amounts or not (money.BUDGET_CUE.search(text) or any(a.currency for a in amounts)):
            continue
        if _overlaps(part, blocked):
            return None  # a budget inside an exclusion, a conflict or injected text: leave it to the person
        found.append((part, amounts))
    if len(found) != 1:
        return None  # no budget, or several budget statements: never pick one for the client
    part, amounts = found[0]
    values = {(a.currency, a.low, a.high, a.kind) for a in amounts}
    if len(values) != 1 or amounts[0].kind == "approx":
        return None
    span = (part[0] + amounts[0].start, part[0] + amounts[0].end)
    sentence = _sentence(request, span)
    if HEDGE.search(sentence) or NOT_PROJECT_BUDGET.search(sentence):
        return None
    clause = _subclause(request, part, span)
    quote = request[clause[0]:clause[1]].strip()
    return quote, money.budget_title(amounts[0])


def explicit_deadline(request, blocked):
    """(quote, title) of the one explicit whole-project deadline, or None."""
    statements = contradictions.deadline_statements(request, [])
    if not statements:
        return None
    values = {v for _, v, _ in statements}
    if len(values) != 1:
        return None
    span, value, firm = statements[0]
    if not firm or _overlaps(span, blocked) or any(_overlaps(s, blocked) for s, _, _ in statements):
        return None
    text = request[span[0]:span[1]]
    found = contradictions.parse_date(text) if value[0] == "date" else contradictions.parse_duration(text)
    inner = (span[0] + found[-1][0], span[0] + found[-1][1])
    rest = text[:found[-1][0]] + " " * (found[-1][1] - found[-1][0]) + text[found[-1][1]:]
    if contradictions.parse_date(rest) or contradictions.parse_duration(rest):
        return None  # two dates in one statement ("30 January or 15 February"): alternatives, not one deadline
    if re.search(r"\b(?:between|either|or)\b", request[span[0]:span[1]], re.I):
        return None  # a window or alternatives ("between 1 and 15 February"): ask, do not pick
    if HEDGE.search(_sentence(request, inner)):
        return None
    clause = _subclause(request, span, inner)
    quote = request[clause[0]:clause[1]].strip()
    title = quote[:1].upper() + quote[1:]
    if len(title) > 60:
        title = title[:60].rsplit(" ", 1)[0] + "…"
    return quote, title


# "I need a website for my clothing business": the client asks for a named kind of deliverable.
GOAL_STATEMENT = re.compile(
    r"\b(?:i|we)\s+(?:(?:really|also|just|only|now)\s+)?(?:need|want|would like|'d like|are looking for|am looking for|require)\s+"
    r"(?:a|an|the|our|my|new|some)?\b[^.!?\n]{0,40}?\b(?:website|web ?site|landing page|web ?page|online store|"
    r"e-?commerce (?:site|store)|app|application|logo|brand identity|branding|portal|platform|booking system)\b",
    re.I)


def explicit_goal(request, blocked):
    """(quote, title) of the one statement asking for a named deliverable, or None.

    Used only when no confirmed goal exists, so a request that plainly says what it wants never shows the
    goal as "not mentioned". Two such statements, a hedge, or injected/excluded text: nothing is recovered.
    """
    found = []
    for part in contradictions.parts(request):
        text = request[part[0]:part[1]]
        if GOAL_STATEMENT.search(text):
            found.append(part)
    if len(found) != 1 or _overlaps(found[0], blocked):
        return None
    part = found[0]
    if HEDGE.search(_sentence(request, part)):
        return None
    quote = request[part[0]:part[1]].strip()
    title = quote[:1].upper() + quote[1:]
    if len(title) > 60:
        title = title[:60].rsplit(" ", 1)[0] + "…"
    return quote, title


FINDERS = {"budget": explicit_budget, "timeline": explicit_deadline, "goal": explicit_goal}
