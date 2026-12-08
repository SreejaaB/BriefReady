"""Regression tests for the second live evaluation (2026-12-07, 152/155).

detailed-dental "completeness covered: pages" failed because a confirmed pages item quoted only the
list of page names ("Home, Services, About, Team and Contact."), which never says "page", so the
support check downgraded it to Unclear. The same downgrade happened (without failing a check) in
mostly-detailed-landscaping.
"""

import pytest

from app.validation import quality
from app.validation.normalize import normalise_analysis

DENTAL = ("We are Bright Smile Dental. We need a 5-page website: Home, Services, About, Team and Contact. "
          "Patients should be able to request an appointment through a form that emails our reception.")


@pytest.mark.parametrize("title, quote", [
    ("Five specific pages", "Home, Services, About, Team and Contact."),       # live dental output
    ("Four site pages", "Home, Services, Gallery and Contact"),                # live landscaping output
    ("Website sections", "About, Menu and Contact"),
])
def test_page_list_supports_pages_title(title, quote):
    assert quality.supports(title, [quote])


@pytest.mark.parametrize("title, quote", [
    ("Five specific pages", "Contact"),                     # one page name is not a list of pages
    ("Five specific pages", "Patients should be able to request an appointment"),
    ("Online store", "Home, Services, About, Team and Contact."),  # title not about pages
    ("Team photos", "Home, About and Contact"),
    ("Blog pages", "Home, About and Contact"),               # title names a page the quote does not list
])
def test_page_rule_stays_narrow(title, quote):
    assert not quality.supports(title, [quote])


def test_dental_pages_item_stays_confirmed_and_pages_covered():
    out = {"projectTitle": "Dental", "conflicts": [], "questions": [], "checklist": [], "requirements": [
        {"id": "c1", "status": "confirmed", "category": "goal", "title": "Dental practice website", "detail": "x",
         "evidence": ["We are Bright Smile Dental.", "We need a 5-page website"]},
        {"id": "u1", "status": "confirmed", "category": "pages", "title": "Five specific pages", "detail": "x",
         "evidence": ["Home, Services, About, Team and Contact."]}]}
    result = normalise_analysis(out, DENTAL)
    item = next(r for r in result["requirements"] if r["title"] == "Five specific pages")
    assert item["status"] == "confirmed" and "review" not in item
    assert result["validation"]["unsupportedDowngraded"] == 0
    pages = next(c for c in result["completeness"] if c["id"] == "pages")
    assert pages["status"] == "covered"
