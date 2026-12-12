"""Monetary amounts in client text: parsing and comparison (no AI call).

Used by quality.py (does a title's amount match its quote?), coverage.py (is there a stated budget?)
and recovery.py (is the budget explicit enough to confirm?).

An amount keeps its meaning:
- currency: INR, USD, EUR, GBP, AED, SGD, AUD, CAD, or None when the text names none;
- value: low and high in whole currency units ("₹60k" = 60000, "1.5 lakh" = 150000);
- kind: exact, range, max ("up to", "under"), min ("at least") or approx ("around").

Equivalent formats compare equal ("₹60,000" = "60000 INR" = "₹60k" = "60 thousand rupees" =
"Rs. 60,000"), Indian and Western digit grouping are both read ("1,50,000" = "150,000"), and
different currencies are never equal. Numbers that are not money (dates, page counts, quantities,
phone numbers, years) are not read as amounts: a number with no currency counts only when a
budget word is near it and it has a unit (k, lakh...) or is at least 1000.
"""

import re
from dataclasses import dataclass

CURRENCY_WORDS = [
    (r"₹|\brs\.?|\binr\b|\brupees?\b|\brupaye\b", "INR"),
    (r"\bus\$|\busd\b|\bus dollars?\b", "USD"),
    (r"\bsgd\b|\bs\$|\bsingapore dollars?\b", "SGD"),
    (r"\baud\b|\ba\$|\baustralian dollars?\b", "AUD"),
    (r"\bcad\b|\bc\$|\bcanadian dollars?\b", "CAD"),
    (r"\$|\bdollars?\b", "USD"),
    (r"€|\beur\b|\beuros?\b", "EUR"),
    (r"£|\bgbp\b|\bpounds?(?: sterling)?\b", "GBP"),
    (r"\baed\b|\bdirhams?\b", "AED"),
]
_CURRENCY = "|".join(f"(?:{p})" for p, _ in CURRENCY_WORDS)

MULTIPLIERS = {"k": 1_000, "thousand": 1_000, "lakh": 100_000, "lakhs": 100_000, "lac": 100_000, "lacs": 100_000,
               "l": 100_000, "crore": 10_000_000, "crores": 10_000_000, "cr": 10_000_000, "million": 1_000_000,
               "mn": 1_000_000, "m": 1_000_000, "hundred": 100}
_MULT = r"(?:k|thousand|lakhs?|lacs?|crores?|cr|million|mn|hundred|l(?=\b)|m(?=\b))"

_UNITS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
          "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
          "seventeen": 17, "eighteen": 18, "nineteen": 19, "a": 1, "an": 1}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
_WORD_NUM = (r"(?:(?:" + "|".join(_TENS) + r")(?:[- ](?:" + "|".join(k for k in _UNITS if len(k) > 2) + r"))?|"
             + "|".join(k for k in _UNITS if len(k) > 2) + r")")
_DIGITS = r"\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?"
# A number: digits, or number words, optionally followed by a multiplier word.
_NUM = (r"(?P<{n}>(?:" + _DIGITS + r")|(?:" + _WORD_NUM + r"(?=\s+(?:" + _MULT + r")\b)))"
        r"(?:\s*(?P<{m}>" + _MULT + r")\b)?")

_LOW = _NUM.replace("{n}", "n1").replace("{m}", "m1")
_HIGH = _NUM.replace("{n}", "n2").replace("{m}", "m2")
_AMOUNT = re.compile(
    r"(?P<pre>" + _CURRENCY + r")?\s?" + _LOW +
    r"(?:\s*(?P<post1>" + _CURRENCY + r"))?"
    r"(?:\s*(?:-|–|—|to|and)\s*(?P<pre2>" + _CURRENCY + r")?\s?" + _HIGH + r"(?:\s*(?P<post2>" + _CURRENCY + r"))?)?",
    re.I,
)
_BETWEEN = re.compile(r"\bbetween\s*$", re.I)

MAX_CUE = re.compile(r"\b(up to|upto|max(?:imum)?|no more than|not more than|not exceeding|under|below|within|"
                     r"at most|less than|capped at|cap of|limit(?:ed)? (?:of|to)|ceiling of)\s*$", re.I)
