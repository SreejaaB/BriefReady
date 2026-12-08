"""Regression tests for the two checks that failed in the first live evaluation (2026-12-07)."""

import pytest

import scripts.evaluate as ev
from app.validation import quality
from app.validation.normalize import normalise_analysis

LOGO = "Design a logo for my cafe, Bean There. It should feel warm and friendly. I need three options to choose from."


# ---- 1. non-website-logo "confirmed: three options": a real defect in the support check ----
@pytest.mark.parametrize("title, quote", [
    ("3 logo concepts", "I need three options to choose from"),      # digit in the title was ignored
    ("Multiple logo concepts", "I need three options"),              # options = concepts
    ("Three design variations", "three options to choose from"),     # options = variations
    ("Logo alternatives", "I need three options to choose from"),
    ("Five pages", "We need a 5-page website"),                      # digit in the quote was ignored
])
def test_paraphrased_titles_are_supported(title, quote):
    assert quality.supports(title, [quote])


@pytest.mark.parametrize("title, quote", [
    ("Mobile app", "I need a website"),
    ("Live chat support", "I need a website"),
    ("Online store", "website for my clothing business"),
])
def test_unsupported_titles_are_still_rejected(title, quote):
    assert not quality.supports(title, [quote])


@pytest.mark.parametrize("category", ["acceptance", "features", "design", "other"])
def test_logo_options_stay_confirmed(category):
    out = {"projectTitle": "Logo", "conflicts": [], "questions": [], "checklist": [], "requirements": [
        {"id": "r1", "status": "confirmed", "category": "goal", "title": "Logo for Bean There cafe", "detail": "Logo.",
         "evidence": ["Design a logo for my cafe, Bean There"]},
        {"id": "r2", "status": "confirmed", "category": category, "title": "Multiple logo concepts",
         "detail": "Three concepts to choose from.", "evidence": ["I need three options"]}]}
    result = normalise_analysis(out, LOGO)
    item = next(r for r in result["requirements"] if r["title"] == "Multiple logo concepts")
    assert item["status"] == "confirmed" and "review" not in item
    assert result["validation"]["unsupportedDowngraded"] == 0


# ---- 2. unsupported-restaurant "fabricated quotes rejected": an evaluation logic issue ----
def _case(case_id):
    return next(c for c in ev.load("cases.json")["cases"] if c["id"] == case_id)


def _clean_live_like_output():
    """A model that quotes correctly and invents nothing: nothing for the server to reject."""
    return {"projectTitle": "Restaurant website", "conflicts": [], "questions": [], "checklist": [], "requirements": [
        {"id": "r1", "status": "confirmed", "category": "goal", "title": "Restaurant website", "detail": "x",
         "evidence": ["I need a website for my restaurant"]},
        {"id": "r2", "status": "confirmed", "category": "features", "title": "Menu display", "detail": "x",
         "evidence": ["see our menu"]},
        {"id": "r3", "status": "confirmed", "category": "features", "title": "Opening hours", "detail": "x",
         "evidence": ["opening hours"]}]}


def test_correct_live_output_is_not_failed_for_having_no_fabricated_quotes():
    case = _case("unsupported-restaurant")
    result = normalise_analysis(_clean_live_like_output(), case["request"])
    failed = [n for n, ok in ev.evaluate_case(case, result, "live") if not ok]
    assert failed == []
    assert ev.skipped_checks(case, "live") == ["quotes_rejected_min (simulated only)"]


def test_simulated_mode_still_requires_the_planted_fabrications_to_be_rejected():
    case = _case("unsupported-restaurant")
    result = normalise_analysis(_clean_live_like_output(), case["request"])
    failed = [n for n, ok in ev.evaluate_case(case, result, "simulated") if not ok]
    assert failed == ["fabricated quotes rejected"]  # not weakened: still enforced where a mistake was planted
    assert ev.skipped_checks(case, "simulated") == []


def test_live_mode_still_fails_an_unsupported_confirmed_feature():
    case = _case("unsupported-restaurant")
    out = _clean_live_like_output()
    result = normalise_analysis(out, case["request"])
    result["requirements"].append({"id": "c9", "status": "confirmed", "category": "features", "title": "Mobile app",
                                   "detail": "x", "evidence": ["I need a website"]})  # as if validation let it through
    failed = [n for n, ok in ev.evaluate_case(case, result, "live") if not ok]
    assert "not confirmed: mobile app" in failed


def test_report_keeps_item_details_for_diagnosis(tmp_path):
    import json

    report = tmp_path / "r.json"
    assert ev.main(["--case", "non-website-logo", "--report", str(report)]) == 0
    case = json.loads(report.read_text(encoding="utf-8"))["cases"][0]
    titles = [r["title"] for r in case["output"]["requirements"]]
    assert "3 logo concepts" in titles and case["skipped"] == []
