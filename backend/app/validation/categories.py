"""Fixed categories shared with the frontend (see frontend/src/data/mockAnalysis.js)."""

# Completeness categories, in display order: (id, label)
COMPLETENESS_CATEGORIES = [
    ("goal", "Project goal"),
    ("features", "Core features"),
    ("pages", "Pages and structure"),
    ("design", "Design and style"),
    ("content", "Content responsibility"),
    ("timeline", "Timeline"),
    ("budget", "Budget"),
    ("payment", "Payment"),
    ("technical", "Domain and hosting"),
    ("acceptance", "Completion criteria"),
]
COMPLETENESS_IDS = [c[0] for c in COMPLETENESS_CATEGORIES]
COMPLETENESS_STATUSES = ["covered", "partial", "missing", "conflict"]

# Categories a requirement may use (completeness ids plus two extras).
REQUIREMENT_CATEGORIES = COMPLETENESS_IDS + ["maintenance", "other"]
REQUIREMENT_STATUSES = ["confirmed", "unclear", "missing"]
PRIORITIES = ["high", "medium", "low"]

# What each requirement category means (shown to the AI so items land in the right place).
CATEGORY_GUIDE = [
    ("goal", "the purpose of the project and who it is for"),
    ("features", "what users can do: functions such as ordering, booking, search, accounts"),
    ("pages", "pages, sections and site structure"),
    ("design", "look and feel, branding, mobile/responsive layout, accessibility"),
    ("content", "who supplies text, photos, products or other content"),
    ("timeline", "deadlines, launch dates, milestones"),
    ("budget", "cost, price range, budget limits"),
    ("payment", "how end customers pay: payment methods, gateways, cash, cards"),
    ("technical", "domain name, hosting, email accounts and server setup ONLY (not mobile or design)"),
    ("acceptance", "how the work will be judged complete or approved"),
    ("maintenance", "updates, support or training after launch"),
    ("other", "anything that fits none of the above"),
]

# Brief fields: (id, label, requirement categories whose confirmed items fill it).
# Every requirement category appears in exactly one field, so the brief lists every
# confirmed requirement.
BRIEF_FIELDS = [
    ("overview", "Project overview", ("goal",)),
    ("features", "Confirmed features", ("features",)),
    ("pages", "Pages", ("pages",)),
    ("design", "Design", ("design",)),
    ("payment", "Payment", ("payment",)),
    ("content", "Content responsibility", ("content",)),
    ("timeline", "Timeline", ("timeline",)),
    ("budget", "Budget", ("budget",)),
    ("technical", "Domain and hosting", ("technical",)),
    ("acceptance", "Completion criteria", ("acceptance",)),
    ("other", "Other confirmed requirements", ("maintenance", "other")),
    # Optional wishes ("ideally", "if possible"): kept apart from the mandatory scope above.
    ("preferences", "Preferences (optional)", ()),
    # Things the client explicitly said are not needed (confirmed items titled "Not required: ...").
    ("excluded", "Out of scope (client said not needed)", ()),
]

TO_BE_CONFIRMED = "To be confirmed"
TO_BE_CONFIRMED_CONFLICT = "To be confirmed (conflicting information)"
STILL_TO_CONFIRM = "Other details to be confirmed"
