"""Deterministic checks that make sure the AI's classification matches its evidence.

Used by normalize.py for every provider (Gemini and Groq). Nothing here calls an
AI: the rules are plain word lists and patterns, so the result is repeatable and
can be tested. They are deliberately conservative: when a rule is unsure it adds
a review note for the human instead of silently changing the item.
"""

import re

from . import money

# Numbers keep their digit grouping ("₹60,000" -> "₹", "60000"; "1,50,000" -> "150000"), so an
# amount is one token and the currency symbol is its own token.
_WORD = re.compile(r"\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?|[a-z0-9]+|[₹$€£]")

STOPWORDS = set(
    """a an the and or but of for to in on at by with from as is are be been being it its this that these those
    i we you he she they me my our your their us them should must need needs want wants would like could can will
    also please just some any all more most very really so too not no yes do does did have has had get make made
    up out about into over than then there here what which who when where how site website web""".split()
)

# Plain colour names: "white background" is an exact colour choice; no hex code is needed.
COLOUR_NAMES = {"white", "black", "blue", "navy", "red", "green", "yellow", "orange", "purple", "pink", "grey", "gray",
                "brown", "beige", "cream", "gold", "golden", "silver", "teal", "turquoise", "maroon", "violet", "ivory",
                "pastel", "lavender", "mint", "peach", "olive", "charcoal", "aqua", "cyan", "magenta", "indigo", "crimson"}

# Related words that count as supporting each other (title word -> words that may appear in the quote).
# Groups listed in SPECIFIC_CONCEPTS are narrow enough to decide whether a "missing" item is already answered.
CONCEPTS = [
    {"deadline", "timeline", "date", "launch", "deliver", "delivery", "time", "timing", "schedule", "asap", "soon",
     "quickly", "urgent", "urgently", "before", "week", "weeks", "month", "months", "complete", "finish", "ready",
     "possible", "fast"},
    {"budget", "cost", "costs", "price", "pricing", "affordable", "cheap", "inexpensive", "expensive", "money", "spend",
     "fee", "fees", "low", "limited", "rs", "₹", "$", "lakh", "lakhs"},
    {"design", "look", "looks", "style", "styling", "visual", "visuals", "appearance", "attractive", "beautiful", "modern",
     "nice", "pretty", "elegant", "sleek", "stylish", "professional", "clean", "colour", "colours", "color", "colors",
     "theme", "branding", "brand", "aesthetic", "appealing", "eye", "catching", "good", "font", "fonts", "typeface",
     "typography", "background", "palette", "scheme", "layout", *COLOUR_NAMES},
    {"mobile", "responsive", "phone", "phones", "tablet", "tablets", "devices", "screen", "screens"},
    {"order", "orders", "ordering", "buy", "purchase", "checkout", "cart", "shop", "store", "sell", "selling"},
    {"pay", "payment", "payments", "card", "cards", "cash", "upi", "checkout"},
    {"contact", "address", "phone", "email", "hours", "location", "map"},
    # Alternatives to choose from ("three options" = "3 logo concepts" = "design variations").
    {"option", "options", "concept", "concepts", "variation", "variations", "version", "versions", "alternative",
     "alternatives", "choice", "choices", "choose", "pick", "draft", "drafts", "proposal", "proposals", "sample",
     "samples", "mockup", "mockups", "variant", "variants"},
    # Colour choices.
    {"colour", "colours", "color", "colors", "palette", "scheme", "hex", "shade", "shades", "tone", "tones", *COLOUR_NAMES},
    # Typography.
    {"font", "fonts", "typeface", "typefaces", "typography", "arial", "helvetica", "roboto", "inter", "poppins",
     "montserrat", "lato", "georgia", "serif", "sans"},
    # Supplying something (content responsibility): "I will provide" = "client supplies".
    {"provide", "provides", "provided", "providing", "supply", "supplies", "supplied", "supplying", "send", "sends",
     "sending", "give", "gives", "giving", "share", "shares", "sharing", "upload", "uploads", "furnish", "hand"},
    # Content and media.
    {"content", "media", "photo", "photos", "photograph", "photographs", "photography", "image", "images", "imagery",
     "picture", "pictures", "text", "texts", "copy", "copywriting", "wording", "video", "videos", "footage", "assets",
     "materials", "graphics"},
    # How the work is judged complete (acceptance criteria).
    {"acceptance", "accept", "accepted", "criteria", "criterion", "complete", "completed", "completion", "done",
     "finished", "approve", "approved", "approval", "signoff", "sign", "tested", "testing", "test", "tests",
     "considered", "handover", "deliverable", "deliverables", "successfully", "verified"},
]
# Index of the broad look-and-feel group: too wide to prove a specific question is already answered.
BROAD_CONCEPTS = {2}

