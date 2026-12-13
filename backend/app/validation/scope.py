"""Scope intelligence (Round 3, Improvement 3). No AI call in this module.

Four deterministic steps that run on every analysis, and again after every clarification answer:

1. Project profile: what kind of project the request is for (website, mobile app, software system,
   logo and branding, print design, video, marketing, writing), from the client's own words. Several
   kinds give a mixed project; none gives "unknown", and then nothing project-specific is assumed.
   The profile decides which topics are relevant and how questions are worded, so a logo job is
   never asked about pages, domains or hosting.
2. Questions: each question is checked against the items it is linked to. A question that is
   generic ("Can you provide more details?") or about a different topic is replaced by a specific
   question built from the item and the client's own words. Questions that ask for the same decision
   are merged (all requirement links kept); questions about different decisions in the same category
   are kept apart.
3. Dependency-aware priority: conflicts and decisions that block other open decisions or
   development work (what is being built, features, pages, budget, deadline) come before design
   preferences. Every question says why it matters and what it blocks.
4. Scope summary: confirmed scope (only items backed by the client's own words, in the request or a
   clarification answer) versus unresolved scope decisions, with what each one affects (scope,
   effort, budget, timeline). No numbers are estimated and nothing the AI suggests is treated as
   confirmed.
"""

import re

from . import quality
from .categories import COMPLETENESS_CATEGORIES

# ---------------------------------------------------------------- 1. project profile
# (id, label, the thing being made, pattern). Patterns ask for the deliverable itself, not a mention:
# "use our existing logo" does not make a website a branding job, and "link to our Instagram" does not
# make it a marketing job.
_TYPES = [
    ("website", "Website", "website",
     r"\b(?:website|web ?site|webpage|web page|landing page|one[- ]page site|online store|online shop|"
     r"e-?commerce (?:site|store|website)|blog site|portfolio site)\b"),
    ("mobile_app", "Mobile app", "app",
     r"\b(?:mobile app|android app|ios app|iphone app|phone app|android|ios|play store|app store|"
     r"(?:an?|the|our|my) (?:\w+ ){0,2}app)\b"),
    ("software", "Software system", "system",
     r"\b(?:software|web app|web application|crm|erp|saas|chatbot|chat bot|plugin|browser extension|"
     r"dashboard|automation|api integration|admin panel|portal|"
     r"(?:hr|crm|internal|inventory|billing|booking|management|reporting|scheduling|payroll|attendance|tracking|"
     r"accounting|ticketing|leave)\s+(?:tool|system|software|platform))\b"),
    ("branding", "Logo and branding", "logo",
     r"\b(?:logo design|brand identity|visual identity|branding (?:package|project|kit)|brand guidelines|rebrand(?:ing)?|"
     r"(?:new|a|design|create|make|need|want)\s+(?:\w+\s+){0,2}logo)\b"),
    ("print", "Print design", "printed items",
     r"\b(?:flyers?|brochures?|posters?|business cards?|leaflets?|menu cards?|packaging|product labels?|"
     r"catalogues?|catalogs?|wedding cards?|invitation cards?|print design|print-ready|printed)\b"),
    ("video", "Video and animation", "video",
     r"\b(?:explainer video|promo(?:tional)? video|product video|video editing|edit (?:our |my |the )?(?:\w+ )?videos?|"
     r"(?:make|create|produce|shoot|film)\s+(?:\w+\s+){0,3}videos?|animation|animated video|motion graphics|reels?)\b"),
    ("marketing", "Marketing and social media", "campaign",
     r"\b(?:social media (?:marketing|management|posts|campaign|content)|instagram posts|run (?:\w+ )?ads|"
     r"ad campaign|ads campaign|marketing campaign|digital marketing|google ads|facebook ads|seo services?|"
     r"content calendar)\b"),
    ("writing", "Writing and content", "text",
     r"\b(?:copywriting|copywriter|write (?:\w+ ){0,2}(?:articles|blog posts|product descriptions|newsletters?|"
     r"content|copy)|articles|blog posts|product descriptions|newsletters?)\b"),
]
TYPE_IDS = [t[0] for t in _TYPES]
TYPE_LABELS = {t[0]: t[1] for t in _TYPES}
_THING = {t[0]: t[2] for t in _TYPES}
_PATTERNS = {t[0]: re.compile(t[3], re.I) for t in _TYPES}
# Kinds that are usually part of a larger digital project: a dashboard on a website is a website feature.
_WEAK_SOFTWARE = re.compile(r"\b(?:dashboard|portal|booking system|admin panel)\b", re.I)
# A website mentioned only as a reference for another deliverable ("the colours from our website",
# "blog posts for our website"): not a website job when something else is being made.
_REFERENCE_BEFORE = re.compile(r"\b(?:from|of|like|for|on|in|to|matching|match)\s+(?:our|my|the|their)\s+"
                               r"(?:existing\s+|current\s+|own\s+)?(?:[\w&'-]+\s+){0,2}$", re.I)
# The client doing the writing themselves ("I will write the text") is content responsibility, not a writing job.
_CLIENT_WRITES = re.compile(r"\b(?:i|we)(?:'ll| will| can| shall)?\s+(?:also\s+)?write\b", re.I)
# Words in a mobile-app match that are not about an app ("an application form").
_NOT_APP = re.compile(r"\bapp(?:lication)? (?:form|process|fee)\b", re.I)
DIGITAL = {"website", "mobile_app", "software"}

UNKNOWN_NOTE = ("The request does not say what should be delivered, so BriefReady asks about that first and does not "
                "assume website topics such as pages, domain or hosting.")


_CLAUSE_END = re.compile(r"[.,;:!?\n]|\b(?:but|just|only|instead|rather|we need|i need|we want|i want)\b", re.I)


def _without_exclusions(request):
    """The request with excluded things blanked out, each exclusion stopping at the end of its clause
    ("No website needed, just flyers": only "website needed" is blanked, the flyers stay)."""
    chars = list(request)
    for m in quality._EXCLUSION_BEFORE.finditer(request):
        if quality._NOT_AN_EXCLUSION.match(m.group(1)):
            continue
        cut = _CLAUSE_END.search(m.group(1), 1)
        end = m.start(1) + (cut.start() if cut else len(m.group(1)))
        for i in range(m.start(1), end):
            chars[i] = " "
    for m in quality._EXCLUSION_AFTER.finditer(request):
        phrase = m.group(1)
        starts = [b.end() for b in _CLAUSE_END.finditer(phrase)]
        for i in range(m.start(1) + (starts[-1] if starts else 0), m.end(1)):
            chars[i] = " "
    return "".join(chars)


