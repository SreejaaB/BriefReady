"""Rule-based contradiction checks (no AI call).

Three kinds of contradiction are looked for in the client's own words, so they are found on every
run whatever the AI returns:

1. Page count against explicitly requested separate pages
   ("around 3 pages" + "separate pages for cakes, breads, cookies, custom cake orders and a blog").
2. Mutually exclusive payment requirements
   ("cash on pickup only" + "customers must be able to pay online by card").
3. Contradictory deadlines ("launch by 30 January" + "the site must be live by 15 March").

Each finding quotes both statements word for word. A finding is either
- "conflict": a genuine contradiction between two firm statements, or
- "review": a possible one (an approximate count only one page over, a statement hedged as a
  preference, a condition or a later option). Those are shown as unclear items for the person to
  check, never as a confirmed conclusion.

Not treated as contradictions: approximate counts with a small difference, unmentioned pages
(a "5-page site" naming three pages), alternatives ("cash or card"), minimums ("at least 3
pages"), milestones with their own dates ("designs by 10 January, launch by 30 January") and
anything inside an explicit exclusion or an injected instruction.
"""

import bisect
import re

from . import quality

_SENTENCE = quality.SENTENCE
_PART_SPLIT = re.compile(r"\s*(?:;|\bbut\b|\bwhile\b|\bwhereas\b|\balthough\b|\bhowever\b|\bthough\b)\s*", re.I)

HEDGE = re.compile(r"\b(maybe|perhaps|possibly|probably|or so|roughly|flexible|not sure|ish|tbd|tbc|to be decided|"
                   r"something like|give or take)\b", re.I)
CONDITION = re.compile(r"\b(if|unless|depending|depends|subject to|provided that|in case|in future|in the future|"
                       r"later|eventually|someday|one day|phase 2|phase two|next phase|might|could|would be nice|"
                       r"optional|optionally)\b", re.I)


def parts(request):
    """(start, end) spans of statements: sentences split at ';', 'but', 'while'..."""
    out = []
    for sentence in _SENTENCE.finditer(request):
        base, text, start = sentence.start(), sentence.group(0), 0
        for m in _PART_SPLIT.finditer(text):
            if m.start() > start:
                out.append((base + start, base + m.start()))
            start = m.end()
        out.append((base + start, base + len(text)))
    cleaned = []
    for s, e in out:
        while s < e and request[s] in " \t,":
            s += 1
        while e > s and request[e - 1] in " \t,.!?":
            e -= 1
        if e - s >= 3:
            cleaned.append((s, e))
    return cleaned


def _sentence_of(request, span):
    for m in _SENTENCE.finditer(request):
        if m.start() <= span[0] < m.end():
            return m.group(0)
    return request[span[0]:span[1]]


def _overlaps(span, spans):
    return any(span[0] < e and s < span[1] for s, e in spans)


def _uncertain(text):
    return bool(HEDGE.search(text) or CONDITION.search(text) or quality.PREFERENCE.search(text))


# ---------------------------------------------------------------- pages
_NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
              "ten": 10, "eleven": 11, "twelve": 12, "single": 1}
PAGE_COUNT = re.compile(
    r"\b(?P<q>around|about|approximately|approx\.?|roughly|nearly|up to|no more than|not more than|at most|"
    r"maximum of|max(?:imum)?|at least|minimum of|minimum|only|just|exactly)?\s*"
    r"(?P<n>\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|single)"
    r"(?:\s*-\s*|\s+)(?P<noun>pages?|pager)\b",
    re.I,
)
_LIST_TRIGGER = re.compile(
    r"\b(?:separate|individual|dedicated|distinct|own|extra|additional|different)?\s*pages?\s*"
    r"(?:for|on|about|covering|like|such as|including|:|-|–)\s*",
    re.I,
)
_SINGLE_PAGE_NAMED = re.compile(r"\b(?:a|an|the|one)\s+(?P<name>[A-Za-z][\w-]*(?:\s+(?:us|me))?)\s+page\b", re.I)
_LIST_SPLIT = re.compile(r"\s*(?:,|\band\b|&|\bplus\b)\s*", re.I)
_ALTERNATIVE = re.compile(r"\bor\b", re.I)
_NOT_A_PAGE = {"web", "website", "landing", "home-made", "single", "one", "separate", "simple", "new", "main", "each",
               "every", "few", "couple", "same", "other", "different", "own", "facebook", "instagram"}