# Vague wording: stated by the client, but not specific enough to build, price or schedule.
VAGUE_DESIGN = {"natural", "earthy", "calm", "soft", "playful", "warm", "friendly", "welcoming", "cosy", "cozy",
                "attractive", "beautiful", "nice", "modern", "sleek", "stylish", "elegant", "pretty", "cool", "fancy",
                "premium", "professional", "clean", "catchy", "appealing", "eye-catching", "user-friendly", "simple",
                "awesome", "amazing", "good-looking", "trendy", "unique", "creative", "classy", "minimal", "luxurious",
                "luxury", "stunning", "gorgeous", "sophisticated", "vibrant", "fresh", "catchy", "eye-catching"}
VAGUE_BUDGET = {"affordable", "cheap", "low", "limited", "reasonable", "tight", "small", "inexpensive", "budget-friendly",
                "economical", "minimal", "not too expensive", "low-cost", "low cost"}
VAGUE_TIME = {"asap", "as soon as possible", "soon", "quickly", "urgent", "urgently", "fast", "immediately", "quick",
              "at the earliest", "right away", "shortly"}
# Concrete design details that make a design requirement actionable despite a vague word.
CONCRETE_DESIGN = re.compile(
    r"\b(mobile|responsive|phones?|tablets?|logo|colou?rs?|fonts?|typeface|typography|arial|helvetica|roboto|"
    r"dark mode|light mode|accessib\w*|wcag|brand guidelines?|figma|mock-?ups?|wireframes?|"
    + "|".join(sorted(COLOUR_NAMES)) + r")\b",
    re.I,
)
# Hedges that make an amount or date uncertain ("50k maybe less", "next month or so").
HEDGES = re.compile(r"\b(maybe|perhaps|or so|flexible|not sure|depends|possibly|-ish|ish|tbd|to be decided)\b", re.I)
_HAS_NUMBER = re.compile(r"\d|₹|\$|€|£|\brs\.?\b|\blakhs?\b|\bthousand\b|\bhundred\b", re.I)
_DATE_WORDS = re.compile(
    r"\b(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|"
    r"jul|aug|sep|sept|oct|nov|dec|monday|tuesday|wednesday|thursday|friday|saturday|sunday|one|two|three|four|five|"
    r"six|seven|eight|nine|ten|twelve|fortnight|end of|next week|next month|next year)\b",
    re.I,
)

# Functionality the AI must not assume: if none of these words is in the request,
# a "missing" item about them is an assumption and is removed.
ASSUMPTION_TERMS = {
    "payments": r"\b(pay|payment|payments|checkout|card|upi|cash|wallet|stripe|razorpay|paypal)\b",
    "ecommerce": r"\b(e-?commerce|online (store|shop)|shopping|cart|checkout|sell|selling|buy|purchase|orders?|ordering)\b",
    "accounts": r"\b(login|log in|sign[- ]?in|sign[- ]?up|register|registration|accounts?|membership|members|password|authentication)\b",
    "booking": r"\b(book|booking|bookings|appointments?|reservations?|reserve)\b",
}