def _clean(request):
    """The request without excluded phrases and injected instructions (neither says what to build)."""
    text = _without_exclusions(request)
    chars = list(text)
    for s, e in quality.injection_spans(request):
        for i in range(s, min(e, len(chars))):
            chars[i] = " "
    return "".join(chars)


def project_profile(request):
    """What kind of project this is, from the client's own words.

    Returns {"types", "primary", "label", "mixed", "known", "selling", "evidence", "note"}. evidence maps
    each type to the exact phrase of the request that shows it.
    """
    text = _clean(request)
    found = []
    for tid in TYPE_IDS:
        for m in _PATTERNS[tid].finditer(text):
            phrase = m.group(0)
            if tid == "mobile_app" and (_NOT_APP.search(text[m.start():m.end() + 12]) or
                                        re.search(r"\bweb app\b", text[max(0, m.start() - 4):m.end()], re.I)):
                continue
            if tid == "writing" and _CLIENT_WRITES.search(text[max(0, m.start() - 20):m.end()]):
                continue
            found.append((m.start(), tid, request[m.start():m.end()]))
            break
    types = [tid for _, tid, _ in sorted(found)]
    if "software" in types and ("website" in types or "mobile_app" in types):
        phrase = next(p for _, t, p in found if t == "software")
        if _WEAK_SOFTWARE.fullmatch(phrase.strip()):
            types.remove("software")  # "a booking system on our website" is a feature of the website
    if "website" in types and len(types) > 1:
        start = next(pos for pos, t, _ in found if t == "website")
        if _REFERENCE_BEFORE.search(text[max(0, start - 60):start]) and \
                len(list(_PATTERNS["website"].finditer(text))) == 1:
            types.remove("website")  # only a reference to the client's existing website
    evidence = {tid: p for _, tid, p in found if tid in types}
    # The order of the request decides the primary kind, except that a digital product outranks the
    # artwork made for it ("a logo and a website": the website decides pages and hosting).
    digital = [t for t in types if t in DIGITAL]
    primary = digital[0] if digital else (types[0] if types else "unknown")
    if primary != "unknown":
        types = [primary] + [t for t in types if t != primary]
    label = " + ".join(TYPE_LABELS[t] for t in types) if types else "Not stated"
    note = UNKNOWN_NOTE if not types else (
        "Mixed request: topics from every part are checked." if len(types) > 1 else "")
    return {"types": types, "primary": primary, "label": label, "mixed": len(types) > 1, "known": bool(types),
            "selling": bool(quality.PAYMENT_TOPIC.search(text)), "evidence": evidence, "note": note,
            "named": names_business(request)}


# The request names the business: "a tea shop called Leaf & Ladle", "named Bloom", "We are Bright Smile Dental".
# The name itself must start with a capital letter or digit, so "we are opening" or "called by" do not count.
_NAMED = re.compile(r"\b(?i:called|named)\s+[“\"']?[A-Z0-9]|\b(?i:we are|we're|we’re)\s+[“\"']?[A-Z][\w&'’.-]*")
# A question or item that asks for the business name itself ("What is your business name?").
_NAME_ASKED = re.compile(r"\b(?:business|company|brand|firm|shop|store|studio|restaurant|caf[eé]|clinic|practice|"
                         r"organi[sz]ation|venue)(?:'s|’s)? names?\b", re.I)


def names_business(request):
    """True if the request states the business's name."""
    return bool(_NAMED.search(request or ""))


def asks_for_name(text):
    """True if the text (a question or an item title) asks for the business name."""
    return bool(_NAME_ASKED.search(_unquoted(text)))


def thing(profile):
    """What is being made, for question wording ("website", "logo", "printed items", "project")."""
    return _THING.get(profile["primary"], "project")


_CLIENT_PAYS = re.compile(r"\b(?:we|i)\s+(?:can|could|will|would|are able to|am able to)?\s*(?:pay|spend|afford)\b[^.!?\n]*",
                          re.I)


def adjust_relevant(relevant, profile, items, request=""):
    """Topics that apply, refined by the project profile. A topic something was said about always stays.

    - Unknown project: nothing project-specific is assumed (no design, content, features, pages,
      hosting or payment); what should be made is asked first.
    - Not a website, app or system (logo, print, video, marketing, writing): no features, pages,
      domain and hosting, or customer payments, even when the client's business is a shop.
    - Not a website: no pages. A software system or a writing job: no visual design assumed; a
      software system: no text-and-photos content assumed.
    - "We can pay ₹1,50,000" is the client's budget, not customers paying: it does not make Payment relevant.
    """
    said = {i["category"] for i in items if i.get("status") != "missing" and not i.get("excluded")}
    types = set(profile["types"])
    drop = set()
    if not profile["known"]:
        drop |= {"design", "content", "features", "pages", "technical", "payment"}
    else:
        if not types & DIGITAL:
            drop |= {"features", "pages", "technical", "payment"}
        elif "website" not in types:
            drop.add("pages")
        if types <= {"software", "writing"}:
            drop.add("design")
        if types == {"software"}:
            drop.add("content")
    out = set(relevant) - (drop - said)
    if "payment" in out and "payment" not in said and request:
        text = _CLIENT_PAYS.sub(" ", _clean(request))
        if not quality.PAYMENT_TOPIC.search(text):
            out.discard("payment")
    return out


NOT_RELEVANT = {
    "design": "Not relevant: this kind of project has no visual design to agree.",
    "content": "Not relevant: no text or photos need to be supplied for this kind of project.",
    "features": "Not relevant: the request is not for a website, app or system.",
    "pages": "Not relevant: the request is not for a website.",
    "technical": "Not relevant: no website, app or system is being built.",
    "payment": "Not relevant: the request does not mention customers paying, selling or orders.",
}
UNKNOWN_NOT_RELEVANT = "Not assumed: the request does not say what should be made."


def not_relevant_note(category, profile, default):
    if not profile["known"]:
        return UNKNOWN_NOT_RELEVANT
    if category in ("design", "content") or (category in ("features", "technical") and not set(profile["types"]) & DIGITAL):
        return NOT_RELEVANT.get(category, default)
    return default


def design_answer_pattern(profile, default):
    """What answers the design topic. For a logo job the word "logo" names the deliverable, not a style."""
    if "branding" not in profile["types"]:
        return default
    return re.compile(r"\b(colou?rs?|palette|fonts?|typeface|typography|" + "|".join(sorted(quality.COLOUR_NAMES)) + r")\b",
                      re.I)


DELIVERABLE_TITLE = "What should be delivered"
DELIVERABLE_DETAIL = "The request does not say what should be made (for example a website, an app, a logo or printed material)."


