"""POST /api/clarify: apply the client's answers to clarification questions."""
from flask import Blueprint, current_app, jsonify, request

from ..errors import InvalidRequestError, UnsupportedMediaTypeError
from ..services.clarifier import clarify, parse_body

clarify_bp = Blueprint("clarify", __name__)

# The body carries the request, the analysis and the answers, so it may be larger than /api/analyze's.
CLARIFY_MAX_BODY = 256 * 1024


@clarify_bp.post("/clarify")
def clarify_route():
    """Judge new or revised answers and return the updated analysis.

    Body: {"request": original text, "analysis": the analysis from /api/analyze (unchanged),
           "applied": [answers applied before, each with its "judgement"],
           "pending": [{"answerId", "questionId", "question", "relatedIds", "answer"}]}
    200: {"analysis": updated analysis, "applied": every applied answer with its judgement,
          "outcomes": {answerId: {"status", "targets", "followUp"}}, "ai": provider details or null}
    The original request is never changed; answers are kept separately as their own evidence.
    """
    request.max_content_length = CLARIFY_MAX_BODY
    if not request.is_json:
        raise UnsupportedMediaTypeError()
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise InvalidRequestError("The body must be a JSON object.")
    cfg = current_app.config
    text, base, applied, pending = parse_body(body, cfg["MAX_REQUEST_CHARS"], cfg["MIN_REQUEST_CHARS"])
    fallback = current_app.extensions["groq"] if cfg["AI_FAILOVER_ENABLED"] else None
    result = clarify(
        current_app.extensions["gemini"], fallback, text, base, applied, pending,
        deadline_seconds=cfg["ANALYSIS_DEADLINE_SECONDS"],
        primary_budget_seconds=cfg["GEMINI_BUDGET_SECONDS"],
        primary_max_attempts=cfg["GEMINI_MAX_ATTEMPTS"],
        fallback_max_attempts=cfg["GROQ_MAX_ATTEMPTS"],
    )
    response = jsonify(result)
    response.headers["Cache-Control"] = "no-store"
    return response