MIN_CUE = re.compile(r"\b(at least|minimum(?: of)?|min|starting (?:at|from)|from|more than|over|above)\s*$", re.I)
APPROX_CUE = re.compile(r"(\b(around|about|approx(?:imately)?\.?|roughly|nearly|close to|ballpark|somewhere near)|~)\s*$",
                        re.I)
MAX_AFTER = re.compile(r"^\s*(max(?:imum)?|tops|at most|or less|or below|or under)\b", re.I)
MIN_AFTER = re.compile(r"^\s*(minimum|or more|or above|plus|\+)", re.I)
APPROX_AFTER = re.compile(r"^\s*(-?ish|or so|approx(?:imately)?)\b", re.I)

BUDGET_CUE = re.compile(r"\b(budget|budgets|cost|costs|costing|price|priced|pricing|spend|spending|afford|pay you|fee|fees|"
                        r"quote|quotation|investment|invest|charge|rate|amount)\b", re.I)
# Words right after a number that make it something other than money.
_NOT_MONEY_AFTER = re.compile(
    r"^\s*(?:-|\s)?(?:pages?|sections?|screens?|products?|items?|users?|people|visitors|customers|staff|employees|"
    r"days?|weeks?|months?|years?|hours?|hrs?|minutes?|mins?|am|pm|o'?clock|st|nd|rd|th|percent|%|"
    r"photos?|images?|pictures?|videos?|posts?|logos?|options?|concepts?|languages?|locations?|branches?|"
    r"rounds?|revisions?|sq|square|km|kg|gb|mb|stars?|followers|members|orders|copies|units|pieces|categories|"
    r"(?:january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|"
    r"jun|jul|aug|sep|sept|oct|nov|dec)\b)",
    re.I,
)
_MONTH_BEFORE = re.compile(r"\b(january|february|march|april|may|june|july|august|september|october|november|december|"
                           r"jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)\.?\s*$", re.I)


@dataclass(frozen=True)
class Amount:
    currency: object  # "INR", "USD"... or None when the text names no currency
    low: float
    high: float
    kind: str  # exact | range | max | min | approx
    start: int
    end: int
    text: str
    unit: bool  # a currency or multiplier made it clearly money


def _currency_code(token):
    if not token:
        return None
    for pattern, code in CURRENCY_WORDS:
        if re.fullmatch(pattern, token.strip(), re.I):
            return code
    return None


def _number(digits, mult):
    if digits is None:
        return None
    text = digits.strip().lower()
    if re.match(r"\d", text):
        value = float(text.replace(",", ""))
    else:
        parts = re.split(r"[- ]", text)
        value = float(sum(_TENS.get(p, _UNITS.get(p, 0)) for p in parts))
    if mult:
        value *= MULTIPLIERS[mult.lower()]
    return value