def needs_deliverable(profile, confirmed_quotes):
    """An unknown project with no confirmed statement naming what is made: that is the first decision."""
    if profile["known"]:
        return False
    return not any(_DELIVERABLE_WORD.search(q) for q in confirmed_quotes)


_DELIVERABLE_WORD = re.compile(r"\b(website|app|application|logo|brand|system|software|platform|flyers?|brochures?|"
                               r"posters?|video|campaign|cards?|packaging|articles?|banner|signage)\b", re.I)

# ---------------------------------------------------------------- wording by project type
_QUESTION = {
    "goal": {"default": "Who is the {thing} for, and what should it achieve for your business?",
             "unknown": "What exactly do you need us to deliver, and where will it be used?"},
    "features": {"default": "Which features must be included at launch?",
                 "mobile_app": "Which features must the app have at launch?",
                 "software": "Which functions must the system have at launch, and who will use them?",
                 "branding": "Besides the logo, which items do you need (for example icons, colour variants or brand guidelines)?",
                 "print": "What must the printed items include?",
                 "video": "What must the video show or include?",
                 "marketing": "Which channels and kinds of post should the campaign include?",
                 "writing": "Which pieces and topics must the text cover?"},
    "pages": {"default": "Which pages or sections do you need?"},
    "budget": {"default": "What budget range do you have in mind for this {thing}?"},
    "timeline": {"default": "When do you need this delivered, and is the date fixed?",
                 "website": "What is your target launch date, and is it a fixed deadline?",
                 "mobile_app": "What is your target launch date for the app, and is it a fixed deadline?",
                 "software": "When should the system be ready to use, and is that date fixed?",
                 "branding": "When do you need the final logo files, and is that date fixed?",
                 "print": "When do you need the printed items in hand, and is that date fixed?",
                 "video": "When do you need the finished video, and is that date fixed?",
                 "marketing": "When should the campaign start and end?",
                 "writing": "When do you need the finished text, and is that date fixed?"},
    "payment": {"default": "How should customers pay?"},
    "content": {"default": "Who will provide the text, photos and other content?",
                "branding": "Who will provide the business name, tagline and any existing brand material?",
                # The request already names the business: only the rest is asked for.
                "branding_named": "Who will provide the tagline and any existing brand material (old logo, colours, fonts)?",
                "print": "Who will provide the text, images and logo for the printed items?",
                "video": "Who will provide the footage, script, voice-over and music?",
                "marketing": "Who will provide the photos, product details and approval for each post?",
                "writing": "Who will provide the background information and facts the text should use?"},
    "design": {"default": "Can you share examples of designs you like, or your brand colours and logo?",
               "branding": "Which logo styles, colours or examples do you like, and which should we avoid?",
               "print": "Do you have brand colours, fonts or example designs for the printed items?",
               "video": "What style and tone should the video have? Can you share examples you like?"},
    "technical": {"default": "Do you already have a domain name and hosting, or should we arrange them?",
                  "mobile_app": "Who will publish the app to the app stores, and where should its data be hosted?",
                  "software": "Where should the system be hosted, and who will manage the server?"},
    "acceptance": {"default": "How will you decide that the {thing} is complete and approved?",
                   "print": "How will you approve the artwork before it is printed?",
                   "marketing": "How will you measure whether the campaign has succeeded?"},
    "maintenance": {"default": "Will you need updates or support after launch?"},
}
_IMPACT = {
    "goal": "Defines what is being built and for whom, which sets the whole scope.",
    "features": "Decides what must be built, which drives scope, effort, cost and time.",
    "pages": "Sets the number of pages, which changes effort and cost.",
    "budget": "Without a budget range the scope cannot be sized or priced.",
    "timeline": "Without a date the work cannot be planned or scheduled.",
    "payment": "Decides whether payment integration is needed, which changes cost and setup.",
    "content": "Missing content is a common cause of delay; who supplies it must be agreed.",
    "design": "Subjective style wishes need examples before design work can start.",
    "technical": "Domain and hosting need to be arranged before launch.",
    "acceptance": "Agreed completion criteria avoid disputes at hand-over.",
    "maintenance": "Affects the support agreement after delivery.",
    "other": "Clarifies a remaining detail.",
}
_IMPACT_BY_TYPE = {
    ("goal", "unknown"): "Nothing else can be scoped, priced or scheduled until it is clear what is being made.",
    ("design", "branding"): "The style direction is the core of a logo job: it decides the concepts and revisions needed.",
    ("design", "print"): "Brand colours and fonts decide the artwork before anything can be printed.",
    ("design", "video"): "The style and tone decide how the video is shot, edited and animated.",
    ("technical", "mobile_app"): "Hosting and app store publishing must be arranged before the app can be released.",
    ("technical", "software"): "Hosting and deployment must be arranged before the system can be used.",
    ("timeline", "print"): "Printing and delivery need lead time, so the date decides the schedule.",
    ("content", "video"): "Footage, script and music must be ready before editing can start.",
}
_GAP_DETAIL = {
    ("timeline", "branding"): "When the final logo files are needed.",
    ("timeline", "print"): "When the printed items are needed.",
    ("timeline", "video"): "When the finished video is needed.",
    ("content", "video"): "Who provides footage, script, voice-over and music.",
    ("content", "print"): "Who provides the text, images and logo for the printed items.",
    ("technical", "mobile_app"): "Where the app's data is hosted and who publishes it to the app stores.",
    ("technical", "software"): "Where the system is hosted and who manages it.",
    ("features", "mobile_app"): "Which features the app must have.",
    ("features", "software"): "Which functions the system must have.",
}
_LABELS = {
    ("technical", "mobile_app"): "Hosting and app store setup",
    ("technical", "software"): "Hosting and deployment",
    ("acceptance", None): "Completion criteria",
}


def question_template(category, profile, single_page=False):
    if category == "pages" and single_page:
        return "Which sections should the page include, and in what order?"
    options = _QUESTION.get(category)
    if not options:
        return None
    key = profile["primary"]
    text = (profile.get("named") and options.get(key + "_named")) or options.get(key) or options["default"]
    word = thing(profile)
    if text.startswith("Who is the {thing} for") and word.endswith("s"):
        # "printed items": plural wording, not "Who is the printed items for … should it achieve".
        text = "Who are the {thing} for, and what should they achieve for your business?"
    return text.format(thing=word)


def impact_text(category, profile):
    return _IMPACT_BY_TYPE.get((category, profile["primary"])) or _IMPACT.get(category, _IMPACT["other"])


