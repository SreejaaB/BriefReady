"""Evidence validation: every quote must exist in the original request.

A quote is accepted only if it can be located in the request. Small copying
differences (extra spaces, curly vs straight quotes, letter case) are tolerated
when locating it, but the quote returned is always the exact substring of the
request, so the frontend can highlight it word-for-word.
"""

_CHAR_MAP = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-"})
_STRIP = " \t\r\n\"'‘’“”"


def _normalise_with_map(text):
    """Collapse whitespace and unify quote characters, keeping an index map."""
    out, index = [], []
    prev_space = False
    for i, ch in enumerate(text.translate(_CHAR_MAP)):
        if ch.isspace():
            if prev_space:
                continue
            out.append(" ")
            prev_space = True
        else:
            out.append(ch)
            prev_space = False
        index.append(i)
    return "".join(out), index


def locate_quote(request, quote, *, min_length=3):
    """Return the exact substring of `request` matching `quote`, or None."""
    if not isinstance(quote, str):
        return None
    quote = quote.strip(_STRIP)
    if len(quote) < min_length:
        return None
    if quote in request:
        return quote
    norm_req, index = _normalise_with_map(request)
    norm_quote, _ = _normalise_with_map(quote)
    norm_quote = norm_quote.strip()
    for haystack, needle in ((norm_req, norm_quote), (norm_req.lower(), norm_quote.lower())):
        pos = haystack.find(needle)
        if pos != -1:
            start = index[pos]
            end = index[pos + len(needle) - 1] + 1
            return request[start:end]
    return None


def verify_quotes(request, quotes, *, max_quotes=3):
    """Return (verified_quotes, rejected_count). Duplicates are removed."""
    verified, rejected = [], 0
    for q in quotes or []:
        exact = locate_quote(request, q)
        if exact is None:
            rejected += 1
        elif exact not in verified:
            verified.append(exact)
    return verified[:max_quotes], rejected
