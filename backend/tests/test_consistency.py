"""The brief, completeness, questions and checklist always agree with the validated requirements.

These sections are rebuilt by the server from the evidence-checked items, so a
provider (Gemini or Groq) cannot introduce unsupported details through them.
"""

from tests.helpers import SAMPLE_REQUEST, good_model_output


def analyse(make_client, output=None):
    client, _ = make_client(output=output or good_model_output())
    res = client.post("/api/analyze", json={"request": SAMPLE_REQUEST})
    assert res.status_code == 200
    return res.get_json()


def test_brief_lists_every_confirmed_requirement_with_its_quote(make_client):
    body = analyse(make_client)
    brief = {f["id"]: f["value"] for f in body["brief"]}
    text = "\n".join(brief.values())
    for r in body["requirements"]:
        if r["status"] == "confirmed":
            line = next(l for l in text.splitlines() if l.startswith(f"• {r['title']}:"))
            for quote in r["evidence"]:  # every supporting quote, not only the first
                assert f"“{quote}”" in line
    assert brief["overview"] == "• Bakery website: A website for the Sweet Crumbs bakery. (“website for my bakery”)"
    assert brief["features"] == "• Online ordering: “with online ordering”; “place orders for pickup from our shop”"
    assert brief["design"].startswith("• Mobile friendly: Works on phones. (“must look good on mobile phones”)")


def test_brief_never_includes_unclear_missing_or_invented_details(make_client):
    body = analyse(make_client)
    brief = {f["id"]: f["value"] for f in body["brief"]}
    assert brief["content"] == "To be confirmed"  # model wrote "Client provides photos": not in the request
    assert brief["budget"] == "To be confirmed"  # unclear only
    assert brief["timeline"] == "To be confirmed"
    assert brief["technical"] == "To be confirmed"
    assert brief["payment"] == "To be confirmed (conflicting information)"
    # Pages: the confirmed contact page is kept, the conflict is flagged.
    assert brief["pages"] == (
        "• Contact page: “contact page with our address, phone number and opening hours”\n"
        "To be confirmed (conflicting information)"
    )
    text = "\n".join(brief.values())
    for r in body["requirements"]:
        if r["status"] != "confirmed":
            assert r["title"] not in text


def test_brief_marks_partly_confirmed_categories(make_client):
    out = good_model_output()
    out["requirements"].append({"id": "r9", "status": "unclear", "category": "design", "title": "Modern style",
                                "detail": "Vague.", "reason": "Subjective.", "evidence": ["modern website"]})
    brief = {f["id"]: f["value"] for f in analyse(make_client, out)["brief"]}
    assert brief["design"] == ("• Mobile friendly: Works on phones. (“must look good on mobile phones”)\n"
                               "Other details to be confirmed")


def test_brief_has_a_field_for_every_requirement_category(make_client):
    out = good_model_output()
    out["requirements"].append({"id": "r9", "status": "confirmed", "category": "other", "title": "Anniversary sale",
                                "detail": "Sale event.", "evidence": ["our anniversary sale"]})
    brief = {f["id"]: f["value"] for f in analyse(make_client, out)["brief"]}
    assert brief["other"] == "• Anniversary sale: Sale event. (“our anniversary sale”)"


def test_completeness_is_built_from_validated_items(make_client):
    out = good_model_output()
    out["completeness"] = [{"id": "budget", "status": "covered", "note": "Fully agreed."}]  # ignored
    comp = {c["id"]: c for c in analyse(make_client, out)["completeness"]}
    assert list(comp) == ["goal", "features", "pages", "design", "content", "timeline", "budget", "payment",
                          "technical", "acceptance"]
    assert comp["goal"] == {"id": "goal", "label": "Project goal", "status": "covered", "note": "Confirmed: Bakery website."}
    assert comp["budget"]["status"] == "partial" and comp["budget"]["note"] == "Unclear: Budget."
    assert comp["pages"]["status"] == "conflict"
    assert comp["pages"]["note"] == "Conflicting: Number of pages. Confirmed: Contact page."
    assert comp["content"] == {"id": "content", "label": "Content responsibility", "status": "missing",
                               "note": "Missing: Content and photos."}
    # Nothing was said about hosting: it is listed as a missing item (and asked), never a silent gap.
    assert comp["technical"]["status"] == "missing" and comp["technical"]["note"] == "Missing: Domain and hosting."