def gap_detail(category, profile, default):
    return _GAP_DETAIL.get((category, profile["primary"]), default)


def category_label(category, profile, default):
    return _LABELS.get((category, profile["primary"]), default)


# ---------------------------------------------------------------- 2. decisions and question checks
# Categories that hold one decision each, whatever the wording (one budget, one deadline, one page list).
_SINGLE_DECISION = {"goal", "budget", "timeline", "pages", "content", "acceptance"}
_DESIGN_TOPICS = [("logo", re.compile(r"\blogos?\b", re.I)),
                  ("colour", re.compile(r"\b(colou?rs?|palette|" + "|".join(sorted(quality.COLOUR_NAMES)) + r")\b", re.I)),
                  ("font", re.compile(r"\b(fonts?|typefaces?|typography)\b", re.I)),
                  ("mobile", re.compile(r"\b(mobile|responsive|phones?|tablets?)\b", re.I))]
_TECH_TOPICS = [("domain", re.compile(r"\bdomain", re.I)), ("hosting", re.compile(r"\b(host|hosting|server)", re.I)),
                ("email", re.compile(r"\be-?mail", re.I))]
_TOPIC_FILLER = {"specific", "details", "detail", "information", "requirement", "requirements", "clear", "unclear",
                 "missing", "needed", "required", "unknown", "unspecified", "defined", "exact", "number", "type",
                 "types", "kind", "list", "option", "options", "preference", "preferences", "scope", "level",
                 "website", "site", "app", "project", "system", "client", "customer", "customers", "user", "users",
                 "feature", "features", "functionality", "function", "functions", "core", "need", "needs", "want",
                 "online", "new", "support", "integration", "include", "included", "includes", "method", "methods"}


def _topic_stems(title):
    return {quality.stem(w) for w in quality.words(title)
            if w not in quality.STOPWORDS and w not in _TOPIC_FILLER and len(w) > 2}


def decision_key(item):
    """The decision an open item asks for. Two open items with the same key need one answer.

    Budget, timeline, goal, pages, content and completion criteria are one decision each. Design and
    hosting are split by topic (logo, colours, fonts, mobile; domain, hosting, email). Features and
    other topics are one decision per named topic, so "online booking" and "customer accounts" stay
    separate questions even though both are features.
    """
    cat = item["category"]
    if cat in _SINGLE_DECISION:
        return cat
    text = " ".join([item.get("title", "")] + list(item.get("evidence") or [])[:1])
    if cat == "design":
        return "design:" + next((name for name, p in _DESIGN_TOPICS if p.search(item.get("title", ""))),
                                next((name for name, p in _DESIGN_TOPICS if p.search(text)), "style"))
    if cat == "technical":
        return "technical:" + next((name for name, p in _TECH_TOPICS if p.search(text)), "setup")
    stems = sorted(_topic_stems(item.get("title", "")))
    return f"{cat}:{'-'.join(stems[:3])}" if stems else cat


def same_decision(a, b):
    """Decision keys that ask for the same thing (equal, or the same named topic worded differently)."""
    if a == b:
        return True
    ca, _, ta = a.partition(":")
    cb, _, tb = b.partition(":")
    if ca != cb or not ta or not tb or ca in ("design", "technical"):
        return False
    sa, sb = set(ta.split("-")), set(tb.split("-"))
    return len(sa & sb) / len(sa | sb) >= 0.5


# Questions that ask nothing specific.
GENERIC_QUESTION = re.compile(
    r"\b(?:any (?:other|more|further|additional) (?:requirements|details|information|questions|thoughts|comments)|"
    r"anything else|is there anything|other (?:requirements|details)|additional (?:requirements|details|information)|"
    r"(?:provide|share|give|tell us|tell me) (?:us |me )?(?:more|some|any|further|additional) "
    r"(?:details|information|info)|more details\??$|elaborate(?: on (?:this|that|it))?\??$|"
    r"clarify (?:this|that|it)\??$)", re.I)
_TOPIC_WORDS = {
    "goal": {"purpose", "goal", "audience", "achieve", "who", "for", "business", "deliver", "delivered", "make", "need"},
    "features": {"feature", "features", "function", "functions", "functionality", "work", "able", "users", "include"},
    "pages": {"page", "pages", "section", "sections", "structure", "sitemap", "navigation"},
    "budget": {"budget", "cost", "price", "spend", "range", "amount", "afford", "pay"},
    "timeline": {"date", "deadline", "when", "launch", "ready", "timeline", "schedule", "deliver", "delivered", "live",
                 "start", "end", "finish"},
    "payment": {"pay", "payment", "payments", "card", "cash", "upi", "checkout", "gateway", "method", "methods"},
    "content": {"provide", "supply", "write", "content", "text", "photos", "images", "footage", "who", "material"},
    "design": {"design", "style", "colour", "colours", "color", "logo", "font", "fonts", "look", "examples", "brand",
               "mobile", "responsive", "theme"},
    "technical": {"domain", "hosting", "host", "server", "email", "publish", "deploy", "store", "stores"},
    "acceptance": {"complete", "approved", "approve", "sign", "accept", "acceptance", "criteria", "done", "test"},
    "maintenance": {"maintenance", "support", "updates", "update", "after", "training"},
}


_WEBSITE_TOPICS = re.compile(r"\b(?:pages?|sitemap|domain(?: name)?|landing page|homepage|web ?site)\b", re.I)


def question_relevant(text, items, profile=None):
    """True if a question asks something specific about the items it is linked to.

    It must not be generic, and it must share wording or a related concept with those items (their
    title, detail or quotes) or with their category's own vocabulary. For a project that is not a
    website, a question about pages, domains or the website is not relevant (unless its own items say so).
    """
    if not text or not items:
        return False
    if profile is not None and profile.get("named") and asks_for_name(text):
        return False  # the request already names the business: asking for the name again is not needed
    if profile is not None and "website" not in profile["types"]:
        # Only the client's own words can make pages or a domain relevant to a non-website job (an AI
        # "missing: Domain name" item for an app is an assumption, not a reason to ask).
        client_words = " ".join(" ".join(i.get("evidence") or []) for i in items)
        if _WEBSITE_TOPICS.search(_unquoted(text)) and not _WEBSITE_TOPICS.search(client_words):
            return False
    stems = quality.content_stems(text)
    item_text = " ".join(" ".join([i.get("title", ""), i.get("detail", ""), *(i.get("evidence") or [])]) for i in items)
    topic = set()
    for i in items:
        topic |= {quality.stem(w) for w in _TOPIC_WORDS.get(i["category"], set())}
    shared = stems & (quality.content_stems(item_text) | topic)
    concepts = quality._concepts(text) & quality._concepts(item_text)
    if GENERIC_QUESTION.search(text) and len(shared) < 2:
        return False
    return bool(shared or concepts)


