"""Stage 4 regression tests: classification, evidence support, scope, completeness and questions.

The AI is a fake that returns the mistakes seen (or likely) in live use; these tests check that the
server's deterministic validation corrects them. They do not measure live model accuracy.
"""

import pytest

from app.validation import quality
from app.validation.normalize import normalise_analysis

CLOTHING = ("I need a website for my clothing business. Make it attractive and affordable. "
            "I need it as soon as possible.")


def req(id_, status, category, title, evidence=(), detail=None, reason=""):
    return {"id": id_, "status": status, "category": category, "title": title, "detail": detail or title,
            "reason": reason, "evidence": list(evidence)}


def clothing_output_as_seen_live():
    """What a model returned in live testing: vague wishes marked confirmed, plus assumed features."""
    return {
        "projectTitle": "Clothing business website",
        "requirements": [
            req("r1", "confirmed", "goal", "Website for clothing business", ["website for my clothing business"]),
            req("r2", "confirmed", "design", "Attractive design", ["Make it attractive"]),
            req("r3", "confirmed", "budget", "Affordable cost", ["affordable"]),
            req("r4", "confirmed", "timeline", "Fast delivery", ["as soon as possible"]),
            req("r5", "confirmed", "features", "Online store with payments", ["website for my clothing business"]),
            req("r6", "missing", "payment", "Payment method"),
            req("r7", "missing", "features", "User login and accounts"),
            req("r8", "missing", "features", "Specific functionality"),
            req("r9", "missing", "pages", "Pages needed"),
            req("r10", "missing", "content", "Content responsibility"),
            req("r11", "missing", "features", "Specific functionality required"),  # duplicate of r8
        ],
        "conflicts": [],
        "questions": [
            {"priority": "low", "question": "What do you mean by attractive?", "impact": "", "relatedIds": ["r2"]},
            {"priority": "low", "question": "What do you mean by attractive design?", "impact": "", "relatedIds": ["r2"]},
        ],
        "checklist": [{"text": "Build online store", "requirementIds": ["r5"]},
                      {"text": "Set up the clothing website", "requirementIds": ["r1"]}],
    }


@pytest.fixture
def clothing():
    return normalise_analysis(clothing_output_as_seen_live(), CLOTHING)


def by_status(result, status):
    return [r["title"] for r in result["requirements"] if r["status"] == status]


def test_clothing_request_expected_classification(clothing):
    assert by_status(clothing, "confirmed") == ["Website for clothing business"]
    assert set(by_status(clothing, "unclear")) == {"Attractive design", "Affordable cost", "Fast delivery"}
    missing = by_status(clothing, "missing")
    assert "Pages needed" in missing and "Content responsibility" in missing and "Specific functionality" in missing


def test_vague_wishes_explain_why_they_are_unclear(clothing):
    reasons = {r["title"]: r.get("reason", "") for r in clothing["requirements"]}
    assert "subjective" in reasons["Attractive design"]
    assert "no amount" in reasons["Affordable cost"]
    assert "no date" in reasons["Fast delivery"]
    assert clothing["validation"]["vagueDowngraded"] == 3


def test_no_assumed_ecommerce_payments_or_login(clothing):
    titles = " ".join(r["title"] for r in clothing["requirements"]).lower()
    for word in ("store", "payment", "login"):
        assert word not in titles
    assert clothing["validation"]["assumptionsRemoved"] == 3
    assert [d["text"] for d in clothing["checklist"]] == ["Set up the clothing website"]


def test_duplicates_removed(clothing):
    assert by_status(clothing, "missing").count("Specific functionality") == 1
    assert "Specific functionality required" not in by_status(clothing, "missing")
    assert clothing["validation"]["duplicatesRemoved"] == 1


def test_irrelevant_categories_are_not_scored(clothing):
    comp = {c["id"]: c for c in clothing["completeness"]}
    assert comp["payment"]["status"] == "not_applicable"
    assert "payments" in comp["payment"]["note"]
    assert comp["technical"]["status"] == "missing"  # a website still needs a domain and hosting
    assert comp["design"]["status"] == "partial" and comp["budget"]["status"] == "partial"


def test_questions_are_merged_specific_and_prioritised(clothing):
    qs = clothing["questions"]
    texts = [q["question"] for q in qs]
    assert sum("attractive" in t.lower() for t in texts) == 1  # the near-duplicate was merged
    assert any(t.startswith("You said “affordable”") for t in texts)
    assert any(t.startswith("You said “as soon as possible”") for t in texts)
    covered = {rid for q in qs for rid in q["relatedIds"]}
    open_ids = {r["id"] for r in clothing["requirements"] if r["status"] != "confirmed"}
    assert covered == open_ids
    pri = {t: q["priority"] for t, q in zip(texts, qs)}
    assert pri["What do you mean by attractive?"] == "medium"  # design affects implementation
    assert [q["priority"] for q in qs][:1] == ["high"]
    assert all(t != "Can you clarify: Attractive design?" for t in texts)


def test_brief_has_only_confirmed_scope(clothing):
    brief = {f["id"]: f["value"] for f in clothing["brief"]}
    assert brief["overview"] == "• Website for clothing business: “website for my clothing business”"
    assert brief["design"] == brief["budget"] == brief["timeline"] == "To be confirmed"
    assert brief["excluded"] == "Nothing excluded by the client."


EXCLUDES = ("We need a simple catalogue website for our furniture showroom with a contact form. "
            "No online payments and we don't need a blog. Budget is ₹40,000 and launch by 15 March.")