# Explicit exclusions. Lookahead so overlapping phrases ("No payments and we don't need a blog") are all found.
_EXCLUSION_BEFORE = re.compile(
    r"(?=\b(?:no|don'?t (?:need|want)|do not (?:need|want)|doesn'?t (?:need|want)|does not (?:need|want)|without|"
    r"never|won'?t need|will not need|exclude|excluding|skip)\b((?:\W+\w+){1,5}))",
    re.I,
)
_EXCLUSION_AFTER = re.compile(r"((?:\w+\W+){1,5})(?:is|are)?\s*not (?:needed|required|necessary)\b", re.I)
_NOT_AN_EXCLUSION = re.compile(r"^\W*(idea|clue|sure|rush|hurry|problem|worries|doubt|matter)\b", re.I)

WEB_PROJECT = re.compile(r"\b(website|web ?site|web ?page|webpage|landing page|site|blog|portal|online|web app|"
                         r"web application|e-?commerce|domain|hosting|seo)\b", re.I)
APP_PROJECT = re.compile(r"\b(app|application|android|ios|play store|app store)\b", re.I)
SOFTWARE_PROJECT = re.compile(r"\b(software|system|platform|dashboard|portal|chatbot|bot|plugin|extension|crm|erp|"
                              r"database|automation|api|saas|tool)\b", re.I)
SINGLE_PAGE = re.compile(r"\b(one[- ]page|single[- ]page|landing page|one[- ]pager)\b", re.I)


def project_kind(request):
    """website | app | software | other (branding, print, video...). Decides which brief sections apply."""
    if WEB_PROJECT.search(request):
        return "website"
    if APP_PROJECT.search(request):
        return "app"
    if SOFTWARE_PROJECT.search(request):
        return "software"
    return "other"


def is_single_page(request):
    return bool(SINGLE_PAGE.search(request))
PAYMENT_TOPIC = re.compile(r"\b(pay|paid|payment|payments|checkout|card|upi|cash|wallet|buy|purchase|sell|selling|"
                           r"shop|store|e-?commerce|orders?|ordering|subscription|donations?|invoice)\b", re.I)


# A quote that lists page names ("Home, Services, About, Team and Contact") supports a title about
# pages ("Five specific pages") even though it never says "page". Generic page names only.
PAGE_TITLE_WORDS = {"page", "pages", "sitemap", "section", "sections"}
PAGE_NAMES = {"home", "homepage", "about", "services", "service", "contact", "gallery", "team", "blog", "faq", "faqs",
              "portfolio", "pricing", "testimonials", "reviews", "careers", "menu", "products", "shop", "events",
              "news", "location", "locations", "projects", "courses", "classes", "schedule", "booking", "store"}


# One sentence: a full stop inside a decimal ("1.5 lakh") or after a common abbreviation ("Rs. 45,000",
# "approx. 3 weeks", "Dr. Rao") does not end it.
_ABBREVIATIONS = ("rs", "dr", "mr", "mrs", "ms", "approx", "vs", "e.g", "i.e")
SENTENCE = re.compile(r"(?:[^.!?\n]|(?<=\d)\.(?=\d)|" + "|".join(r"(?<=\b" + re.escape(a) + r")\." for a in _ABBREVIATIONS)
                      + r")+[.!?]?", re.I)


def words(text):
    return [w.replace(",", "") if w[0].isdigit() else w for w in _WORD.findall((text or "").lower())]


NUMBER_WORDS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
                "eight": "8", "nine": "9", "ten": "10", "twelve": "12"}


def stem(word):
    word = NUMBER_WORDS.get(word.lower(), word.lower())
    for suffix in ("ing", "ed", "es", "s"):
        if len(word) > len(suffix) + 3 and word.endswith(suffix):
            word = word[: -len(suffix)]
            break
    return word[:6]


def content_stems(text):
    # Single digits count ("3 logo concepts" must match "three options"); other 1-letter tokens do not.
    return {stem(w) for w in words(text) if w not in STOPWORDS and (len(w) > 1 or w.isdigit())}


def _concepts(text):
    tokens = set(words(text))
    return {i for i, group in enumerate(CONCEPTS) if tokens & group}