def parse_amounts(text, budget_context=None):
    """Every monetary amount in `text`, in order.

    budget_context: True/False forces whether bare numbers may be money; None decides from the text
    (a budget word anywhere in it).
    """
    text = text or ""
    if budget_context is None:
        budget_context = bool(BUDGET_CUE.search(text))
    if len(text) > 20000:
        text = text[:20000]  # requests are capped at 5,000 characters; this only guards misuse
    found = []
    for m in _AMOUNT.finditer(text):
        if not m.group("n1"):
            continue
        start = m.start("pre") if m.group("pre") else m.start("n1")
        if start > 0 and re.match(r"[\w/.:]", text[start - 1]) and not m.group("pre"):
            continue  # inside a word, a date like 15/03 or a time like 10:30
        currency = _currency_code(m.group("pre")) or _currency_code(m.group("post1")) or \
            _currency_code(m.group("pre2")) or _currency_code(m.group("post2"))
        m1, m2 = m.group("m1"), m.group("m2")
        if m1 and m1.lower() in ("l", "m") and not currency:
            continue  # "5 m" or "2 l" is too ambiguous without a currency
        has_unit = bool(currency or m1 or m2)
        after = text[m.end():m.end() + 40]
        before = text[max(0, start - 40):start]  # cues are short: never rescan the whole text
        raw_digits = m.group("n1")
        if not currency:
            if _NOT_MONEY_AFTER.match(after) or _MONTH_BEFORE.search(before):
                continue
            if re.fullmatch(r"\d{5,}", raw_digits) and not budget_context and not (m1 or m2):
                continue
        low = _number(raw_digits, m1)
        high = _number(m.group("n2"), m2) if m.group("n2") else None
        if high is not None:
            if m.group("n2") and not m1 and m2 and low < high / MULTIPLIERS[m2.lower()] * 10:
                low *= MULTIPLIERS[m2.lower()]  # "40-60k" = 40k to 60k
            if not re.search(r"(-|–|—|to)", text[m.end("n1") if not m1 else m.end("m1"):m.start("n2")]) and \
                    not _BETWEEN.search(before):
                # "and" joins a range only after "between"; otherwise keep the first amount alone
                high = None
        if not has_unit and not currency:
            plausible = budget_context and (low >= 1000 or (high or 0) >= 1000)
            if not plausible:
                continue
            if re.fullmatch(r"(19|20)\d\d", raw_digits) and high is None:
                continue  # a year
        if not currency and not (m1 or m2) and re.search(r"\d[\d -]{8,}\d", text[max(0, start - 12):m.end() + 12]):
            continue  # a phone number ("98765 43210")
        if high is not None and high < low:
            low, high = high, low
        end = m.end() if high is not None else (m.end("post1") if m.group("post1") else
                                                (m.end("m1") if m1 else m.end("n1")))
        kind = "range" if high is not None else "exact"
        if kind == "exact":
            head, tail = text[max(0, start - 40):start], text[end:end + 40]
            if MAX_CUE.search(head) or MAX_AFTER.match(tail):
                kind = "max"
            elif MIN_CUE.search(head) or MIN_AFTER.match(tail):
                kind = "min"
            elif APPROX_CUE.search(head) or APPROX_AFTER.match(tail):
                kind = "approx"
        found.append(Amount(currency, low, high if high is not None else low, kind, start, end,
                            text[start:end].strip(), has_unit))
    return found


def same_amount(a, b):
    """True if a and b state the same money: same value(s) and kind, and no currency clash.

    A missing currency on one side is not a clash ("Budget of 60,000" vs "₹60,000"); two different
    currencies always are. exact and approx compare as the same kind ("₹50,000" vs "around ₹50,000"),
    but max, min and ranges must match.
    """
    if a.currency and b.currency and a.currency != b.currency:
        return False
    if abs(a.low - b.low) > 0.005 or abs(a.high - b.high) > 0.005:
        return False
    loose = {"exact", "approx"}
    return a.kind == b.kind or (a.kind in loose and b.kind in loose)


def money_mismatch(claim, quotes):
    """True if `claim` states an amount that the quotes do not state (value, currency or limit)."""
    claimed = parse_amounts(claim, budget_context=True)
    if not claimed:
        return False
    quoted = [a for q in quotes for a in parse_amounts(q, budget_context=True)]
    if not quoted:
        return True
    return not all(any(same_amount(c, q) for q in quoted) for c in claimed)


def money_spans(text):
    return [(a.start, a.end) for a in parse_amounts(text, budget_context=True)]


def without_money(text):
    """Text with its amounts blanked out, so their digits are not compared as quantities."""
    chars = list(text or "")
    for s, e in money_spans(text):
        for i in range(s, e):
            chars[i] = " "
    return "".join(chars)


def budget_amounts(text):
    """Amounts that are budgets: clearly money (currency or unit) or a bare amount next to a budget word."""
    cue = bool(BUDGET_CUE.search(text or ""))
    return [a for a in parse_amounts(text, budget_context=cue) if a.unit or cue]


def budget_title(amount):
    """A title that keeps the amount's meaning: "Budget up to $800", "Budget between ₹40,000 and ₹60,000"."""
    prefix = {"max": "Budget up to ", "min": "Budget of at least ", "range": "Budget between ",
              "approx": "Budget of about "}.get(amount.kind, "Budget of ")
    return prefix + amount.text


class _BudgetPattern:
    """Drop-in for a compiled regex: .search(text) is truthy when the text states a budget amount."""

    def search(self, text):
        amounts = budget_amounts(text)
        return bool(amounts and (BUDGET_CUE.search(text) or any(a.currency for a in amounts)))


BUDGET_PATTERN = _BudgetPattern()
