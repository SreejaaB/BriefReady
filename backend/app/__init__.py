"""BriefReady Flask application factory."""

from flask import Flask, jsonify
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from .config import Config
from .errors import AppError
from .logging_setup import configure_logging
from .routes.analyze import analyze_bp
from .routes.clarify import clarify_bp
from .routes.health import health_bp
from .services.gemini_client import GeminiService
from .services.groq_client import GroqService


def create_app(config_class=Config, gemini_client=None, groq_client=None):
    """Create the app. Tests pass fake clients so no real API is called."""
    app = Flask(__name__)
    app.config.from_object(config_class)
    log = configure_logging(app)

    # Only the configured frontend origin(s) may call the API from a browser.
    CORS(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}})

    app.extensions["gemini"] = GeminiService(
        api_key=app.config["GEMINI_API_KEY"],
        model=app.config["GEMINI_MODEL"],
        timeout_seconds=app.config["GEMINI_TIMEOUT_SECONDS"],
        client=gemini_client,
        thinking_level=app.config["GEMINI_THINKING_LEVEL"],
        max_output_tokens=app.config["GEMINI_MAX_OUTPUT_TOKENS"],
        seed=app.config.get("AI_SEED"),
    )
    app.extensions["groq"] = GroqService(
        api_key=app.config["GROQ_API_KEY"],
        model=app.config["GROQ_MODEL"],
        timeout_seconds=app.config["GROQ_TIMEOUT_SECONDS"],
        client=groq_client,
        reasoning_effort=app.config["GROQ_REASONING_EFFORT"],
        max_output_tokens=app.config["GROQ_MAX_OUTPUT_TOKENS"],
        seed=app.config.get("AI_SEED"),
    )

    app.register_blueprint(health_bp, url_prefix="/api")
    app.register_blueprint(analyze_bp, url_prefix="/api")
    app.register_blueprint(clarify_bp, url_prefix="/api")

    @app.errorhandler(AppError)
    def app_error(error):
        log.warning(
            "request failed code=%s status=%d provider=%s upstream_http=%s upstream_status=%s attempts=%s",
            error.code, error.status, error.provider, error.upstream_http, error.upstream_status, error.attempts,
        )
        response = jsonify(error.to_dict())
        if error.retry_after:
            response.headers["Retry-After"] = str(error.retry_after)
        return response, error.status

    @app.errorhandler(HTTPException)
    def http_error(error):
        messages = {
            404: "Not found",
            405: "Method not allowed",
            413: f"The request body is too large (limit {app.config['MAX_CONTENT_LENGTH'] // 1024} KB).",
        }
        code = {404: "not_found", 405: "method_not_allowed", 413: "request_too_long"}.get(error.code, "http_error")
        return jsonify({"error": messages.get(error.code, error.name), "code": code}), error.code

    @app.errorhandler(Exception)
    def unexpected_error(error):
        # Only the exception type is logged: messages could contain request text.
        log.error("unexpected error type=%s", type(error).__name__)
        return jsonify({"error": "Something went wrong. Please try again.", "code": "internal_error"}), 500

    return app
