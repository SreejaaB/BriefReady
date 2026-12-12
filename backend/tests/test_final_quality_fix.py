"""Regression tests for the final pre-deployment quality fix (2026-12-08).

Covers the false "unclear" downgrades seen in manual live testing, project-type-aware briefs,
questions about information already given, and completeness on the corrected classifications.
"""

import pytest

from app.validation import quality
from app.validation.normalize import normalise_analysis

STYLE = "Use a white background, black text and Arial font."
ACCEPT = ("The website will be considered complete when all five pages work, appointment booking and email "
          "confirmation are tested successfully, and the website works on mobile and desktop browsers.")


def out(*requirements, conflicts=(), questions=()):
    reqs = []
    for n, r in enumerate(requirements, start=1):
        status, category, title, evidence = r[:4]
        detail = r[4] if len(r) > 4 else title
        reqs.append({"id": f"r{n}", "status": status, "category": category, "title": title, "detail": detail, "evidence": list(evidence)})
    return {"projectTitle": "Test", "requirements": reqs, "conflicts": list(conflicts), "questions": list(questions), "checklist": []}


def item(result, title):
    return next(r for r in result["requirements"] if r["title"] == title)


def comp(result):
    return {c["id"]: c["status"] for c in result["completeness"]}


# ---- 1. Explicit styling stays confirmed, whatever the heading ----
@pytest.mark.parametrize("title, detail", [
    ("Specific visual styling", "White background, black text and Arial font."),
    ("Specific visual styling", "Specific visual styling"),   # no useful description at all
    ("Visual styling", ""),
    ("Colour scheme and typography", ""),
    ("Brand colours and font", ""),
])
def test_explicit_styling_stays_confirmed(title, detail):
    r = normalise_analysis(out(("confirmed", "design", title, [STYLE], detail or title)), "We need a website. " + STYLE)
    assert item(r, title)["status"] == "confirmed"
    assert r["validation"]["unsupportedDowngraded"] == 0


def test_colour_named_in_title_must_match_quote():
    r = normalise_analysis(out(("confirmed", "design", "Blue colour theme", [STYLE])), "We need a website. " + STYLE)
    assert item(r, "Blue colour theme")["status"] == "unclear"


def test_generic_title_with_unrelated_quote_is_still_rejected():
    req = "We need a website for our dental clinic."
    r = normalise_analysis(out(("confirmed", "design", "Specific visual styling", ["We need a website for our dental clinic."])), req)
    assert item(r, "Specific visual styling")["status"] == "unclear"


# ---- 2. Measurable acceptance criteria stay confirmed ----
@pytest.mark.parametrize("title", ["Completion criteria", "Defined acceptance criteria", "Project sign-off conditions", "Acceptance testing"])
def test_measurable_acceptance_criteria_stay_confirmed(title):
    r = normalise_analysis(out(("confirmed", "acceptance", title, [ACCEPT])), ACCEPT)
    assert item(r, title)["status"] == "confirmed"
    assert comp(r)["acceptance"] == "covered"


def test_no_question_about_completion_when_criteria_are_given():
    r = normalise_analysis(out(("confirmed", "acceptance", "Completion criteria", [ACCEPT]),
                               ("missing", "acceptance", "Acceptance criteria", [])), ACCEPT)
    assert not [x for x in r["requirements"] if x["status"] == "missing" and x["category"] == "acceptance"]
    asked = {i for q in r["questions"] for i in q["relatedIds"]}
    assert not any(x["category"] == "acceptance" for x in r["requirements"] if x["id"] in asked)
    assert r["validation"]["answeredRemoved"] == 1


# ---- 3. Subjective wishes stay unclear; numbers that contradict the quote are rejected ----
@pytest.mark.parametrize("category, title, quote", [
    ("design", "Attractive design", "Make it attractive."),
    ("design", "Luxurious look", "It should feel luxurious."),
    ("design", "Modern design", "Make it modern."),
    ("budget", "Affordable price", "Keep it affordable."),
    ("timeline", "Fast delivery", "We need it ASAP."),
])
def test_subjective_wishes_stay_unclear(category, title, quote):
    r = normalise_analysis(out(("confirmed", category, title, [quote])), "A website. " + quote)
    assert item(r, title)["status"] == "unclear"


def test_quantity_that_contradicts_the_quote_is_rejected():
    req = "We need a 5-page website."
    r = normalise_analysis(out(("confirmed", "pages", "10 product pages", ["We need a 5-page website"])), req)
    assert item(r, "10 product pages")["status"] == "unclear"
    r = normalise_analysis(out(("confirmed", "pages", "Five pages", ["We need a 5-page website"])), req)
    assert item(r, "Five pages")["status"] == "confirmed"


