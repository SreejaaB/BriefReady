"""Logging that cannot leak the API key or client requests.

- The app only ever logs metadata (lengths, durations, error codes).
- A filter redacts both API keys (Gemini and Groq) from every log record as a second safeguard.
- Third-party HTTP loggers are kept at WARNING so request details are not logged.
"""

import logging

LOGGER_NAME = "briefready"


class SecretRedactingFilter(logging.Filter):
    def __init__(self, secrets):
        super().__init__()
        self.secrets = [s for s in secrets if s and len(s) >= 8]

    def filter(self, record):
        if not self.secrets:
            return True
        message = record.getMessage()
        redacted = message
        for secret in self.secrets:
            redacted = redacted.replace(secret, "[REDACTED]")
        if redacted != message:
            record.msg = redacted
            record.args = None
        return True


def configure_logging(app):
    level = getattr(logging, app.config.get("LOG_LEVEL", "INFO"), logging.INFO)
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(level)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        logger.addHandler(handler)
    logger.propagate = False

    redactor = SecretRedactingFilter([app.config.get("GEMINI_API_KEY", ""), app.config.get("GROQ_API_KEY", "")])
    for name in (LOGGER_NAME, "werkzeug", "google_genai", "groq", "httpx", "httpcore", "urllib3"):
        lg = logging.getLogger(name)
        _replace_filter(lg, redactor)
        for h in lg.handlers:
            _replace_filter(h, redactor)
    for name in ("google_genai", "groq", "httpx", "httpcore", "urllib3"):
        logging.getLogger(name).setLevel(logging.WARNING)
    return logger


def _replace_filter(target, redactor):
    """Install the redactor once (create_app may run several times, e.g. in tests)."""
    for existing in list(target.filters):
        if isinstance(existing, SecretRedactingFilter):
            target.removeFilter(existing)
    target.addFilter(redactor)


def get_logger():
    return logging.getLogger(LOGGER_NAME)
