from flask import Blueprint, current_app, jsonify

health_bp = Blueprint("health", __name__)


@health_bp.get("/health")
def health():
    """Liveness check. Reports whether each AI key is set, never the keys themselves.

    It does not call any AI provider, so it costs nothing and works offline.
    Use `python scripts/diagnose_providers.py` to test the live connections.
    """
    cfg = current_app.config
    return jsonify(
        {
            "status": "ok",
            "service": "briefready-backend",
            "gemini_configured": bool(current_app.config["GEMINI_API_KEY"]),
            "gemini_model": current_app.config["GEMINI_MODEL"],
            "groq_configured": bool(cfg["GROQ_API_KEY"]),
            "groq_model": cfg["GROQ_MODEL"],
            "failover_enabled": bool(cfg["AI_FAILOVER_ENABLED"] and cfg["GROQ_API_KEY"]),
        }
    )