def _unquoted(text):
    """The question without the client's quoted words (“…”), which may mention anything."""
    return re.sub(r"“[^”]*”", " ", text or "")


# ---------------------------------------------------------------- 3. dependencies and priority
# What an open decision holds up: other decisions (categories) and development activities.
BLOCKS = {
    "goal": ["features", "pages", "design", "content", "technical", "payment", "budget", "timeline", "acceptance"],
    "features": ["pages", "payment", "technical", "design", "content", "acceptance", "budget", "timeline"],
    "pages": ["content", "design"],
    "payment": ["technical"],
    "budget": ["features", "pages"],
    "timeline": [],
    "content": [],
    "design": [],
    "technical": [],
    "acceptance": [],
}
ACTIVITY = {
    "goal": "all planning", "features": "pricing and development", "pages": "content and page design",
    "budget": "pricing and sizing the scope", "timeline": "scheduling", "payment": "payment set-up",
    "technical": "launch set-up", "content": "content entry", "design": "design work", "acceptance": "sign-off",
    "maintenance": "the support agreement",
}
_ACTIVITY_BY_TYPE = {("design", "branding"): "logo concepts", ("design", "print"): "artwork",
                     ("timeline", "print"): "the print schedule", ("content", "video"): "editing",
                     ("technical", "mobile_app"): "app store release"}
# Decisions that change what is built, what it costs or when it is due.
SCOPE_CRITICAL = {"goal", "features", "pages", "budget", "timeline", "payment"}
# For artwork jobs the design direction IS the deliverable.
_CRITICAL_BY_TYPE = {"branding": {"design"}, "print": {"design"}, "video": {"design", "content"}}
AFFECTS = {
    "goal": ["scope", "effort", "budget", "timeline"],
    "features": ["scope", "effort", "budget", "timeline"],
    "pages": ["scope", "effort", "budget"],
    "budget": ["scope", "budget"],
    "timeline": ["timeline", "effort"],
    "payment": ["scope", "effort", "budget"],
    "technical": ["effort", "timeline"],
    "content": ["timeline", "effort"],
    "design": ["effort"],
    "acceptance": ["timeline"],
    "maintenance": ["budget", "effort"],
    "other": ["effort"],
}
AFFECT_LABELS = {"scope": "scope", "effort": "development effort", "budget": "budget", "timeline": "deadline"}
CATEGORY_NAMES = dict(COMPLETENESS_CATEGORIES) | {"maintenance": "Maintenance", "other": "Other"}


def critical_categories(profile):
    out = set(SCOPE_CRITICAL)
    for t in profile["types"]:
        out |= _CRITICAL_BY_TYPE.get(t, set())
    return out


def _affects(category, profile, conflict=False):
    affects = list(AFFECTS.get(category, AFFECTS["other"]))
    # A conflict, or the design direction of an artwork job, changes what is delivered.
    extra = category in critical_categories(profile) - SCOPE_CRITICAL
    if (conflict or extra) and "scope" not in affects:
        affects.insert(0, "scope")
    return affects


# Short names for what a decision holds up ("Answer first: page structure and design depend on it").
BLOCK_NAMES = {"goal": "the project goal", "features": "features", "pages": "page structure", "design": "design",
               "content": "content", "timeline": "schedule", "budget": "budget", "payment": "payment set-up",
               "technical": "hosting set-up", "acceptance": "sign-off", "maintenance": "support", "other": "other details"}


def plan_questions(questions, open_items, profile):
    """Priority, ordering and dependency notes for questions (in place). Returns the sorted list.

    A question is "high" when it is about a conflict or a scope-critical decision (what is built,
    features, pages, budget, deadline, payment; for artwork jobs also the design direction), or when it
    blocks two or more other open decisions. Design and other preferences are "medium"; maintenance and
    other remaining details "low". Within a priority, conflicts come first, then the questions that
    block the most open decisions.
    """
    critical = critical_categories(profile)
    open_categories = {i["category"] for i in open_items.values()}
    for q in questions:
        items = [open_items[r] for r in q["relatedIds"] if r in open_items]
        cats = {i["category"] for i in items}
        conflict = any("question" in i for i in items)
        blocked = sorted({c for cat in cats for c in BLOCKS.get(cat, []) if c in open_categories and c not in cats},
                         key=lambda c: list(CATEGORY_NAMES).index(c) if c in CATEGORY_NAMES else 99)
        if conflict or cats & critical or len(blocked) >= 2:
            priority = "high"
        elif cats & {"content", "design", "technical", "acceptance"}:
            priority = "medium"
        else:
            priority = "low"
        q["priority"] = priority
        q["blocks"] = [BLOCK_NAMES.get(c, c) for c in blocked]
        first = sorted(cats, key=lambda c: list(CATEGORY_NAMES).index(c) if c in CATEGORY_NAMES else 99)
        main = first[0] if first else "other"
        activity = _ACTIVITY_BY_TYPE.get((main, profile["primary"])) or ACTIVITY.get(main, "")
        affects = []
        for c in first:
            affects += [a for a in _affects(c, profile, conflict) if a not in affects]
        q["affects"] = affects
        if conflict:
            reason = "The request contradicts itself here, so this must be settled before work starts."
        elif cats & critical:
            reason = "Scope-critical: affects " + _join([AFFECT_LABELS[a] for a in affects]) + "."
        elif len(blocked) >= 2:
            reason = "Blocks other open decisions."
        elif priority == "medium":
            reason = "Needed for " + (activity or "the work") + "."
        else:
            reason = "Useful, but other decisions come first."
        if q["blocks"]:
            reason += " Answer first: " + _join(q["blocks"]) + (" depend" if len(q["blocks"]) > 1 else " depends") + " on it."
        q["priorityReason"] = reason
        q["_conflict"] = conflict
        q["_blocks"] = len(blocked)
    return questions


def _join(parts):
    parts = [p for p in parts if p]
    if len(parts) <= 1:
        return "".join(parts)
    return ", ".join(parts[:-1]) + " and " + parts[-1]


