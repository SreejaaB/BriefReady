"""Stage 5: regression tests for the five wording and brief bugs found in final testing. No test calls a real AI.

Each bug is tested on the request it was found with and on at least one other request, so the fix is
a general rule and not a match for one example.
"""

from app.validation import scope
from app.validation.normalize import normalise_analysis


def R(i, status, cat, title, ev=(), detail=None):
    return {"id": i, "status": status, "category": cat, "title": title, "detail": detail or title, "evidence": list(ev)}


def Q(text, rel, impact="Changes the scope of the work.", pr="high"):
    return {"priority": pr, "question": text, "impact": impact, "relatedIds": list(rel)}


def analyse(request, reqs, questions=(), checklist=()):
    raw = {"projectTitle": "Test", "requirements": list(reqs), "conflicts": [], "questions": list(questions),
           "checklist": list(checklist)}
    result = normalise_analysis(raw, request)
    assert result["validation"]["consistencyIssues"] == []
    return result


def questions(result):
    return [q["question"] for q in result["questions"]]


def question_for(result, title):
    """The question asked about the item with this title (ids are renumbered by the server)."""
    rid = next(r["id"] for r in result["requirements"] if r["title"] == title)
    return next(q["question"] for q in result["questions"] if rid in q["relatedIds"])


LEAF = "We are opening a tea shop called Leaf & Ladle and need a new logo. We like earthy colours. Budget ₹15,000."


def leaf_items():
    return [R("c1", "confirmed", "goal", "New logo for tea shop",
              ["We are opening a tea shop called Leaf & Ladle and need a new logo."]),
            R("c2", "confirmed", "budget", "Budget limit", ["Budget ₹15,000."]),
            R("u1", "unclear", "design", "Earthy colours preference", ["We like earthy colours."]),
            R("m1", "missing", "timeline", "Timeline"),
            R("m2", "missing", "content", "Content responsibility")]


# ---------------------------------------------------------------- B1. actionable checklist tasks
def test_b1_budget_task_is_actionable_and_names_the_amount():
    result = analyse(LEAF, leaf_items(), checklist=[{"text": "Design a new logo for Leaf & Ladle", "requirementIds": ["c1"]}])
    texts = [t["text"] for t in result["checklist"]]
    assert "Deliver: Budget limit" not in texts
    assert "Plan and price the work within the agreed budget: Budget of ₹15,000" in texts
    assert not any(t.startswith("Deliver: Budget") for t in texts)


def test_b1_other_constraints_get_their_category_wording_in_the_first_analysis():
    request = "I need a 4-page website for my bakery by 30 March 2027. Our budget is around $900. Use navy and gold."
    result = analyse(request, [
        R("c1", "confirmed", "goal", "Bakery website", ["I need a 4-page website for my bakery"]),
        R("c2", "confirmed", "timeline", "Launch by 30 March 2027", ["by 30 March 2027"]),
        R("c3", "confirmed", "budget", "Project budget", ["Our budget is around $900."]),
        R("c4", "confirmed", "design", "Navy and gold colours", ["Use navy and gold."]),
    ])
    texts = [t["text"] for t in result["checklist"]]
    assert "Schedule the work to meet: Launch by 30 March 2027" in texts
    assert any(t.startswith("Plan and price the work within the agreed budget: Budget of about $900") for t in texts)
    assert "Apply the agreed style: Navy and gold colours" in texts
    assert not any(t.startswith("Deliver:") and ("budget" in t.lower() or "March" in t) for t in texts)
    # Ids stay as before in the first analysis.
    assert [t["id"] for t in result["checklist"]] == [f"d{n}" for n in range(1, len(texts) + 1)]


# ---------------------------------------------------------------- B2. no questions about a stated name
def test_b2_logo_content_question_does_not_ask_for_a_stated_business_name():
    result = analyse(LEAF, leaf_items())
    content_q = question_for(result, "Content responsibility")
    assert "business name" not in content_q.lower()
    assert "tagline" in content_q.lower()


def test_b2_unnamed_logo_job_still_asks_for_the_name():
    result = analyse("We need a new logo for our tea shop. Budget ₹15,000.", [
        R("c1", "confirmed", "goal", "New logo", ["We need a new logo for our tea shop."]),
        R("m2", "missing", "content", "Content responsibility")])
    assert "business name" in question_for(result, "Content responsibility").lower()


