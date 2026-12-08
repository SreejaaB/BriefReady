from app.validation.evidence import locate_quote, verify_quotes

TEXT = "I need a modern website.\nComplete it  ASAP, please ‘soon’."


def test_exact_match():
    assert locate_quote(TEXT, "modern website") == "modern website"


def test_whitespace_case_and_quote_differences_return_exact_text():
    assert locate_quote(TEXT, "complete it ASAP") == "Complete it  ASAP"
    assert locate_quote(TEXT, "website. Complete") == "website.\nComplete"
    assert locate_quote(TEXT, "'soon'") == "soon"
    assert locate_quote(TEXT, "please 'soon") == "please ‘soon"


def test_invented_or_trivial_quotes_rejected():
    assert locate_quote(TEXT, "within 7 days") is None
    assert locate_quote(TEXT, "I") is None
    assert locate_quote(TEXT, None) is None


def test_verify_quotes_dedupes_and_counts():
    verified, rejected = verify_quotes(TEXT, ["modern website", "Modern Website", "fake quote here"])
    assert verified == ["modern website"]
    assert rejected == 1