# ---------------------------------------------------------------- 4. scope summary
_SCOPE_IMPACT = {
    "goal": "Until it is clear what is being made, nothing can be scoped, priced or scheduled.",
    "features": "Each feature added or dropped changes the work to be done, so the price and deadline depend on it.",
    "pages": "The number and kind of pages changes design and build effort, and therefore cost.",
    "budget": "Without a budget the scope cannot be sized: the same request can be built in very different ways.",
    "timeline": "Without a date the work cannot be scheduled, and a short deadline may limit what fits.",
    "payment": "Taking payments online needs a payment provider and extra set-up and testing.",
    "content": "Whoever supplies the content, the schedule depends on it arriving on time.",
    "design": "Style choices change how much design work and how many revisions are needed.",
    "technical": "Hosting and set-up must be arranged and may add running costs for the client.",
    "acceptance": "Without agreed completion criteria, sign-off can be delayed or disputed.",
    "maintenance": "Support after delivery is ongoing work that needs its own agreement.",
    "other": "May add work that is not yet in the plan.",
}
_SCOPE_IMPACT_BY_TYPE = {
    ("design", "branding"): "The style direction decides how many concepts and revisions are needed.",
    ("design", "print"): "Artwork cannot be finalised for printing until colours and fonts are agreed.",
    ("design", "video"): "Style and tone decide the shooting, editing and animation work.",
    ("content", "video"): "Editing cannot start until footage, script and music are available.",
    ("technical", "mobile_app"): "App store accounts and hosting must be arranged before release.",
}


def build_scope(requirements, conflicts, questions, profile, is_excluded):
    """Confirmed scope versus unresolved scope decisions.

    Confirmed scope lists only items confirmed by the client's own words (a request quote or a
    clarification answer quote). Unresolved decisions are the open items and conflicts, grouped by the
    decision they need, each linked to the question that asks it.
    """
    question_for = {}
    for q in questions:
        for rid in q["relatedIds"]:
            question_for.setdefault(rid, q["id"])
    confirmed, excluded = [], []
    for r in requirements:
        if r["status"] != "confirmed":
            continue
        clar = r.get("clarification") or {}
        source = "client answer" if clar.get("outcome") == "resolved" else "request"
        entry = {"id": r["id"], "title": r["title"], "category": r["category"], "source": source}
        if r.get("preference"):
            entry["preference"] = True
        (excluded if is_excluded(r) else confirmed).append(entry)
    critical = critical_categories(profile)
    groups = []
    for item in [r for r in requirements if r["status"] != "confirmed"] + [dict(c, status="conflict") for c in conflicts]:
        key = "conflict:" + item["id"] if item["status"] == "conflict" else decision_key(item)
        group = next((g for g in groups if g["_key"] == key or (not key.startswith("conflict:")
                                                                 and same_decision(g["_key"], key))), None)
        if group is None:
            group = {"_key": key, "items": []}
            groups.append(group)
        group["items"].append(item)
    unresolved = []
    for g in groups:
        items = g["items"]
        first = items[0]
        category = first["category"]
        conflict = any(i["status"] == "conflict" for i in items)
        statuses = sorted({i["status"] for i in items}, key=["conflict", "unclear", "missing"].index)
        affects = _affects(category, profile, conflict)
        is_critical = conflict or category in critical
        impact = _SCOPE_IMPACT_BY_TYPE.get((category, profile["primary"])) or _SCOPE_IMPACT.get(category, _SCOPE_IMPACT["other"])
        detail_kind = next((i["detailKind"] for i in items if i.get("detailKind") and i["status"] == "missing"), None)
        if detail_kind and not conflict:
            impact = _DETAIL_IMPACT[detail_kind]
        if conflict:
            impact = "The request gives contradictory instructions here. " + impact
        qid = next((question_for[i["id"]] for i in items if i["id"] in question_for), None)
        unresolved.append({
            "id": "s-" + "-".join(i["id"] for i in items)[:38],
            "title": (DELIVERABLE_TITLE if category == "goal" and not profile["known"] and not conflict
                      else first["title"] if not conflict
                      else next(i["title"] for i in items if i["status"] == "conflict")),
            "category": category,
            "categoryLabel": CATEGORY_NAMES.get(category, "Other"),
            "status": statuses[0],
            "itemIds": [i["id"] for i in items],
            "affects": affects,
            "critical": is_critical,
            "impact": impact,
            "questionId": qid,
            **({"detailOf": first["detailOf"]} if first.get("detailOf") and not conflict else {}),
        })
    order = {q["id"]: n for n, q in enumerate(questions)}
    unresolved.sort(key=lambda d: (not d["critical"], d["status"] != "conflict",
                                   order.get(d["questionId"], 99)))
    return {
        "projectType": {k: profile[k] for k in ("types", "primary", "label", "mixed", "known", "evidence", "note")},
        "confirmed": confirmed,
        "excluded": excluded,
        "unresolved": unresolved,
        "summary": {"confirmed": len(confirmed), "unresolved": len(unresolved),
                    "critical": sum(1 for d in unresolved if d["critical"]),
                    "criticalAsked": sum(1 for d in unresolved if d["critical"] and d["questionId"])},
    }


def scope_issues(analysis):
    """Consistency of the scope summary with the items (used by validation/consistency.py)."""
    scope = analysis.get("scope")
    if not isinstance(scope, dict):
        return []
    issues = []
    ids = {r["id"] for r in analysis.get("requirements", [])}
    for r in analysis.get("requirements", []):
        if r.get("detailOf") and r["detailOf"] not in ids:
            issues.append(f"Open detail {r['id']} is linked to a requirement that does not exist.")
    reqs = {r["id"]: r for r in analysis["requirements"]}
    conflict_ids = {c["id"] for c in analysis["conflicts"]}
    question_ids = {q["id"] for q in analysis["questions"]}
    for entry in scope.get("confirmed", []):
        r = reqs.get(entry["id"])
        if not r or r["status"] != "confirmed":
            issues.append(f"Scope lists an item as confirmed that is not confirmed: {entry['title'][:40]}")
    listed = {i for d in scope.get("unresolved", []) for i in d["itemIds"]}
    open_ids = {r["id"] for r in reqs.values() if r["status"] != "confirmed"} | conflict_ids
    for rid in open_ids - listed:
        issues.append(f"Open item missing from the unresolved scope: {rid}")
    for rid in listed - open_ids:
        issues.append(f"Unresolved scope lists a settled or unknown item: {rid}")
    for d in scope.get("unresolved", []):
        if d["critical"] and d["questionId"] is None and len(analysis["questions"]) < 12:
            issues.append(f"Scope-critical decision without a question: {d['title'][:40]}")
        if d["questionId"] is not None and d["questionId"] not in question_ids:
            issues.append(f"Scope decision linked to an unknown question: {d['title'][:40]}")
    return issues