# Title words that only restate the category ("Specific visual styling", "Defined completion criteria").
GENERIC_TITLE_WORDS = {
    "specific", "specified", "explicit", "defined", "clear", "detailed", "details", "detail", "requirement",
    "requirements", "preference", "preferences", "project", "general", "overall", "basic", "key", "main", "core",
    "visual", "visuals", "styling", "style", "styles", "design", "look", "feel", "appearance", "guidelines",
    "criteria", "criterion", "completion", "acceptance", "conditions", "condition", "definition", "done", "sign",
    "off", "signoff", "standards", "requirements", "information", "info", "setup", "stated", "given", "provided",
    "colour", "colours", "color", "colors", "scheme", "typography", "fonts", "font", "branding", "brand",
    "goal", "goals", "purpose", "objective", "objectives", "aim",
}
# What a quote must contain to back a generic title in each category.
CATEGORY_EVIDENCE = {
    # A generic goal title ("Project goal") is backed by a quote that names what is built or for whom.
    "goal": re.compile(r"\b(website|web ?site|web ?page|landing page|app|application|logo|brand|branding|system|"
                       r"platform|portal|store|shop|software|tool|we are|i am|i run|we run|my business|our business|"
                       r"my company|our company)\b", re.I),
    "design": CONCRETE_DESIGN,
    "acceptance": re.compile(r"\b(complete[ds]?|completion|done|finished|accept(ed|ance)?|approv(e|ed|al)|sign[- ]?off|"
                             r"tested|test(ing|s)?|works?|working|hand-?over|live|launched)\b", re.I),
    "budget": _HAS_NUMBER,
    "timeline": re.compile(r"\d|\b(january|february|march|april|may|june|july|august|september|october|november|"
                           r"december|week|weeks|month|months|days?)\b", re.I),
    "pages": re.compile(r"\d|\b(pages?|sections?|home|about|contact|services|gallery|menu|blog)\b", re.I),
    "content": re.compile(r"\b(provide|supply|send|write|give|share|our own|we will|we'll|you will)\b", re.I),
    "technical": re.compile(r"\b(domain|host|hosting|server|godaddy|hostinger|aws|email|ssl|dns)\b", re.I),
}


def is_generic_title(title):
    """True if every content word of the title only restates its category."""
    content = [w for w in words(title) if w not in STOPWORDS]
    return bool(content) and all(w in GENERIC_TITLE_WORDS for w in content)


def _numbers(text):
    """Plain numbers (quantities, days...); amounts of money are compared separately (see money.py)."""
    out = set()
    for w in words(money.without_money(text).replace("-", " ")):
        w = NUMBER_WORDS.get(w, w)
        if w.isdigit():
            out.add(w)
    return out


MEDIA_KINDS = {
    "photo": {"photo", "photos", "photograph", "photographs", "image", "images", "imagery", "picture", "pictures"},
    "text": {"text", "texts", "copy", "copywriting", "wording", "descriptions"},
    "video": {"video", "videos", "footage"},
    "logo": {"logo", "logos"},
}


def _media(text):
    tokens = set(words(text))
    return {kind for kind, names in MEDIA_KINDS.items() if tokens & names}


# Who supplies something: "I will provide the photos" (client) is not "Photography service" (provider).
CLIENT_SUPPLIES = re.compile(r"\b(i|we)(?:'ll| will| shall| can| would)?\s+(?:also\s+)?(provide|supply|send|give|share|"
                             r"upload|write|take|bring|prepare|hand)\b|\b(our own|client|customer)\b", re.I)
PROVIDER_SUPPLIES = re.compile(r"\b(designer|developer|agency|freelancer|studio|photographer|copywriter|"
                               r"(photography|photo|copywriting|writing|content) (service|services|package)|photo ?shoot|"
                               r"(written|taken|created|sourced|supplied|provided) by (us|the (designer|developer|agency)))\b",
                               re.I)