def test_mobile_item_filed_under_hosting_moves_to_design(make_client):
    """Live bug: "Domain and hosting" showed a mobile responsiveness note."""
    out = good_model_output()
    out["requirements"][3]["category"] = "technical"  # "Mobile friendly" put in the wrong category
    out["requirements"].append({"id": "r9", "status": "unclear", "category": "technical", "title": "Domain name",
                                "detail": "Domain for the site.", "reason": "Not named.", "evidence": ["a modern website"]})
    body = analyse(make_client, out)
    mobile = next(r for r in body["requirements"] if r["title"] == "Mobile friendly")
    assert mobile["category"] == "design"
    comp = {c["id"]: c for c in body["completeness"]}
    assert "Mobile" not in comp["technical"]["note"]
    assert comp["technical"]["note"] == "Unclear: Domain name."
    assert comp["design"]["note"] == "Confirmed: Mobile friendly."


def test_questions_cover_every_open_item_and_nothing_else(make_client):
    body = analyse(make_client)
    open_ids = {r["id"] for r in body["requirements"] if r["status"] != "confirmed"} | {c["id"] for c in body["conflicts"]}
    confirmed = {r["id"] for r in body["requirements"] if r["status"] == "confirmed"}
    related = {rid for q in body["questions"] for rid in q["relatedIds"]}
    assert related == open_ids
    assert not related & confirmed
    assert [q["id"] for q in body["questions"]] == [f"q{n}" for n in range(1, len(body["questions"]) + 1)]
    # Priority is set from what the answer affects: scope, cost and time are high; content and sign-off medium.
    priority = {q["question"]: q["priority"] for q in body["questions"]}
    assert priority["What is the exact deadline?"] == "high"
    assert priority["What budget range do you have?"] == "high"
    assert priority["Card online, cash at pickup, or both?"] == "high"
    assert priority["Who provides photos?"] == "medium"
    assert [q["priority"] for q in body["questions"]] == sorted(
        (q["priority"] for q in body["questions"]), key=["high", "medium", "low"].index)
    by_text = {q["question"]: q for q in body["questions"]}
    assert by_text["Who provides photos?"]["relatedIds"] == ["m1"]  # unknown id "zz9" dropped
    assert by_text["Which pages are needed at launch?"]["relatedIds"] == ["x2"]  # added from the conflict
    # Round 3 Improvement 3: the template names what is being made (a website here), not "the work".
    assert by_text["How will you decide that the website is complete and approved?"]["relatedIds"] == ["m2"]  # added
    assert by_text["Do you already have a domain name and hosting, or should we arrange them?"]["relatedIds"] == ["m3"]
    # Round 3 Improvement 3: the second unlisted timeline statement (u4) asks for the same decision as the
    # deadline question, so it is linked to that question instead of getting a second timeline question.
    assert by_text["What is the exact deadline?"]["relatedIds"] == ["u1", "u4"]
    assert body["validation"]["questionsAdded"] == 4  # conflict x2, gaps m2 and m3, and the unlisted design statement


def test_questions_about_confirmed_items_only_are_dropped(make_client):
    out = good_model_output()
    out["questions"].append({"priority": "high", "question": "Do you want online ordering?", "impact": "x",
                             "relatedIds": ["r2"]})
    out["questions"].append({"priority": "high", "question": "Anything else?", "impact": "x", "relatedIds": []})
    texts = [q["question"] for q in analyse(make_client, out)["questions"]]
    assert "Do you want online ordering?" not in texts
    assert "Anything else?" not in texts


def test_downgraded_item_gets_a_question(make_client):
    out = good_model_output()
    out["requirements"][1]["evidence"] = ["online ordering with drone delivery"]  # fabricated quote
    body = analyse(make_client, out)
    item = next(r for r in body["requirements"] if r["title"] == "Online ordering")
    assert item["status"] == "unclear"
    assert any(item["id"] in q["relatedIds"] for q in body["questions"])
    assert "Online ordering" not in "\n".join(f["value"] for f in body["brief"])


def test_checklist_covers_every_confirmed_item_only(make_client):
    body = analyse(make_client)
    confirmed = {r["id"] for r in body["requirements"] if r["status"] == "confirmed"}
    tasks = body["checklist"]
    texts = [d["text"] for d in tasks]
    assert "Plan launch before the deadline" not in texts  # linked to an unclear item
    assert texts[:2] == ["Implement online ordering for pickup", "Make all pages mobile friendly"]
    # Added tasks use the wording of their category (a page is built, not "delivered").
    assert {"Deliver: Bakery website", "Build the agreed pages: Contact page"} <= set(texts)
    assert {rid for d in tasks for rid in d["requirementIds"]} == confirmed
    assert [d["id"] for d in tasks] == [f"d{n}" for n in range(1, len(tasks) + 1)]