# ---- 4. Mixed statements keep the concrete part ----
def test_mixed_requirement_keeps_concrete_part_and_flags_only_the_subjective_word():
    req = "A website for my cafe. Make it modern with our blue and white brand colours."
    quote = "Make it modern with our blue and white brand colours"
    r = normalise_analysis(out(("confirmed", "design", "Blue and white brand colours", [quote])), req)
    assert item(r, "Blue and white brand colours")["status"] == "confirmed"
    derived = [x for x in r["requirements"] if x["status"] == "unclear"]
    assert len(derived) == 1 and "modern" in derived[0]["title"].lower() and derived[0]["evidence"] == [quote]
    assert comp(r)["design"] == "partial"
    assert any(derived[0]["id"] in q["relatedIds"] for q in r["questions"])
    assert "Blue and white brand colours" in {f["id"]: f["value"] for f in r["brief"]}["design"]


def test_mixed_split_is_not_duplicated_when_the_ai_already_flagged_the_word():
    req = "A website for my cafe. Make it modern with our blue and white brand colours."
    quote = "Make it modern with our blue and white brand colours"
    r = normalise_analysis(out(("confirmed", "design", "Blue and white brand colours", [quote]),
                               ("unclear", "design", "Modern look", ["Make it modern"])), req)
    assert len([x for x in r["requirements"] if x["status"] == "unclear"]) == 1


# ---- 5. Preferences stay preferences ----
def test_stated_preference_is_marked_not_mandatory():
    req = "A website for my bakery. Ideally use the Arial font."
    r = normalise_analysis(out(("confirmed", "design", "Arial font", ["Ideally use the Arial font."])), req)
    it = item(r, "Arial font")
    assert it["status"] == "confirmed" and it["preference"] is True
    brief = {f["id"]: f for f in r["brief"]}
    assert brief["preferences"]["label"] == "Preferences (optional)"
    assert "• Arial font:" in brief["preferences"]["value"]
    assert "Arial" not in brief.get("design", {"value": ""})["value"]  # not listed as a must


# ---- 6. Project-type-aware briefs ----
PUREGLOW = ("PureGlow is a new skincare brand. We need a logo design with three initial logo concepts, packaging designs "
            "for our three products and ten Instagram promotional posts. Budget is ₹80,000 and the deadline is 15 February.")


def pureglow_result():
    return normalise_analysis(out(
        ("confirmed", "goal", "Logo design for PureGlow", ["We need a logo design"]),
        ("confirmed", "design", "Three initial logo concepts", ["three initial logo concepts"]),
        ("confirmed", "features", "Packaging for three products", ["packaging designs for our three products"]),
        ("confirmed", "other", "Ten Instagram posts", ["ten Instagram promotional posts"]),
        ("confirmed", "budget", "Budget ₹80,000", ["Budget is ₹80,000"]),
        ("confirmed", "timeline", "Deadline 15 February", ["the deadline is 15 February"]),
    ), PUREGLOW)


def test_branding_brief_has_no_website_sections_and_keeps_every_deliverable():
    r = pureglow_result()
    brief = {f["id"]: f for f in r["brief"]}
    assert "pages" not in brief and "technical" not in brief and "payment" not in brief
    assert brief["features"]["label"] == "Confirmed deliverables"
    text = "\n".join(f["value"] for f in r["brief"])
    for r_ in r["requirements"]:
        if r_["status"] == "confirmed":
            assert f"• {r_['title']}:" in text, r_["title"]


def test_branding_completeness_ignores_software_categories_and_can_reach_100():
    r = pureglow_result()
    c = comp(r)
    for cat in ("pages", "technical", "payment"):
        assert c[cat] == "not_applicable"
    assert c["features"] == "covered"  # it applies because a deliverable was filed there


def test_branding_without_feature_items_does_not_list_features():
    r = normalise_analysis(out(("confirmed", "goal", "Logo design", ["We need a logo design"])), PUREGLOW)
    assert comp(r)["features"] == "not_applicable"
    assert "features" not in {f["id"] for f in r["brief"]}


def test_systems_and_apps_still_have_features():
    assert "features" in quality.relevant_categories("We need a booking system for our clinic.", [])
    assert "features" in quality.relevant_categories("Build me an Android app.", [])


def test_single_page_website_uses_sections():
    req = "I need a one-page website for my studio with a hero, services and contact section."
    r = normalise_analysis(out(("confirmed", "goal", "One-page studio website", ["I need a one-page website for my studio"]),
                               ("missing", "pages", "Section list", [])), req)
    brief = {f["id"]: f for f in r["brief"]}
    assert brief["pages"]["label"].startswith("Page sections")
    section = item(r, "Section list")["id"]
    q = next(q for q in r["questions"] if section in q["relatedIds"])
    assert "sections" in q["question"]
    multi = normalise_analysis(out(("confirmed", "goal", "Website", ["I need a website"])), "I need a website with 5 pages.")
    assert {f["id"]: f for f in multi["brief"]}["pages"]["label"] == "Pages"