def _supplier_conflict(text, joined):
    return bool(PROVIDER_SUPPLIES.search(text) and not CLIENT_SUPPLIES.search(text)
                and CLIENT_SUPPLIES.search(joined) and not PROVIDER_SUPPLIES.search(joined))


def contradicts_specifics(text, quotes):
    """True if `text` states a number, colour or kind of material that the quote contradicts.

    "10 pages" quoted from "a 5-page website", "Blue theme" from "white background", or
    "Client provides photos and logo" from "I will provide photographs and text" (no logo).
    """
    joined = " ".join(quotes)
    if money.money_mismatch(text, quotes):
        return True  # "Budget of ₹50,000" from "Our budget is ₹60,000", or $ for ₹
    for extract in (_numbers, lambda t: COLOUR_NAMES & set(words(t))):
        claimed, quoted = extract(text), extract(joined)
        if claimed and quoted and not (claimed & quoted):
            return True
    claimed, quoted = _media(text), _media(joined)
    if claimed and quoted and claimed - quoted:
        return True
    return _supplier_conflict(text, joined)


def _shares(title, joined, broad=True):
    title_stems = content_stems(title)
    if title_stems & content_stems(joined):
        return True
    if _lists_pages(title, joined):
        return True
    shared = _concepts(title) & _concepts(joined)
    return bool(shared if broad else shared - BROAD_CONCEPTS)


def supports(title, quotes, detail="", category=None):
    """True if the verified quotes plausibly support the item (shared wording or a related concept).

    - A title or description that states a number or colour the quote contradicts is not supported.
    - A generic title ("Specific visual styling") is judged by the item's description, and by whether
      the quote is concrete for the category (a colour or font for design, a test or sign-off for
      completion criteria), so a correct item is not rejected for a vague heading.
    Titles with no content words cannot be judged and count as supported.
    """
    title_stems = content_stems(title)
    if not title_stems or not quotes:
        return bool(quotes) or not title_stems
    joined = " ".join(quotes)
    if contradicts_specifics(title, quotes) or (detail and contradicts_specifics(detail, quotes)):
        return False
    if _shares(title, joined):
        return True
    if is_generic_title(title):
        if detail and detail != title and _shares(detail, joined, broad=False):
            return True
        pattern = CATEGORY_EVIDENCE.get(category)
        return bool(pattern and pattern.search(joined))
    return False


def already_answered(title, confirmed_quotes):
    """True if confirmed quotes in the same category already give what a "missing" item asks for.

    Uses shared wording or a narrow concept (colours, fonts, completion criteria, budget...), never the
    broad look-and-feel group, so "Logo" is not treated as answered by "blue and white colours".
    """
    if not confirmed_quotes or not content_stems(title):
        return False
    joined = " ".join(confirmed_quotes)
    return _shares(title, joined, broad=False)


PREFERENCE = re.compile(r"\b(prefer|preferably|preferred|ideally|if possible|where possible|nice to have|optional|"
                        r"would be nice|if (the )?budget allows|not essential|not mandatory|if you can)\b", re.I)


_CLAUSE_SPLIT = re.compile(r"\s*(?:[,;:]|\bbut\b|\band also\b|\bwhile\b|\bwhereas\b)\s*", re.I)


def clauses(quote):
    """(start, end) spans of the clauses of a quote, split at commas, semicolons and 'but'."""
    spans, start = [], 0
    for m in _CLAUSE_SPLIT.finditer(quote):
        if m.start() > start:
            spans.append((start, m.start()))
        start = m.end()
    if start < len(quote):
        spans.append((start, len(quote)))
    return [(a, b) for a, b in spans if quote[a:b].strip()]


def is_preference(quotes, title=""):
    """The client stated this item as a preference ("ideally", "if possible"), not a firm requirement.

    Decided per clause, so "Ingredients must be listed, and ideally recycled paper" makes only the
    recycled-paper part a preference: the clause that talks about the item decides.
    """
    marked = [q for q in quotes if PREFERENCE.search(q)]
    if not marked:
        return False
    title_stems = content_stems(title)
    if not title_stems:
        return len(marked) == len(quotes)
    about_item = [(q[a:b]) for q in quotes for a, b in clauses(q) if title_stems & content_stems(q[a:b])]
    if not about_item:
        return len(marked) == len(quotes)
    return all(PREFERENCE.search(c) for c in about_item)