def _count_kind(q):
    q = (q or "").lower()
    if q in ("around", "about", "approximately", "approx", "approx.", "roughly", "nearly"):
        return "approx"
    if q in ("up to", "no more than", "not more than", "at most", "maximum of", "max", "maximum"):
        return "max"
    if q in ("at least", "minimum of", "minimum"):
        return "min"
    return "exact"


def _list_items(text):
    """Page names in a list ("cakes, breads, cookies, custom cake orders and a blog")."""
    text = re.split(r"\b(?:because|so that|so|which|that|where|when|with|to)\b|[.;:!?()]", text, maxsplit=1)[0]
    items = []
    for raw in _LIST_SPLIT.split(text):
        item = re.sub(r"^(?:a|an|the|our|my|one|also)\s+", "", raw.strip(" .-–"), flags=re.I).strip()
        if not item or len(item.split()) > 4 or item.lower() in _NOT_A_PAGE:
            continue
        items.append(item.lower())
    return items


def page_requests(request, blocked):
    """[(span of the statement, [page names])] for statements that explicitly ask for separate pages."""
    found = []
    for s, e in parts(request):
        text = request[s:e]
        if _overlaps((s, e), blocked):
            continue
        names = []
        for m in _LIST_TRIGGER.finditer(text):
            tail = text[m.end():]
            if _ALTERNATIVE.search(re.split(r"[.;!?]", tail)[0]):
                names = None  # "a page for cakes or breads": alternatives, not a list of pages
                break
            names += _list_items(tail)
        if names is None:
            continue
        for m in _SINGLE_PAGE_NAMED.finditer(text):
            name = m.group("name").lower()
            if name not in _NOT_A_PAGE and not re.fullmatch(r"\d+|" + "|".join(_NUM_WORDS), name):
                names.append(name)
        unique = list(dict.fromkeys(names))
        if unique:
            found.append(((s, e), unique))
    return found


def page_counts(request, blocked):
    """[(span of the statement, count, kind)] for stated page counts ("around 3 pages", "a 5-page site")."""
    found = []
    for s, e in parts(request):
        text = request[s:e]
        if _overlaps((s, e), blocked):
            continue
        for m in PAGE_COUNT.finditer(text):
            n = m.group("n").lower()
            count = int(n) if n.isdigit() else _NUM_WORDS[n]
            found.append(((s, e), count, _count_kind(m.group("q")), m))
            break
    return found


def _page_findings(request, blocked):
    findings = []
    counts = page_counts(request, blocked)
    requests = page_requests(request, blocked)
    if not counts or not requests:
        return findings
    (cspan, count, kind, _), = counts[:1]
    listed = []
    lspans = []
    for span, names in requests:
        if span == cspan:
            continue  # the count's own enumeration ("a 5-page website: Home, About...") is handled below
        listed += [n for n in names if n not in listed]
        lspans.append(span)
    same_statement = [names for span, names in requests if span == cspan]
    if not lspans:
        if same_statement and kind in ("exact", "max") and len(same_statement[0]) > count:
            # One statement contradicts itself: report for review, not as a two-sided conflict.
            findings.append(_review("pages", "Page count and listed pages differ", request, [cspan],
                                    f"The request states {count} page{'s' if count != 1 else ''} but names "
                                    f"{len(same_statement[0])}."))
        return findings
    total = len(listed)
    count_text, list_texts = request[cspan[0]:cspan[1]], [request[s:e] for s, e in lspans]
    hedged = _uncertain(count_text) and kind != "approx" or any(_uncertain(t) for t in list_texts)
    if kind == "min":
        return findings
    over = total - count
    if over <= 0:
        return findings
    genuine = (kind in ("exact", "max") and over >= 1) or (kind == "approx" and over >= 2)
    words = f"{count} page{'s' if count != 1 else ''}"
    explanation = (f"The request {'aims for about' if kind == 'approx' else 'limits the site to' if kind == 'max' else 'states'} "
                   f"{words}, but also asks for {total} separate pages.")
    question = (f"Should the site have about {words}, or separate pages for all {total} items you listed?"
                if kind == "approx" else
                f"Should the site have {words}, or separate pages for all {total} items you listed?")
    if genuine and not hedged:
        findings.append(_conflict("pages", "Page count conflicts with requested pages", request,
                                  [cspan, lspans[0]], explanation, question))
    else:
        findings.append(_review("pages", "Possible page count mismatch", request, [cspan, lspans[0]], explanation))
    return findings


