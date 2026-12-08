from flask import Blueprint, current_app, jsonify, request

from ..errors import InvalidRequestError, UnsupportedMediaTypeError
from ..services.analyzer import analyse_with_failover
from ..validation.request_input import validate_request_text

analyze_bp = Blueprint("analyze", __name__)


@analyze_bp.post("/analyze")
def analyze():
    """Analyse one client request.

    Body: {"request": "<client request text>"}
    200: analysis object (same shape as frontend/src/data/mockAnalysis.js, source "ai"),
         plus provider, model, fallbackUsed, durationMs and attempts
    4xx/5xx: {"error": "<safe message>", "code": "<machine code>"}
             ("all_providers_failed" lists each provider's failure under "providers")
    """
    if not request.is_json:
        raise UnsupportedMediaTypeError()
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise InvalidRequestError("The body must be a JSON object like {\"request\": \"...\"}.")

    text = validate_request_text(
        body.get("request"),
        min_chars=current_app.config["MIN_REQUEST_CHARS"],
        max_chars=current_app.config["MAX_REQUEST_CHARS"],
    )
    cfg = current_app.config
    fallback = current_app.extensions["groq"] if cfg["AI_FAILOVER_ENABLED"] else None
    result = analyse_with_failover(
        current_app.extensions["gemini"],
        fallback,
        text,
        deadline_seconds=cfg["ANALYSIS_DEADLINE_SECONDS"],
        primary_budget_seconds=cfg["GEMINI_BUDGET_SECONDS"],
        primary_max_attempts=cfg["GEMINI_MAX_ATTEMPTS"],
        fallback_max_attempts=cfg["GROQ_MAX_ATTEMPTS"],
    )
    response = jsonify(result)
    response.headers["Cache-Control"] = "no-store"
    return response