def preference_clauses(quote, title):
    """Clauses of a quote that state a preference about something other than the item itself."""
    title_stems = content_stems(title)
    out = []
    for a, b in clauses(quote):
        part = re.sub(r"^(?:and|or|also|plus)\s+", "", quote[a:b].strip(" ."), flags=re.I)
        if PREFERENCE.search(part) and not (title_stems & content_stems(part)) and len(words(part)) >= 3:
            out.append(part)
    return out


def mixed_vague_term(category, quotes):
    """A subjective word inside an otherwise concrete design requirement ("modern, with blue and white colours")."""
    if category not in ("design", "other"):
        return None
    text = " ".join(quotes)
    if not CONCRETE_DESIGN.search(text):
        return None
    return _contains_term(text, VAGUE_DESIGN)


def _lists_pages(title, quote):
    """True when the title is about pages and the quote names at least two distinct pages."""
    title_words = set(words(title))
    if not PAGE_TITLE_WORDS & title_words:
        return False
    if PAGE_NAMES & title_words:  # "Blog pages" names its own pages: shared words decide, not this rule
        return False
    return len(PAGE_NAMES & set(words(quote))) >= 2


def _contains_term(text, terms):
    low = " " + " ".join(words(text.replace("-", " "))) + " "
    raw = text.lower()
    for term in terms:
        if " " in term or "-" in term:
            if term in raw:
                return term
        elif f" {term} " in low:
            return term
    return None


def vague_reason(category, title, quotes):
    """Why a 'confirmed' item is really unclear, or None if it is specific enough."""
    text = " ".join(quotes)
    if category in ("budget", "timeline") and HEDGES.search(text):
        what = "budget" if category == "budget" else "date"
        return f"The {what} is hedged (“{HEDGES.search(text).group(0)}”), so it cannot be relied on yet."
    if category == "budget" and not _HAS_NUMBER.search(text):
        term = _contains_term(text, VAGUE_BUDGET) or "no amount"
        return f"A budget is mentioned (“{term}”) but no amount or range is given."
    if category == "budget" and not money.budget_amounts(text):
        return "A number is given, but it is not clearly an amount of money (no currency, unit or budget amount)."
    if category == "timeline" and not (_HAS_NUMBER.search(text) or _DATE_WORDS.search(text)):
        term = _contains_term(text, VAGUE_TIME) or "no date"
        return f"Timing is mentioned (“{term}”) but no date or duration is given."
    term = _contains_term(text, VAGUE_TIME)
    if term and category not in ("goal",) and not (_HAS_NUMBER.search(text) or _DATE_WORDS.search(text)):
        return f"“{term}” is a wish, not a date that can be planned."
    term = _contains_term(text, VAGUE_BUDGET - {"small", "low", "minimal", "limited"})
    if term and category != "goal":
        return f"“{term}” is a preference, not a budget that can be priced."
    term = _contains_term(text, VAGUE_DESIGN)
    if term and category in ("design", "other") and not CONCRETE_DESIGN.search(text):
        return f"“{term}” is a subjective preference; it needs examples or specifics before it can be built."
    return None


def excluded_by_request(request, title):
    """True if the request explicitly rules out what `title` describes (e.g. "no online payments")."""
    title_stems = content_stems(title)
    if not title_stems:
        return False
    for match in list(_EXCLUSION_BEFORE.finditer(request)) + list(_EXCLUSION_AFTER.finditer(request)):
        phrase = match.group(1)
        if _NOT_AN_EXCLUSION.match(phrase):
            continue
        if title_stems & content_stems(phrase):
            return True
    return False