# ---------------------------------------------------------------- payments
PAY_TOPIC = re.compile(r"\b(pay|pays|paid|paying|payment|payments|checkout|check out)\b", re.I)
METHODS = {
    "cash": re.compile(r"\b(cash|cod|pay (?:at|on|in) (?:the )?(?:pickup|pick-up|collection|delivery|counter|shop|"
                       r"store|door))\b", re.I),
    "card": re.compile(r"\b(cards?|credit card|debit card|visa|mastercard)\b", re.I),
    "upi": re.compile(r"\b(upi|gpay|google pay|phonepe|paytm|bhim)\b", re.I),
    "online": re.compile(r"\b(online|payment gateway|gateway|razorpay|stripe|paypal|net ?banking|on the website|"
                         r"through the website|via the website)\b", re.I),
    "bank": re.compile(r"\b(bank transfer|neft|imps|rtgs|wire transfer)\b", re.I),
    "cheque": re.compile(r"\b(cheques?|checks?)\b(?! out)", re.I),
}
ONLINE_METHODS = {"online", "upi"}
RESTRICTIVE = re.compile(r"\b(only|just|exclusively|solely|nothing but|nothing other than|no other)\b", re.I)
REFUSAL = re.compile(r"\b(no|not|don'?t|do not|doesn'?t|does not|won'?t|will not|never|without|cannot|can'?t)\b", re.I)
REQUIRED = re.compile(r"\b(must|should|need|needs|needed|want|wants|require|required|requires|has to|have to|"
                      r"able to|will|can|accept|accepts|allow|allows|let|add|offer|support|integrate|enable)\b", re.I)


def _methods(text):
    return {name for name, pattern in METHODS.items() if pattern.search(text)}


def payment_statements(request, blocked):
    """[(span, kind, methods)] where kind is only (allowed set), exclude (refused set) or require."""
    out = []
    for s, e in parts(request):
        text = request[s:e]
        if _overlaps((s, e), blocked):
            continue
        if not PAY_TOPIC.search(text) and not METHODS["cash"].search(text):
            continue
        methods = _methods(text)
        if not methods:
            continue
        if RESTRICTIVE.search(text) and not REFUSAL.search(text):
            out.append(((s, e), "only", methods))
        elif REFUSAL.search(text):
            out.append(((s, e), "exclude", methods))
        elif REQUIRED.search(text) or re.search(r"\b(by|via|through|with|using)\b", text, re.I):
            out.append(((s, e), "require", methods))
    return out