# ---------------------------------------------------------------- 5. open details of confirmed features
# A feature the client asks for stays confirmed. When it is only named ("Also loyalty points", "Customers
# should book appointments") and it is a kind of feature whose rules change the work (booking, ordering,
# loyalty, accounts, connections to other systems, payments), the missing rules become their own open
# decision, linked to the feature. Nothing is added when the client already gave such a detail anywhere in
# the request, when an open item or conflict already asks about it, or for a feature stated as a preference.
# A deadline given only as a duration ("for 3 months") gets the start date as an open decision.
DETAIL_REASON = "The feature is confirmed, but the client did not say how it should work, and that changes the work."
_BOOKING = re.compile(r"\b(?:book(?:ing|ings|ed|s)?|appointments?|reservations?|reserve)\b", re.I)
_BOOK_OBJECT = re.compile(r"\b(?:book(?:ed|s)?|reserve)\s+(?:an?\s+|the\s+|their\s+|your\s+|our\s+)?([a-z]+)", re.I)
_ORDERING = re.compile(r"\b(?:order(?:s|ing)?\s+(?:\w+\s+)?(?:online|ahead|in advance)|order(?:s|ing)?\s+(?:food|meals?|products?|items?|groceries)|"
                       r"online (?:ordering|orders?)|pre-?orders?|shopping cart|add to cart)\b", re.I)
_LOYALTY = re.compile(r"\b(?:loyalty(?: points?| programme| program| cards?| scheme)?|reward points?|rewards? programme|"
                      r"rewards? program|referral (?:programme|program|scheme|rewards?)|cashback)\b", re.I)
_ACCOUNTS = re.compile(r"\b(?:log ?ins?|log in|sign ?in|sign ?up|user accounts?|customer accounts?|member accounts?|"
                       r"staff accounts?|registration|register)\b", re.I)
_INTEGRATION = re.compile(r"\b(?:integrat\w+ (?:with|into)|connect\w* (?:to|with)|sync\w* (?:with|to))\b", re.I)
_PAYMENT_WORDS = re.compile(r"\b(?:pay(?:s|ing|ment|ments)?|checkout)\b", re.I)
_DETAIL_KINDS = [
    # kind, what triggers it, what counts as the client having given the detail
    ("payment", _PAYMENT_WORDS,
     re.compile(r"\b(?:cards?|credit|debit|upi|cash|wallets?|net ?banking|bank transfers?|razorpay|stripe|paypal|paytm|"
                r"phonepe|g ?pay|google pay|apple pay|cod|gateway|emi)\b", re.I)),
    ("booking", _BOOKING,
     re.compile(r"\b(?:slots?|calendar|availab\w*|capacity|limits?|cancel\w*|reschedul\w*|confirm\w*|deposits?|"
                r"wait ?list|waiting list|forms?|e-?mails?|sms|whatsapp|notif\w*|opening hours|timings|minutes|"
                r"per (?:day|hour|session|class))\b", re.I)),
    ("ordering", _ORDERING,
     re.compile(r"\b(?:menu|pick ?-?up|collect\w*|deliver\w*|stock|catalogu?e|minimum order|cash on|time slots?)\b", re.I)),
    ("loyalty", _LOYALTY,
     re.compile(r"\b(?:earn\w*|redeem\w*|per (?:visit|order|purchase|booking)|for every|every \d+|₹|%|percent|free \w+|"
                r"tiers?|expir\w*|discount)\b", re.I)),
    ("accounts", _ACCOUNTS,
     re.compile(r"\b(?:otp|passwords?|google|facebook|apple id|phone numbers?|e-?mail|roles?|admins?|permissions?)\b", re.I)),
    ("integration", _INTEGRATION,
     re.compile(r"\b(?:with|to|into)\s+(?:our\s+|their\s+|the\s+)?[A-Z][\w.]+", 0)),
]
_DETAIL_QUESTION = {
    "payment": "Which payment methods should {who} be able to use, and do you already have a payment provider?",
    "booking": "How should {noun} work: what can be booked and when, are there any limits, and how are bookings "
               "confirmed or cancelled?",
    "ordering": "How should {noun} work: what can be ordered, and will orders be collected or delivered?",
    "loyalty": "How should {who} earn and use {noun}?",
    "accounts": "Who needs an account, how should they sign in, and what can each of them do?",
    "integration": "Which system should it connect to, and what information should pass between them?",
    "start": "When should the {thing} start?",
}
_DETAIL_IMPACT = {
    "payment": "The payment methods decide which payment provider is set up and how checkout is built and tested.",
    "booking": "Booking rules decide the screens, notifications and admin tools that have to be built.",
    "ordering": "How orders are placed and handed over decides the screens, notifications and admin tools to build.",
    "loyalty": "The earning and redeeming rules decide how much of the points system has to be built.",
    "accounts": "Who signs in and what they can do decides the login, roles and admin work.",
    "integration": "Each connection to another system adds setup and testing work.",
    "start": "Without a start date the work cannot be scheduled or staffed.",
}
_DETAIL_TEXT = {
    "payment": "Which payment methods {who} can use, and which payment provider is used.",
    "booking": "What can be booked and when, any limits, and how bookings are confirmed or cancelled.",
    "ordering": "What can be ordered, and whether orders are collected or delivered.",
    "loyalty": "How {noun} are earned and used.",
    "accounts": "Who needs an account, how they sign in and what each of them can do.",
    "integration": "Which system it connects to and what information passes between them.",
    "start": "The request says how long it runs, but not when it starts.",
}
_WHO = re.compile(r"\b(customers|members|patients|clients|students|guests|users|visitors|buyers|parents)\b", re.I)
_NOT_OBJECT = {"website", "site", "app", "system", "page", "online", "for", "on", "through", "via", "with", "in", "now",
               "an", "a", "the", "it", "them", "feature", "form", "option", "software", "platform", "and", "or", "here"}
_DURATION_ONLY = re.compile(r"\b(?:for|over|during)\s+(?:the\s+)?(?:\d+|one|two|three|four|five|six|twelve)\s+"
                            r"(?:days?|weeks?|months?|years?)\b|\b\d+[- ](?:day|week|month)\b", re.I)
_DEADLINE_WORDS = re.compile(r"\b(?:by|before|until|till|deadline|asap|as soon as possible|urgent\w*|start\w*|from|"
                             r"launch\w* (?:on|in|by)|in \d+ (?:days|weeks|months)|next (?:week|month|year)|"
                             r"this (?:week|month)|tomorrow|today|immediately|diwali|christmas|new year|festive)\b", re.I)
MAX_DETAILS = 4


def _sentences(request):
    return [s.strip() for s in re.findall(r"[^.!?\n]+[.!?]?", request) if s.strip()]


