"""Lightweight requirement coverage check (no AI call).

After the AI's items are validated, the original request is scanned for meaningful statements
that no item quotes: budgets, deadlines, explicit exclusions, client responsibilities, completion
criteria, quantities, colours, preferences and subjective wishes. Each statement found that no
item covers becomes a candidate item whose evidence is the exact statement from the request, so
it goes through the same validation as the AI's items (quote check, vague wording, support).

Only these signal patterns are used, so nothing is invented: every added item quotes the client
word for word and carries a review note saying BriefReady added it.
"""

import re

from . import money, quality, recovery

ADDED_REVIEW = "Added by BriefReady: the AI did not list this statement. Check the wording."
MAX_ADDED = 8

_SENTENCE = quality.SENTENCE
# Parts of a sentence that can hold separate statements (commas are kept: they often join a list).
_PART_SPLIT = re.compile(r"\s*(?:;|\bbut\b|\bwhile\b|\bwhereas\b|\balthough\b|\bhowever\b)\s*", re.I)

_UNIT = r"(?:k|lakhs?|lacs?|thousand|crores?)"
AMOUNT = re.compile(
    r"(?:₹|\brs\.?|\binr\b|\$|€|£|\busd\b)\s?\d[\d,]*(?:\.\d+)?(?:\s*" + _UNIT + r")?\b"
    r"|\b\d[\d,]*(?:\.\d+)?\s*" + _UNIT + r"?\s*(?:rupees|dollars|euros|pounds|inr)\b",
    re.I,
)
BARE_AMOUNT = re.compile(r"\b\d[\d,]*(?:\.\d+)?\s*" + _UNIT + r"?\b", re.I)
BUDGET_WORD = re.compile(r"\b(budget|cost|costs|price|spend|afford)\b", re.I)

_MONTH = (r"(?:january|february|march|april|may|june|july|august|september|october|november|december|"
          r"jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)")
_NUM_WORD = r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty)"
DATE = re.compile(
    r"\b(?:\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MONTH + r"\b|" + _MONTH + r"\s+\d{1,2}(?:st|nd|rd|th)?\b|"
    r"(?:\d+|" + _NUM_WORD + r"|a|an)\s+(?:days?|weeks?|months?)\b|next (?:week|month|year)\b|"
    r"end of (?:the )?(?:week|month|year|" + _MONTH + r")\b|\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?\b|"
    r"(?:by|before|until|in|from|after|than)\s+" + _MONTH + r"\b|" r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b)",
    re.I,
)
TIME_CUE = re.compile(r"\b(by|before|within|until|deadline|launch|launched|ready|live|deliver|delivered|delivery|"
                      r"complete|completed|finished|done|due|in|start|starts|opening|opens|needed|need|needs|later|than)\b", re.I)
VAGUE_TIME = re.compile(r"\b(asap|as soon as possible|urgently|at the earliest|right away)\b", re.I)

# Statements of exclusion: stricter than quality's matcher ("never", "skip" are left out).
EXCLUSION = re.compile(
    r"\b(?:no need for|no|(?:don'?t|do not|doesn'?t|does not) (?:need|want|include|require)|"
    r"won'?t need|will not need|without|exclude|excluding|leave out)\b\s+(?P<what>[^.;!?\n]{3,90})",
    re.I,
)
EXCLUSION_AFTER = re.compile(r"(?P<what>(?:[\w'-]+[ ,]+){1,6})(?:is|are)\s+not\s+(?:needed|required|necessary)\b", re.I)
NOT_AN_EXCLUSION = re.compile(r"^\W*(idea|clue|sure|rush|hurry|problem|worries|doubt|matter|more|less|later|longer|"
                              r"fewer|earlier|than|other|one|need|longer|time|way|reason|deadline pressure)\b", re.I)