def test_b2_ai_questions_and_items_asking_for_a_stated_name_are_replaced_or_dropped():
    request = "We are Bright Smile Dental. We need a new logo and business cards. Budget ₹25,000."
    result = analyse(request, [
        R("c1", "confirmed", "goal", "Logo and business cards", ["We need a new logo and business cards."]),
        R("m1", "missing", "other", "Business name"),
        R("m2", "missing", "content", "Content responsibility")],
        [Q("What is your business name?", ["m1"]), Q("Who will provide the company name and tagline?", ["m2"])])
    assert not any("name" in q.lower() and "tagline" not in q.lower() for q in questions(result))
    assert not any(scope.asks_for_name(q) for q in questions(result))
    assert not any(r["title"] == "Business name" for r in result["requirements"])


def test_b2_name_detection_needs_an_actual_name():
    assert scope.names_business("a tea shop called Leaf & Ladle")
    assert scope.names_business("We are Bright Smile Dental.")
    assert scope.names_business("Our cafe is named “Bloom”.")
    assert not scope.names_business("We are opening a tea shop and need a logo.")
    assert not scope.names_business("We are a new interior design studio.")
    assert not scope.names_business("I was called by a friend about a website.")


# ---------------------------------------------------------------- B3. quotes only on related questions
GYM = ("We want an Android and iOS app for our gym members to book classes, see the timetable and get workout "
       "reminders. Members should pay for memberships in the app. Budget is ₹3,00,000.")


def test_b3_a_quote_the_ai_attached_to_the_wrong_item_is_not_quoted():
    result = analyse(GYM, [
        R("c1", "confirmed", "goal", "Gym member app", [GYM.split(". ")[0] + "."]),
        R("c2", "confirmed", "budget", "Project budget", ["Budget is ₹3,00,000."]),
        R("u1", "unclear", "features", "Class booking", ["Members should pay for memberships in the app."],
          detail="Members can book classes through the app")])
    text = question_for(result, "Class booking")
    assert "Members should pay" not in text
    assert "class booking" in text.lower()


def test_b3_a_stated_figure_is_confirmed_not_asked_for_again():
    video = "Make a 60 second promo video for our bakery's Instagram. We want it to feel warm and fun."
    result = analyse(video, [
        R("c1", "confirmed", "goal", "Create promo video", ["Make a 60 second promo video for our bakery's Instagram."]),
        R("u1", "unclear", "features", "Video length", ["60 second"], detail="The video must be exactly 60 seconds long.")])
    text = question_for(result, "Video length")
    assert "Which features must be included at launch" not in text
    assert "final" in text and "video length" in text

    flyers = "Need 500 flyers and 200 posters for our yoga studio's summer offer."
    result = analyse(flyers, [
        R("u1", "unclear", "goal", "Print marketing materials", [flyers]),
        R("u2", "unclear", "other", "Print quantities", [flyers], detail="500 flyers and 200 posters")])
    text = question_for(result, "Print quantities")
    assert "tell us more about" not in text.lower()
    assert "final" in text and "print quantities" in text
    goal = question_for(result, "Print marketing materials")
    assert "Who is the printed items" not in goal and "should it achieve" not in goal


def test_b3_project_types_without_features_wording_get_their_own():
    for request, expected in [
        ("Make a 60 second promo video for our bakery.", "What must the video show or include?"),
        ("Need 500 flyers for our yoga studio.", "What must the printed items include?"),
        ("Run Instagram posts and Google ads for our gym.", "Which channels and kinds of post should the campaign include?"),
    ]:
        profile = scope.project_profile(request)
        assert scope.question_template("features", profile) == expected
    assert scope.question_template("features", scope.project_profile("I need a website for my shop.")) == \
        "Which features must be included at launch?"


# ---------------------------------------------------------------- B4. a stated budget is not asked for again
def test_b4_a_monthly_budget_is_not_asked_for_as_a_range():
    request = "Run Instagram posts and Google ads for our gym for 3 months to get more sign-ups. Monthly budget is ₹20,000."
    result = analyse(request, [
        R("c1", "confirmed", "goal", "Increase gym sign-ups", ["Run Instagram posts and Google ads for our gym for 3 months to get more sign-ups."]),
        R("u1", "unclear", "budget", "Monthly ad budget", ["Monthly budget is ₹20,000."])],
        [Q("What is your budget?", ["u1"])])
    text = question_for(result, "Monthly ad budget")
    assert "budget range" not in text and "What is your budget" not in text
    assert "₹20,000" in text  # the client's own words are quoted
    assert "full budget" in text


