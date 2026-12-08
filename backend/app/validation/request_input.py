"""Validation of the incoming client request."""

import re

from ..errors import InvalidRequestError, RequestTooLongError

# Control characters except tab, line feed and carriage return.
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def validate_request_text(value, *, min_chars, max_chars):
    """Return the request text to analyse, or raise a safe error."""
    if value is None:
        raise InvalidRequestError("Missing field 'request'.")
    if not isinstance(value, str):
        raise InvalidRequestError("Field 'request' must be a string.")
    text = _CONTROL_CHARS.sub("", value)
    if len(text) > max_chars:
        raise RequestTooLongError(f"The request is too long. The limit is {max_chars:,} characters.")
    if len(text.strip()) == 0:
        raise InvalidRequestError("Paste a client request to analyse.")
    if len(text.strip()) < min_chars:
        raise InvalidRequestError(f"The request is too short to analyse (minimum {min_chars} characters).")
    return text