RESPONSIBILITY = re.compile(
    r"\b(?:i|we)(?:'ll|\s+will|\s+shall|\s+can|\s+would)\s+(?:also\s+)?(?:be\s+)?(?P<verb>provide|supply|send|give|"
    r"share|upload|write|take|handle|arrange|bring|prepare|create|deliver)\b(?P<what>[^.;!?\n]{0,90})"
    r"|\b(?:i|we)\s+already\s+(?P<verb2>have|own)\b(?P<what2>[^.;!?\n]{0,90})",
    re.I,
)
ACCEPTANCE = re.compile(
    r"\b(considered (?:complete|completed|done|finished)|(?:will be|is|be) (?:complete|completed|done|finished|"
    r"accepted|approved) (?:when|once|after|if)|sign[- ]?off|acceptance criteria|approve (?:it|the work) (?:when|once|after))\b",
    re.I,
)
_QUANTITY_NOUNS = {
    "pages": "pages", "page": "pages", "sections": "pages", "section": "pages", "screens": "pages", "screen": "pages",
    "concepts": "design", "concept": "design", "options": "design", "option": "design", "designs": "design",
    "logos": "design", "variations": "design", "variants": "design", "banners": "design", "flyers": "design",
    "templates": "design", "mockups": "design",
    "revisions": "other", "revision": "other", "rounds": "other",
    "photos": "content", "photographs": "content", "images": "content", "pictures": "content", "videos": "content",
    "posts": "content", "products": "content", "items": "content", "services": "content", "courses": "content",
    "categories": "content", "flavours": "content", "flavors": "content", "dishes": "content", "articles": "content",
    "languages": "features", "locations": "other", "branches": "other", "users": "features",
}
QUANTITY = re.compile(
    r"\b(?P<n>\d+|" + _NUM_WORD + r")(?:-|\s+)(?P<mid>(?:[a-z][\w-]*\s+){0,2}?)(?P<noun>" + "|".join(_QUANTITY_NOUNS)
    + r")\b",
    re.I,
)
_NOT_MIDDLE = {"of", "the", "our", "my", "your", "a", "an", "to", "or", "and", "in", "for", "with", "more", "less"}
# Subjective words that clearly describe looks, even next to "website" or "logo".
AESTHETIC = {"modern", "attractive", "beautiful", "elegant", "sleek", "stylish", "luxurious", "luxury", "classy",
             "premium", "trendy", "stunning", "gorgeous", "sophisticated", "vibrant", "eye-catching", "catchy",
             "pretty", "fancy", "good-looking", "appealing"}
# Words about the look and feel itself: needed for ambiguous words ("natural", "simple", "warm").
STRONG_STYLE_CUE = re.compile(r"\b(look|looks|looking|feel|feels|feeling|style|styled|vibe|aesthetic|theme|appearance|"
                              r"tone|mood|design|designs|branding|brand identity|brand should|colou?rs?)\b", re.I)
STYLE_CUE = re.compile(r"\b(look|looks|feel|feels|feeling|style|styled|design|vibe|aesthetic|theme|appearance|brand|"
                       r"branding|logo|website|site|app|packaging|colou?rs?|tone|mood|should be|want it|needs to be|"
                       r"must be)\b", re.I)
_COLOUR_WORDS = r"(?:" + "|".join(sorted(quality.COLOUR_NAMES)) + r"|light|dark|soft|muted|bright|deep|pale)"
COLOURS = re.compile(r"\b" + _COLOUR_WORDS + r"(?:(?:\s*,\s*|\s+and\s+|\s+or\s+|\s+)" + _COLOUR_WORDS + r")*\b", re.I)


COLOUR_CUE = re.compile(r"\b(colou?rs?|palette|background|theme|tones?|shades?|scheme|font|text colou?r)\b", re.I)


def _overlaps(span, spans):
    return any(span[0] < e and s < span[1] for s, e in spans)


def _parts(request):
    """(start, end) spans of statement parts: sentences, split at ';' and 'but'."""
    out = []
    for sentence in _SENTENCE.finditer(request):
        base = sentence.start()
        text = sentence.group(0)
        start = 0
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


def _subclause(request, part, span):
    """The part of a statement around `span`, cut at ", " or " and " when both sides are full clauses
    ("My budget is ₹15,000 and the site must be live by 20 January" -> "My budget is ₹15,000")."""
    s, e = part
    for m in re.finditer(r",\s+|\s+and\s+", request[s:e]):
        cut_start, cut_end = s + m.start(), s + m.end()
        left, right = request[s:cut_start], request[cut_end:e]
        if len(quality.words(left)) < 3 or len(quality.words(right)) < 3:
            continue
        if cut_end <= span[0]:
            s = cut_end
        elif cut_start >= span[1]:
            e = cut_start
            break
    return (s, e)


def _clip(text, limit=70):
    text = " ".join(text.split()).strip(" ,.;:")
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0] + "…"


def _cap(text):
    return text[:1].upper() + text[1:]