def test_explicit_exclusions_are_scope_decisions_not_gaps():
    out = {
        "projectTitle": "Furniture catalogue",
        "requirements": [
            req("r1", "confirmed", "goal", "Catalogue website for showroom", ["catalogue website for our furniture showroom"]),
            req("r2", "confirmed", "features", "Contact form", ["with a contact form"]),
            req("r3", "confirmed", "payment", "Not required: online payments", ["No online payments"]),
            req("r4", "confirmed", "budget", "Budget ₹40,000", ["Budget is ₹40,000"]),
            req("r5", "confirmed", "timeline", "Launch by 15 March", ["launch by 15 March"]),
            req("r6", "missing", "pages", "Blog section"),  # the client said no blog
            req("r7", "missing", "payment", "Online payment gateway"),  # excluded
        ],
        "conflicts": [], "questions": [], "checklist": [],
    }
    result = normalise_analysis(out, EXCLUDES)
    confirmed = by_status(result, "confirmed")
    assert "Budget ₹40,000" in confirmed and "Launch by 15 March" in confirmed  # specific: stays confirmed
    missing = by_status(result, "missing")
    assert "Blog section" not in missing and "Online payment gateway" not in missing
    assert not any("pay" in m.lower() or "blog" in m.lower() for m in missing)
    assert result["validation"]["excludedRemoved"] == 2
    brief = {f["id"]: f["value"] for f in result["brief"]}
    # Both exclusions are listed; the AI missed the blog one and the coverage check added it.
    assert brief["excluded"] == "• online payments: “No online payments”\n• blog: “we don't need a blog”"
    assert "payment" not in brief  # excluded topic: not "To be confirmed"
    assert all("payments" not in d["text"] for d in result["checklist"])
    comp = {c["id"]: c["status"] for c in result["completeness"]}
    assert comp["payment"] == "not_applicable"  # decided by the client: excluded, not a gap


def test_confirmed_item_inside_a_conflict_leaves_confirmed_scope():
    text = "The site must be in English only. It must also be available in Tamil and English."
    out = {
        "projectTitle": "x",
        "requirements": [req("r1", "confirmed", "features", "English only site", ["The site must be in English only"])],
        "conflicts": [{"id": "x1", "category": "features", "title": "Language", "explanation": "e",
                       "evidence": ["must be in English only", "available in Tamil and English"], "question": "Which languages?"}],
        "questions": [], "checklist": [],
    }
    result = normalise_analysis(out, text)
    # Round 3: the downgraded item only restates one side of the conflict, so it is merged into the conflict
    # (which keeps both quotes and the question) instead of appearing a second time as an unclear item.
    assert not any(r["title"] == "English only site" for r in result["requirements"])
    assert not [r for r in result["requirements"] if r["status"] == "confirmed"]
    assert result["checklist"] == []
    assert result["validation"]["conflictDowngraded"] == 1
    assert result["validation"]["conflictMerged"] == 1


def test_quote_that_exists_but_does_not_support_the_claim():
    out = clothing_output_as_seen_live()
    out["requirements"] = [req("r1", "confirmed", "features", "Live chat support", ["I need a website"])]
    result = normalise_analysis(out, CLOTHING)
    item = result["requirements"][0]
    assert item["status"] == "unclear" and item["review"]
    assert result["validation"]["unsupportedDowngraded"] == 1


def test_missing_item_already_in_request_is_flagged_for_review():
    out = clothing_output_as_seen_live()
    out["requirements"] = [req("r1", "missing", "design", "Attractive and affordable")]
    item = next(r for r in normalise_analysis(out, CLOTHING)["requirements"] if r["title"] == "Attractive and affordable")
    assert "already mention" in item["review"]
    # Round 3 (final review): a goal the request states plainly is confirmed from its own words instead of being
    # shown as missing, whichever provider left it out.
    out["requirements"] = [req("r1", "missing", "goal", "Clothing business website")]
    goal = [r for r in normalise_analysis(out, CLOTHING)["requirements"] if r["category"] == "goal"]
    assert [(g["status"], g["evidence"]) for g in goal] == [("confirmed", ["I need a website for my clothing business"])]


@pytest.mark.parametrize("category, quote, vague", [
    ("budget", "Our budget is limited", True),
    ("budget", "Budget is ₹40,000", False),
    ("timeline", "Complete it ASAP", True),
    ("timeline", "launch by 15 March", False),
    ("timeline", "within two weeks", False),
    ("design", "a modern website", True),
    ("design", "must look good on mobile phones", False),
    ("design", "modern look using our navy and gold logo colours", False),
    ("goal", "website for my clothing business", False),
])
def test_vagueness_rules(category, quote, vague):
    assert bool(quality.vague_reason(category, "x", [quote])) is vague


@pytest.mark.parametrize("request_text, relevant, not_relevant", [
    ("Design a logo for my cafe. It should feel warm and friendly.", {"design"}, {"pages", "technical", "payment"}),
    ("I need an Android app for my gym members to view class times.", {"technical"}, {"pages", "payment"}),
    ("An online store where customers can buy handmade soap.", {"pages", "technical", "payment"}, set()),
])
def test_relevant_categories(request_text, relevant, not_relevant):
    got = quality.relevant_categories(request_text, [])
    assert relevant <= got and not (not_relevant & got)


@pytest.mark.parametrize("text, title, excluded", [
    ("No online payments please.", "Online payment gateway", True),
    ("We don't need a blog.", "Blog section", True),
    ("A blog is not needed.", "Blog section", True),
    ("I have no idea which pages we need.", "Pages needed", False),
    ("I'm not sure about the pages yet.", "Pages needed", False),
    ("No rush on the timeline.", "Contact form", False),
])
def test_exclusion_detection(text, title, excluded):
    assert quality.excluded_by_request(text, title) is excluded