def _payment_findings(request, blocked):
    findings = []
    statements = payment_statements(request, blocked)
    restrictions = [st for st in statements if st[1] in ("only", "exclude")]
    requirements = [st for st in statements if st[1] == "require"]
    for rspan, rkind, rmethods in restrictions:
        for qspan, _, qmethods in requirements:
            if qspan == rspan:
                continue
            q_text = request[qspan[0]:qspan[1]]
            if _ALTERNATIVE.search(q_text) and rkind == "only" and qmethods & rmethods:
                continue  # "cash or card": one acceptable option is allowed
            if rkind == "only":
                clash = qmethods - rmethods
                if "card" in clash and "online" not in qmethods and "cash" in rmethods and \
                        re.search(r"\b(in store|at the counter|on pickup|at pickup|in person)\b", q_text, re.I):
                    clash = clash - {"card"}  # card at the counter is not online payment
            else:
                clash = qmethods & rmethods
                if "online" in rmethods:
                    clash |= qmethods & ONLINE_METHODS
            if not clash:
                continue
            r_text = request[rspan[0]:rspan[1]]
            explanation = (f"One statement {'allows only' if rkind == 'only' else 'rules out'} "
                           f"{', '.join(sorted(rmethods))} payment, but another requires {', '.join(sorted(clash))}.")
            question = "Which payment methods should customers be able to use?"
            if _uncertain(q_text) or _uncertain(r_text):
                findings.append(_review("payment", "Possible payment method conflict", request, [rspan, qspan],
                                        explanation))
            else:
                findings.append(_conflict("payment", "Payment methods contradict each other", request,
                                          [rspan, qspan], explanation, question))
            return findings  # one payment finding is enough: the question covers every method
    return findings


# ---------------------------------------------------------------- dates
_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
           "november", "december"]
_MONTH_RE = (r"(?P<mon>january|february|march|april|may|june|july|august|september|october|november|december|"
             r"jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)\.?")