# ---- 7. Questions: nothing about information already given; zero allowed ----
def test_no_brand_colour_question_when_colours_are_given_but_logo_is_still_asked():
    req = "We need a website. " + STYLE
    r = normalise_analysis(out(("confirmed", "design", "Colours and font", [STYLE]),
                               ("missing", "design", "Brand colours", []),
                               ("missing", "design", "Hex colour codes", []),
                               ("missing", "design", "Logo", [])), req)
    missing = [x["title"] for x in r["requirements"] if x["status"] == "missing" and x["category"] == "design"]
    assert missing == ["Logo"]


FULL = ("We are Bright Smile Dental. We need a 5-page website: Home, Services, About, Team and Contact. Patients "
        "request appointments through a form that emails our reception. Our budget is ₹60,000 and we launch on "
        "30 January. We will provide all photos and text. " + STYLE + " Host it on our existing GoDaddy account. " + ACCEPT)


def test_fully_specified_request_gets_zero_questions_and_100_percent():
    r = normalise_analysis(out(
        ("confirmed", "goal", "Dental clinic website", ["We are Bright Smile Dental."]),
        ("confirmed", "pages", "Five specific pages", ["Home, Services, About, Team and Contact."]),
        ("confirmed", "features", "Appointment request form", ["Patients request appointments through a form that emails our reception."]),
        ("confirmed", "budget", "Budget ₹60,000", ["Our budget is ₹60,000"]),
        ("confirmed", "timeline", "Launch on 30 January", ["we launch on 30 January"]),
        ("confirmed", "content", "Client provides content", ["We will provide all photos and text."]),
        ("confirmed", "design", "Specific visual styling", [STYLE]),
        ("confirmed", "technical", "GoDaddy hosting", ["Host it on our existing GoDaddy account."]),
        ("confirmed", "acceptance", "Completion criteria", [ACCEPT]),
    ), FULL)
    assert all(x["status"] == "confirmed" for x in r["requirements"])
    assert r["questions"] == []
    scored = [c for c in r["completeness"] if c["status"] != "not_applicable"]
    assert scored and all(c["status"] == "covered" for c in scored)
    assert comp(r)["payment"] == "not_applicable"


# ---- 8. Confirmed items inside a partly conflicting category ----
BAKERY = ("I run a bakery. Payment should be cash on pickup only, but customers must be able to pay online by card. "
          "We also accept UPI at the counter.")


def test_confirmed_payment_item_survives_a_conflict_in_the_same_category():
    conflict = {"id": "x1", "category": "payment", "title": "Payment method", "explanation": "Cash only vs card.",
                "evidence": ["cash on pickup only", "pay online by card"], "question": "Cash, card or both?"}
    r = normalise_analysis(out(("confirmed", "goal", "Bakery website", ["I run a bakery."]),
                               ("confirmed", "payment", "UPI at the counter", ["We also accept UPI at the counter."]),
                               ("confirmed", "payment", "Cash on pickup", ["cash on pickup only"]),
                               conflicts=[conflict]), BAKERY)
    assert item(r, "UPI at the counter")["status"] == "confirmed"
    # This one IS the contradiction. Round 3: instead of a separate unclear item it is merged into the
    # conflict, which keeps both quotes and the question, so it is out of the confirmed scope on every run.
    assert not any(x["title"] == "Cash on pickup" for x in r["requirements"])
    assert r["validation"]["conflictMerged"] == 1
    payment = {f["id"]: f["value"] for f in r["brief"]}["payment"]
    assert "UPI at the counter" in payment and "conflicting information" in payment
    assert comp(r)["payment"] == "conflict"


def test_item_touching_the_edge_of_a_conflict_quote_stays_confirmed():
    req = "Keep it around 3 pages. We would also like separate pages for cakes, breads, cookies, custom cake orders and a blog."
    conflict = {"id": "x1", "category": "pages", "title": "Number of pages", "explanation": "3 vs 5+.",
                "evidence": ["around 3 pages", "separate pages for cakes, breads"], "question": "How many pages?"}
    r = normalise_analysis(out(("confirmed", "features", "Custom cake orders", ["custom cake orders"]), conflicts=[conflict]), req)
    assert item(r, "Custom cake orders")["status"] == "confirmed"


# ---- 9. The evaluation script never overwrites the person's existing results ----
def test_simulated_evaluation_does_not_overwrite_existing_results(tmp_path, monkeypatch):
    import scripts.evaluate as ev
    monkeypatch.chdir(tmp_path)
    (tmp_path / "eval_results.json").write_text('{"live": "keep me"}', encoding="utf-8")
    ev.main(["--case", "detailed-dental"])
    assert (tmp_path / "eval_results.json").read_text(encoding="utf-8") == '{"live": "keep me"}'
    assert (tmp_path / "eval_results_simulated.json").exists()