def test_b4_a_vague_budget_with_no_amount_still_asks_for_a_range():
    request = "I need a website for my clothing business. Make it attractive and affordable."
    result = analyse(request, [
        R("c1", "confirmed", "goal", "Clothing website", ["I need a website for my clothing business."]),
        R("u1", "unclear", "budget", "Affordable budget", ["Make it attractive and affordable."])])
    assert "budget range" in question_for(result, "Affordable budget")


# ---------------------------------------------------------------- B5. "logo" is not a style in the brief
def test_b5_brief_design_section_does_not_quote_the_logo_request_as_style():
    result = analyse(LEAF, leaf_items())
    design = next((f["value"] for f in result["brief"] if f["id"] == "design"), "")
    assert "need a new logo" not in design


def test_b5_colours_stated_inside_a_logo_request_are_still_pointed_to():
    request = "We need a new logo for our law firm in navy and gold. Budget ₹30,000."
    result = analyse(request, [
        R("c1", "confirmed", "goal", "Law firm logo", ["We need a new logo for our law firm in navy and gold."])])
    design = next(f["value"] for f in result["brief"] if f["id"] == "design")
    assert "navy and gold" in design


def test_b5_website_briefs_still_point_to_a_logo_mention():
    request = "I need a website for my bakery. Use our existing logo on every page."
    result = analyse(request, [
        R("c1", "confirmed", "goal", "Bakery website", ["I need a website for my bakery."]),
        R("c2", "confirmed", "features", "Existing logo on every page", ["Use our existing logo on every page."])])
    design = next(f["value"] for f in result["brief"] if f["id"] == "design")
    assert "existing logo" in design


# ---------------------------------------------------------------- Groq coverage: provider-independent decisions
def test_payment_rules_are_asked_even_when_another_item_carries_the_payment_quote():
    request = ("We want an Android and iOS app for our gym members to book classes and see the timetable. "
               "Members should pay for memberships in the app.")
    result = analyse(request, [
        R("c1", "confirmed", "goal", "Gym member app", ["We want an Android and iOS app for our gym members to book classes and see the timetable."]),
        R("c2", "confirmed", "payment", "In-app membership payments", ["Members should pay for memberships in the app."]),
        R("u1", "unclear", "features", "Class booking", ["Members should pay for memberships in the app."],
          detail="Members can book classes through the app")])
    assert any(r["title"] == "Payment methods" and r["status"] == "missing" for r in result["requirements"])
    assert any("pay" in q.lower() for q in questions(result))


def test_an_unknown_projects_first_question_uses_the_same_words_for_every_provider():
    request = "Design something for our launch next month. It should look premium."
    result = analyse(request, [
        R("m1", "missing", "goal", "Goal"),
        R("u1", "unclear", "design", "Look and feel", ["It should look premium."])],
        [Q("What specific item or asset should be designed for the launch?", ["m1"])])
    assert "What exactly do you need us to deliver, and where will it be used?" in questions(result)


def test_a_logo_named_under_design_does_not_settle_the_style_of_a_logo_job():
    request = ("We are a new interior design studio. We need a logo and a 5-page website: Home, Projects, Services, "
               "About, Contact. Budget ₹80,000 for both.")
    result = analyse(request, [
        R("c1", "confirmed", "goal", "Project purpose", ["We need a logo and a 5-page website"]),
        R("c2", "confirmed", "budget", "Budget limit", ["Budget ₹80,000 for both"]),
        R("c3", "confirmed", "pages", "Website pages", ["Home, Projects, Services, About, Contact"]),
        R("c4", "confirmed", "design", "Logo deliverable", ["We need a logo"])])
    design_open = [r for r in result["requirements"] if r["category"] == "design" and r["status"] != "confirmed"]
    assert design_open, "the logo style is still an open decision"
    asked = {i for q in result["questions"] for i in q["relatedIds"]}
    assert any(r["id"] in asked for r in design_open)


def test_several_features_in_one_item_each_get_their_open_rules():
    request = "We need an app where customers can book tables and order food ahead. Also loyalty points."
    result = analyse(request, [
        R("c1", "confirmed", "goal", "App purpose", [request]),
        R("c2", "confirmed", "features", "Booking, ordering and loyalty", [request])])
    titles = {r["title"] for r in result["requirements"] if r["status"] == "missing"}
    assert {"Table booking rules", "Ordering ahead details", "Loyalty points rules"} <= titles
    asked = " ".join(questions(result)).lower()
    assert "loyalty" in asked and "ahead" in asked and "table booking" in asked