def _category_for(text, kind):
    low = text.lower()
    if quality.PAYMENT_TOPIC.search(low):
        return "payment"
    if re.search(r"\b(domain|hosting|host|server|email accounts?)\b", low):
        return "technical"
    if re.search(r"\b(photos?|photographs?|images?|pictures?|text|copy|content|videos?|logo files?|menu)\b", low):
        return "content"
    if DATE.search(low) or VAGUE_TIME.search(low) or re.search(r"\b(before|until|deadline|launch|opening|sale|festival|"
                                                               r"event|wedding|season)\b", low):
        return "timeline"
    if quality.CONCRETE_DESIGN.search(low) or STYLE_CUE.search(low):
        return "design"
    return "features" if kind != "other" else "other"


def find_uncovered(request, candidates, conflicts, skip_spans):
    """Raw requirement dicts (AI format) for meaningful statements no item covers."""
    covered = []
    for item in list(candidates) + list(conflicts):
        for q in item.get("evidence", []):
            start = request.find(q)
            while start != -1:
                covered.append((start, start + len(q)))
                start = request.find(q, start + 1)
    kind = quality.project_kind(quality.without_exclusions(request))
    added_cats = set()
    has = lambda cat: cat in added_cats or any(c["status"] != "missing" and c["category"] == cat and not c.get("excluded")
                                               for c in candidates)
    titles = " ".join(c["title"].lower() for c in candidates)
    added, used = [], set()

    def add(kind_of, span, part, status, category, title, detail, extra=None):
        if kind_of in ("budget", "timeline", "exclusion"):
            part = _subclause(request, part, span)
            detail = _clip(request[part[0]:part[1]], 200)
            if title == "__subclause__":
                title = _cap(_clip(request[part[0]:part[1]], 60))
        if len(added) >= MAX_ADDED or (kind_of, part) in used or (kind_of != "exclusion" and kind_of in added_cats
                                                                     and kind_of in ("budget", "timeline")):
            return
        if _overlaps(span, covered) or _overlaps(part, skip_spans):
            return
        quote = request[part[0]:part[1]]
        used.add((kind_of, part))
        added_cats.add(kind_of)
        covered.append(span)
        added.append({"id": f"auto-{len(added) + 1}", "status": status, "category": category, "title": title,
                      "detail": detail, "evidence": [quote], "coverage": kind_of, **(extra or {})})

    for part in _parts(request):
        s0, text = part[0], request[part[0]:part[1]]
        statement = _clip(text, 200)
        # Explicit exclusions ("We do not need login, online payments or booking functionality").
        matches, pos = [], 0
        while True:  # one statement can hold several exclusions ("No payments and we don't need a blog")
            m = EXCLUSION.search(text, pos)
            if not m:
                break
            matches.append(m)
            pos = m.start("what")
        for m in matches + list(EXCLUSION_AFTER.finditer(text)):
            what = m.group("what")
            before = text[:m.start()].lower()
            if NOT_AN_EXCLUSION.match(what) or re.search(r"\b(yet|currently|at the moment|right now)\b", what, re.I):
                continue
            if m.group(0).lower().startswith("no") and re.search(
                    r"\b(have|has|had|got|there is|there's|there are|with|of|is|are|was)\s*$", before):
                continue  # "we have no logo" is a fact, not an exclusion
            what = re.split(r"\b(?:because|as|since|so)\b|,?\s+(?:and|but)\s+(?:we|i|you)\b|,?\s+and\s+no\b", what)[0]
            phrase = _clip(re.sub(r"^(?:a|an|the|any)\s+", "", what.strip(), flags=re.I))
            if not quality.content_stems(phrase):
                continue
            span = (s0 + m.start("what"), s0 + m.start("what") + len(what))
            add("exclusion", span, part, "confirmed", _category_for(phrase, kind) if quality.PAYMENT_TOPIC.search(phrase)
                else "features" if kind != "other" else "other", f"Not required: {phrase}",
                f"The client said this is not needed: {phrase}.", {"excluded": True})
        # Budget amounts ("Budget of ₹15,000", "I can spend 20k").
        # Amounts are read by money.py: "₹60,000", "60k", "1.5 lakh rupees", "between 40k and 60k";
        # dates, page counts and quantities are not amounts.
        amounts = [a for a in money.budget_amounts(text) if BUDGET_WORD.search(text) or a.currency]
        if amounts and not has("budget"):
            a = amounts[0]
            doubt = recovery.amount_doubt(request, [text])
            add("budget", (s0 + a.start, s0 + a.end), part, "unclear" if doubt else "confirmed", "budget",
                money.budget_title(a), statement, {"reason": doubt} if doubt else None)
        elif BUDGET_WORD.search(text) and not has("budget") and re.search(r"\bbudget\b", text, re.I):
            m2 = re.search(r"\bbudget\b", text, re.I)
            add("budget", (s0 + m2.start(), s0 + m2.end()), part, "confirmed", "budget",
                "Budget as stated", statement)
        # Deadlines and dates.
        m = DATE.search(text)
        if m and TIME_CUE.search(text) and not has("timeline") and not AMOUNT.search(m.group(0)):
            add("timeline", (s0 + m.start(), s0 + m.end()), part, "confirmed", "timeline",
                "__subclause__", statement)
        else:
            m = VAGUE_TIME.search(text)
            if m and not has("timeline"):
                add("timeline", (s0 + m.start(), s0 + m.end()), part, "confirmed", "timeline",
                    f"Timing “{m.group(0)}”", statement)
        # Client responsibilities ("I will provide all photographs and text").
        m = RESPONSIBILITY.search(text)
        if m:
            verb = (m.group("verb") or m.group("verb2")).lower()
            what = _clip(m.group("what") if m.group("verb") else m.group("what2"), 60)
            if quality.content_stems(what):
                title = f"Client will {verb} {what}" if m.group("verb") else f"Client already has {what}"
                category = "technical" if _category_for(what, kind) == "technical" else "content"
                add("responsibility", (s0 + m.start(), s0 + m.end()), part, "confirmed", category,
                    _cap(title), statement)
        # Completion criteria.
        m = ACCEPTANCE.search(text)
        if m:
            add("acceptance", (s0 + m.start(), s0 + m.end()), part, "confirmed", "acceptance",
                "Completion criteria", statement)
        # Quantities ("three logo concepts", "5 pages").
        for m in QUANTITY.finditer(text):
            mid = m.group("mid").split()
            if any(w.lower() in _NOT_MIDDLE for w in mid) or AMOUNT.search(text[max(0, m.start() - 2):m.end()]):
                continue
            noun = m.group("noun").lower()
            number = m.group("n").lower()
            if number in titles and noun[:5] in titles:
                continue
            category = _QUANTITY_NOUNS[noun]
            if category == "pages" and kind != "website":
                category = "features" if kind != "other" else "design"
            phrase = " ".join([m.group("n")] + mid + [m.group("noun")])
            add("quantity", (s0 + m.start(), s0 + m.end()), part, "confirmed", category, _cap(phrase),
                statement)
        # Subjective wishes ("The brand should feel luxurious and natural").
        terms = [t for t in sorted(quality.VAGUE_DESIGN) if re.search(r"(?<![\w-])" + re.escape(t) + r"(?![\w-])", text, re.I)]
        strong = STRONG_STYLE_CUE.search(text)
        terms = [t for t in terms if strong or (t in AESTHETIC and STYLE_CUE.search(text))]
        if terms and not any(t in titles for t in terms):
            terms.sort(key=lambda t: text.lower().find(t))
            first = re.search(r"(?<![\w-])" + re.escape(terms[0]) + r"(?![\w-])", text, re.I)
            words = " and ".join(terms[:3])
            add("subjective", (s0 + first.start(), s0 + first.end()), part, "unclear",
                "design", f"“{_cap(words)}” style",
                f"What “{words}” should look like.",
                {"reason": f"“{words}” {'is a' if len(terms) == 1 else 'are'} subjective; examples are needed before "
                           f"{'it' if len(terms) == 1 else 'they'} can be designed."})
        # Colour choices ("pastel green and cream colours").
        m = COLOURS.search(text)
        if m and quality.COLOUR_NAMES & set(quality.words(m.group(0))) and COLOUR_CUE.search(text):
            add("colours", (s0 + m.start(), s0 + m.end()), part, "confirmed", "design",
                _cap(m.group(0)) + ("" if re.search(r"colou?rs?\s*$", m.group(0), re.I) else " colours"), statement)
        # Preferences ("ideally on recycled paper"): judged per clause so a must stays a must.
        for a, b in quality.clauses(text):
            clause = text[a:b].strip(" .")
            if quality.PREFERENCE.search(clause) and len(quality.words(clause)) >= 3:
                start = s0 + a + text[a:b].find(clause)
                add("preference", (start, start + len(clause)), (start, start + len(clause)), "confirmed",
                    _category_for(clause, kind), _cap(_clip(clause, 80)),
                    _clip(clause, 200))
    return added