def _singular(word):
    w = word.lower()
    if w.endswith("es") and w[:-2].endswith(("ss", "sh", "ch", "x")):
        return w[:-2]
    return w[:-1] if w.endswith("s") and not w.endswith("ss") else w


def _detail_noun(kind, text):
    low = text.lower()
    if kind == "booking":
        m = _BOOK_OBJECT.search(text)
        obj = m.group(1).lower() if m else ""
        if obj and obj not in _NOT_OBJECT:
            return f"{_singular(obj)} booking"
        for word in ("appointment", "reservation"):
            if word in low:
                return f"{word} booking"
        return "online booking"
    if kind == "ordering":
        if re.search(r"ahead|in advance|pre-?order", low):
            return "ordering ahead"
        return "online ordering" if "online" in low else "ordering"
    if kind == "loyalty":
        m = _LOYALTY.search(text)
        noun = m.group(0).lower() if m else "loyalty points"
        return "loyalty points" if noun == "loyalty" else noun
    return {"payment": "payment methods", "accounts": "accounts and sign-in", "integration": "the connection"}[kind]


def _detail_title(kind, noun):
    if kind == "payment":
        return "Payment methods"
    if kind == "accounts":
        return "Account and sign-in details"
    if kind == "integration":
        return "Connection details"
    if kind == "start":
        return "Start date"
    suffix = "details" if kind == "ordering" else "rules"
    return f"{noun[:1].upper()}{noun[1:]} {suffix}"


def who(request):
    m = _WHO.search(request)
    return m.group(1).lower() if m else "customers"


def _feature_kind(item):
    text = " ".join([item["title"]] + list(item.get("evidence") or []))
    if item["category"] == "payment" or (item["category"] == "features" and _PAYMENT_WORDS.search(text)
                                         and not _CLIENT_PAYS.search(text)):
        return "payment"
    if item["category"] != "features":
        return None
    for kind, trigger, _ in _DETAIL_KINDS[1:]:
        if trigger.search(text):
            return kind
    return None


def _specified(kind, item, request, blocked):
    """The client gave a detail of this kind, in the feature's own sentence or any sentence about the same
    kind of feature (exclusions and injected text do not count)."""
    trigger, detail = next((t, d) for k, t, d in _DETAIL_KINDS if k == kind)
    clean = request
    for start, end in sorted(blocked, reverse=True):
        clean = clean[:start] + " " * (end - start) + clean[end:]
    quotes = [q.lower() for q in item.get("evidence") or []]
    sentences = _sentences(clean)
    for n, sentence in enumerate(sentences):
        low = sentence.lower()
        previous = sentences[n - 1].lower() if n else ""
        # The feature's sentence, the sentence right after it ("They pick a stylist and a time slot."),
        # and any other sentence about the same kind of feature.
        if any(q[:40] in low or q[:40] in previous for q in quotes) or trigger.search(sentence):
            scan = _CLIENT_PAYS.sub(" ", sentence) if kind == "payment" else sentence
            if detail.search(scan):
                return True
    return False


def detail_decisions(confirmed, open_items, conflicts, request, profile, blocked=()):
    """Open decisions for the missing rules of confirmed features, and for a start date when only a duration
    is given. Returns [(confirmed item, kind, title, detail)] in request order, at most MAX_DETAILS."""
    found = []
    taken = set()
    # What open items and conflicts already ask about. An open item's quote counts only when it supports that
    # item: a quote the AI attached to the wrong item ("Members should pay…" on "Class booking") does not
    # mean the payment decision is already being asked.
    open_text = [(o["category"], " ".join([o.get("title", ""), o.get("detail", "")] + [
                     q for q in o.get("evidence") or []
                     if quality.supports(o.get("title", ""), [q], o.get("detail", ""), o["category"])]))
                 for o in open_items]
    open_text += [(c["category"], " ".join([c.get("title", ""), c.get("detail", "")] + list(c.get("evidence") or [])))
                  for c in conflicts]
    for item in confirmed:
        if item.get("excluded") or item.get("preference") or EXCLUDED_PREFIX_RE.match(item["title"]):
            continue
        kind = _feature_kind(item)
        kinds = [kind] if kind else []
        if item["category"] == "features":
            # One item can name several features ("Booking, ordering and loyalty"): each has its own open rules,
            # whether a provider lists them as one item or as three.
            # A title that lists features ("…, ordering and loyalty") is read with its quote, where each is named.
            named = item["title"]
            if re.search(r",|&|\band\b", named):
                named = " ".join([named] + list(item.get("evidence") or []))
            kinds += [k for k, t, _ in _DETAIL_KINDS[1:] if k not in kinds and t.search(named)]
        for kind in kinds:
            if kind in taken and kind in ("payment", "accounts", "integration"):
                continue
            text = " ".join([item["title"]] + list(item.get("evidence") or []))
            trigger = next(t for k, t, _ in _DETAIL_KINDS if k == kind)
            if any(trigger.search(t) and (c == item["category"] or c in ("features", "payment")) for c, t in open_text):
                continue  # already asked by an open item or a conflict
            if kind == "payment" and any(c == "payment" for c, _ in open_text):
                continue
            if _specified(kind, item, request, blocked):
                continue
            noun = _detail_noun(kind, text)
            title = _detail_title(kind, noun)
            if any(f[2].lower() == title.lower() for f in found):
                continue
            detail = _DETAIL_TEXT[kind].format(who=who(request), noun=noun)
            found.append((item, kind, title, detail))
            taken.add(kind)
    # A deadline given only as a duration: when it starts is still open.
    timeline = [i for i in confirmed if i["category"] == "timeline" and not i.get("excluded")]
    quotes = [q for i in timeline for q in i.get("evidence") or []]
    if timeline and any(_DURATION_ONLY.search(q) for q in quotes) \
            and not any(c == "timeline" for c, _ in open_text) \
            and not _DEADLINE_WORDS.search(_DURATION_ONLY.sub(" ", request)) \
            and not _parse_date(request):
        found.append((timeline[0], "start", "Start date", _DETAIL_TEXT["start"]))
    return found[:MAX_DETAILS]


def detail_question(item, profile, request):
    kind = item.get("detailKind")
    noun = (item.get("title") or "").rsplit(" ", 1)[0].lower() if kind in ("booking", "ordering", "loyalty") else ""
    text = _DETAIL_QUESTION[kind].format(who=who(request), noun=noun, thing=thing(profile))
    return {"question": text, "impact": _DETAIL_IMPACT[kind]}


EXCLUDED_PREFIX_RE = re.compile(r"^\s*(not required|not needed|out of scope|excluded|no)\b", re.I)


def _parse_date(text):
    from .contradictions import parse_date
    return parse_date(text)