DATE_PATTERNS = [
    re.compile(r"\b(?P<day>\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MONTH_RE + r"(?:,?\s+(?P<year>20\d\d))?\b", re.I),
    re.compile(r"\b" + _MONTH_RE + r"\s+(?P<day>\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(?P<year>20\d\d))?\b", re.I),
    re.compile(r"\b(?P<day>\d{1,2})[/.-](?P<monnum>\d{1,2})(?:[/.-](?P<year>\d{2,4}))?\b"),
    re.compile(r"\bend of (?:the month of )?" + _MONTH_RE + r"(?:\s+(?P<year>20\d\d))?\b", re.I),
]
DURATION = re.compile(r"\b(?:within|in|inside of|in the next)\s+(?P<n>\d+|one|two|three|four|five|six|seven|eight|nine|"
                      r"ten|eleven|twelve|a|an)\s+(?P<unit>days?|weeks?|months?)\b", re.I)
DEADLINE_CUE = re.compile(r"\b(by|before|deadline|due|launch|launched|launching|live|ready|deliver|delivered|delivery|"
                          r"complete|completed|finish|finished|done|need(?:ed)? (?:it )?(?:by|before|within|in)|go live|"
                          r"within|until|no later than)\b", re.I)
MILESTONE = re.compile(r"\b(phase|milestone|draft|drafts|design|designs|mock-?ups?|wireframes?|prototype|beta|preview|"
                       r"first version|demo|review|sample|samples|content|photos|meeting|kick-?off|start|starting|"
                       r"begin|begins|stage|part|logo|copy|feedback|payment|deposit|invoice)\b", re.I)


def _month_index(name):
    name = name.lower().rstrip(".")
    for i, month in enumerate(_MONTHS, start=1):
        if month.startswith(name[:3]):
            return i
    return None


def parse_date(text):
    """(day, month, year or None, span) of the first explicit calendar date in `text`, else None."""
    for i, pattern in enumerate(DATE_PATTERNS):
        m = pattern.search(text)
        if not m:
            continue
        if i == 2:
            day, month = int(m.group("day")), int(m.group("monnum"))
            if not (1 <= month <= 12 and 1 <= day <= 31):
                continue
        elif i == 3:
            day, month = 31, _month_index(m.group("mon"))  # end of the month
        else:
            day, month = int(m.group("day")), _month_index(m.group("mon"))
            if not 1 <= day <= 31:
                continue
        year = m.group("year")
        year = int(year) + (2000 if year and len(year) == 2 else 0) if year else None
        return day, month, year, m.span()
    return None


def parse_duration(text):
    m = DURATION.search(text)
    if not m:
        return None
    n = m.group("n").lower()
    value = int(n) if n.isdigit() else {**_NUM_WORDS, "a": 1, "an": 1}[n]
    unit = m.group("unit").lower().rstrip("s")
    return value * {"day": 1, "week": 7, "month": 30}[unit], m.span()


def deadline_statements(request, blocked):
    """[(span, ("date", day, month, year) or ("days", n), firm)] for whole-project deadlines."""
    out = []
    sentences = [(m.start(), m.end(), m.group(0)) for m in _SENTENCE.finditer(request)]
    starts = [a for a, _, _ in sentences]

    def sentence_text(span):
        i = bisect.bisect_right(starts, span[0]) - 1
        return sentences[i][2] if 0 <= i < len(sentences) else request[span[0]:span[1]]

    for s, e in parts(request):
        text = request[s:e]
        if _overlaps((s, e), blocked) or not DEADLINE_CUE.search(text):
            continue
        if MILESTONE.search(text):
            continue  # a milestone or a different event has its own date
        date = parse_date(text)
        if date:
            out.append(((s, e), ("date", date[0], date[1], date[2]), not _uncertain(sentence_text((s, e)))))
            continue
        duration = parse_duration(text)
        if duration:
            out.append(((s, e), ("days", duration[0]), not _uncertain(sentence_text((s, e)))))
    return out


def _same_deadline(a, b):
    if a[0] != b[0]:
        return None  # a date and a duration cannot be compared without today's date
    if a[0] == "days":
        return a[1] == b[1]
    if a[3] and b[3] and a[3] != b[3]:
        return False
    return a[1:3] == b[1:3]


MAX_STATEMENTS = 30  # a real request has a handful; this bounds the pairwise check on unusual input


def _sentence_ids(request, spans):
    starts = [m.start() for m in _SENTENCE.finditer(request)]
    return [bisect.bisect_right(starts, s[0]) for s in spans]


def _date_findings(request, blocked):
    statements = deadline_statements(request, blocked)[:MAX_STATEMENTS]
    sentence = _sentence_ids(request, [st[0] for st in statements])
    for i, (span_a, value_a, firm_a) in enumerate(statements):
        for j, (span_b, value_b, firm_b) in enumerate(statements[i + 1:], start=i + 1):
            if sentence[i] == sentence[j] and value_a[0] != value_b[0]:
                continue
            same = _same_deadline(value_a, value_b)
            if same is None or same:
                continue
            explanation = "The request gives two different deadlines for the project."
            if firm_a and firm_b:
                return [_conflict("timeline", "Deadlines contradict each other", request, [span_a, span_b],
                                  explanation, "Which date is the real deadline for the project?")]
            return [_review("timeline", "Possible deadline conflict", request, [span_a, span_b], explanation)]
    return []


# ---------------------------------------------------------------- output
def _quote(request, span):
    return request[span[0]:span[1]].strip()


def _conflict(category, title, request, spans, explanation, question):
    return {"kind": "conflict", "category": category, "title": title, "explanation": explanation,
            "evidence": [_quote(request, s) for s in spans], "question": question}


def _review(category, title, request, spans, explanation):
    return {"kind": "review", "category": category, "title": title, "explanation": explanation,
            "evidence": [_quote(request, s) for s in spans]}


def _clip_to_sentence(request, span):
    for m in _SENTENCE.finditer(request):
        if m.start() <= span[0] < m.end():
            return span[0], min(span[1], m.end())
    return span


def detect(request, exclusions=(), injected=()):
    """All rule-based findings for a request.

    exclusions: spans of explicit exclusions ("we don't need a blog"): pages and deadlines there are
    ignored, while payment refusals there are read as restrictions. injected: spans of text that tries
    to instruct the AI; ignored by every rule.
    """
    injected = list(injected)
    blocked = injected + [_clip_to_sentence(request, s) for s in exclusions]
    findings = (_page_findings(request, blocked) + _payment_findings(request, injected)
                + _date_findings(request, blocked))
    out = []
    for f in findings:
        f["evidence"] = [q for q in dict.fromkeys(f["evidence"]) if q and q in request]
        if f["kind"] == "conflict" and len(f["evidence"]) < 2:
            f["kind"] = "review"
        if f["evidence"]:
            out.append(f)
    return out