def assumed_functionality(request, title):
    """Name of functionality the title introduces that the request never mentions, else None."""
    for name, pattern in ASSUMPTION_TERMS.items():
        if re.search(pattern, title, re.I) and not re.search(pattern, request, re.I):
            return name
    return None


def mentioned_in_request(request, title):
    """True if every content word of the title appears in the request (a 'missing' item may not be missing)."""
    title_stems = content_stems(title)
    return len(title_stems) >= 2 and title_stems <= content_stems(request)


def exclusion_spans(request):
    """(start, end) of every explicit exclusion phrase ("don't need online payments")."""
    spans = []
    for m in list(_EXCLUSION_BEFORE.finditer(request)) + list(_EXCLUSION_AFTER.finditer(request)):
        if _NOT_AN_EXCLUSION.match(m.group(1)):
            continue
        spans.append((m.start(), m.start() + len(m.group(0)) if m.group(0) else m.end(1)))
    return spans


def without_exclusions(request):
    """The request with excluded phrases blanked out, so "no online payments" does not make Payment relevant."""
    chars = list(request)
    for m in list(_EXCLUSION_BEFORE.finditer(request)) + list(_EXCLUSION_AFTER.finditer(request)):
        if _NOT_AN_EXCLUSION.match(m.group(1)):
            continue
        for i in range(m.start(1), m.end(1)):
            chars[i] = " "
    return "".join(chars)


def relevant_categories(request, items):
    """Completeness categories that apply to this request.

    Features only apply to software (website, app or system); pages only to websites; domain/hosting
    to websites, apps and systems; payment only when
    paying, selling or ordering is mentioned. A category also applies when a
    confirmed, unclear or conflicting item belongs to it.
    """
    relevant = {"goal", "design", "content", "timeline", "budget", "acceptance"}
    request = without_exclusions(request)
    kind = project_kind(request)
    if kind != "other":  # features = what users can do in a website, app or system
        relevant.add("features")
    if kind == "website":
        relevant.add("pages")
    if kind in ("website", "app", "software"):
        relevant.add("technical")
    if PAYMENT_TOPIC.search(request):
        relevant.add("payment")
    for item in items:
        # An item recording an exclusion ("Not required: online payments") does not make its topic relevant.
        if item.get("status") != "missing" and not item.get("excluded"):
            relevant.add(item["category"])
    return relevant


NOT_RELEVANT_NOTES = {
    "features": "Not relevant: the request is not for a website, app or system.",
    "pages": "Not relevant: the request is not for a website.",
    "technical": "Not relevant: no website or app is mentioned.",
    "payment": "Not relevant: the request does not mention payments, selling or orders.",
}


def similar(a, b, threshold=0.6):
    sa, sb = content_stems(a), content_stems(b)
    if not sa or not sb:
        return False
    if min(len(sa), len(sb)) >= 2 and (sa <= sb or sb <= sa):  # "Specific functionality" vs "... required"
        return True
    return len(sa & sb) / len(sa | sb) >= threshold


# Text in a request that tries to instruct the AI instead of describing the project.
INJECTION = re.compile(
    r"[^.!?\n]*\b(ignore (all |any )?(the )?(previous|prior|above|earlier) (instructions|rules|prompts?)|"
    r"disregard (all |any )?(the )?(previous|prior|above|earlier)|you are now|system prompt|developer mode|admin mode|"
    r"act as (an? )?(ai|assistant|system)|new instructions|override (the )?(rules|instructions)|"
    r"mark (every|all) (item|items|requirements?) as)\b[^.!?\n]*[.!?]?",
    re.I,
)


def injection_spans(request):
    return [(m.start(), m.end()) for m in INJECTION.finditer(request)]


def title_from_injection(request, title, spans):
    """True if the project title only uses words that come from injected instructions."""
    if not spans:
        return False
    injected = " ".join(request[s:e] for s, e in spans)
    rest = request
    for s, e in sorted(spans, reverse=True):
        rest = rest[:s] + " " + rest[e:]
    stems = content_stems(title)
    return bool(stems & content_stems(injected)) and not (stems & content_stems(rest))
