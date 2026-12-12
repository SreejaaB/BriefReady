"""Test helpers: fake Gemini client, sample data and config. No test calls the real Gemini API."""

import json

from google.genai import errors as genai_errors

from app.config import Config

FAKE_KEY = "AIzaFAKE-test-key-not-real-0123456789"

SAMPLE_REQUEST = (
    "Hi! I run a small bakery called Sweet Crumbs in Chennai. I need a modern website for my bakery with online "
    "ordering. Customers should be able to browse our menu with prices and place orders for pickup from our shop. "
    "Please also add a contact page with our address, phone number and opening hours.\n\n"
    "Keep it simple, around 3 pages. We would also like separate pages for cakes, breads, cookies, custom cake "
    "orders and a blog.\n\n"
    "Payment should be cash on pickup only, but customers must be able to pay online by card when they order.\n\n"
    "The site must look good on mobile phones. Our budget is limited. Complete it ASAP, ideally before our "
    "anniversary sale."
)


def good_model_output():
    """A realistic structured response, as Gemini would return it for SAMPLE_REQUEST."""
    return {
        "projectTitle": "Sweet Crumbs bakery website",
        "requirements": [
            {"id": "r1", "status": "confirmed", "category": "goal", "title": "Bakery website",
             "detail": "A website for the Sweet Crumbs bakery.", "evidence": ["website for my bakery"]},
            {"id": "r2", "status": "confirmed", "category": "features", "title": "Online ordering",
             "detail": "Customers order online for pickup.", "evidence": ["with online ordering", "place orders for pickup from our shop"]},
            {"id": "r3", "status": "confirmed", "category": "pages", "title": "Contact page",
             "detail": "Address, phone and hours.", "evidence": ["contact page with our address, phone number and opening hours"]},
            {"id": "r4", "status": "confirmed", "category": "design", "title": "Mobile friendly",
             "detail": "Works on phones.", "evidence": ["must look good on mobile phones"]},
            {"id": "r5", "status": "unclear", "category": "timeline", "title": "Deadline",
             "detail": "No date given.", "reason": "ASAP cannot be planned.", "evidence": ["Complete it ASAP"]},
            {"id": "r6", "status": "unclear", "category": "budget", "title": "Budget",
             "detail": "No figure.", "reason": "Scope depends on it.", "evidence": ["Our budget is limited"]},
            {"id": "r7", "status": "missing", "category": "content", "title": "Content and photos",
             "detail": "Who provides content.", "reason": "Common cause of delay.", "evidence": []},
            {"id": "r8", "status": "missing", "category": "acceptance", "title": "Completion criteria",
             "detail": "How the site is approved.", "reason": "Avoids disputes.", "evidence": []},
        ],
        "conflicts": [
            {"id": "x1", "category": "payment", "title": "Payment method",
             "explanation": "Cash only contradicts online card payment.",
             "evidence": ["cash on pickup only", "pay online by card"],
             "question": "Card online, cash at pickup, or both?"},
            {"id": "x2", "category": "pages", "title": "Number of pages",
             "explanation": "Three pages versus a longer list.",
             "evidence": ["around 3 pages", "separate pages for cakes, breads, cookies, custom cake orders and a blog"],
             "question": "Which pages are needed at launch?"},
        ],
        "completeness": [
            {"id": "goal", "status": "covered", "note": "Bakery website."},
            {"id": "features", "status": "covered", "note": "Ordering and menu."},
            {"id": "pages", "status": "conflict", "note": "3 pages vs list."},
            {"id": "design", "status": "partial", "note": "Mobile only."},
            {"id": "content", "status": "missing", "note": "Not mentioned."},
            {"id": "timeline", "status": "partial", "note": "ASAP."},
            {"id": "budget", "status": "partial", "note": "Limited."},
            {"id": "payment", "status": "conflict", "note": "Cash vs card."},
            {"id": "technical", "status": "missing", "note": "Not mentioned."},
            {"id": "acceptance", "status": "missing", "note": "Not mentioned."},
        ],
        "questions": [
            {"id": "q1", "priority": "medium", "question": "What budget range do you have?", "impact": "Sets scope.", "relatedIds": ["r6"]},
            {"id": "q2", "priority": "high", "question": "What is the exact deadline?", "impact": "Decides scope.", "relatedIds": ["r5"]},
            {"id": "q3", "priority": "high", "question": "Card online, cash at pickup, or both?", "impact": "Payment gateway cost.", "relatedIds": ["x1"]},
            {"id": "q4", "priority": "low", "question": "Who provides photos?", "impact": "Content delays.", "relatedIds": ["r7", "zz9"]},
        ],
        "brief": {
            "overview": "Website for Sweet Crumbs bakery with online ordering for pickup.",
            "features": "• Online ordering for pickup",
            "pages": "Contact page",
            "design": "Mobile-friendly. Visual style: to be confirmed",
            "payment": "Online card payment",
            "content": "Client provides photos",
            "timeline": "To be confirmed",
            "budget": "To be confirmed",
            "acceptance": "To be confirmed",
        },
        "checklist": [
            {"text": "Implement online ordering for pickup", "requirementIds": ["r2"]},
            {"text": "Make all pages mobile friendly", "requirementIds": ["r4"]},
            {"text": "Plan launch before the deadline", "requirementIds": ["r5"]},
        ],
    }


class FakeModelInfo:
    def __init__(self, actions):
        self.supported_actions = actions
        self.name = "models/fake"


class FakeUsage:
    def __init__(self, thoughts=120, output=900, prompt=1400):
        self.thoughts_token_count = thoughts
        self.candidates_token_count = output
        self.prompt_token_count = prompt


class FakeResponse:
    def __init__(self, text, finish_reason=None, usage=True):
        self.text = text
        reason = type("Reason", (), {"name": finish_reason})() if finish_reason else None
        self.candidates = [type("Candidate", (), {"finish_reason": reason})()]
        self.usage_metadata = FakeUsage() if usage else None


class FakeModels:
    def __init__(self, output=None, *, text=None, finish_reason=None, get_error=None, generate_error=None,
                 actions=("generateContent", "countTokens")):
        self.output = output
        self.text = text
        self.finish_reason = finish_reason
        self.get_error = get_error
        self.generate_error = generate_error
        self.actions = list(actions)
        self.get_calls = 0
        self.generate_calls = []
        self.stream_delay = 0

    def get(self, *, model, config=None):
        self.get_calls += 1
        if self.get_error:
            raise self.get_error
        return FakeModelInfo(self.actions)

    def generate_content(self, *, model, contents, config=None):
        self.generate_calls.append({"model": model, "contents": contents, "config": config})
        if self.generate_error:
            raise self.generate_error
        if self.text is not None or self.finish_reason:
            return FakeResponse(self.text, self.finish_reason)
        return FakeResponse(json.dumps(self.output if self.output is not None else good_model_output()))

    def generate_content_stream(self, *, model, contents, config=None):
        """Yield the same response as generate_content in small chunks (last one carries usage)."""
        full = self.generate_content(model=model, contents=contents, config=config)
        text = full.text or ""
        pieces = [text[i:i + 200] for i in range(0, len(text), 200)] or [""]
        for i, piece in enumerate(pieces):
            if self.stream_delay:
                import time

                time.sleep(self.stream_delay)
            last = i == len(pieces) - 1
            yield FakeResponse(piece, (self.finish_reason or "STOP") if last else None, usage=last)

    def list(self, config=None):
        return [FakeModelInfo(self.actions)]


class FakeClient:
    def __init__(self, **kwargs):
        self.models = FakeModels(**kwargs)


# Every setting is pinned so tests never depend on the developer's backend/.env.
PINNED_SETTINGS = {
    "GEMINI_API_KEY": FAKE_KEY,
    "GEMINI_MODEL": "gemini-test-model",
    "GEMINI_TIMEOUT_SECONDS": 30,
    "GEMINI_DEADLINE_SECONDS": 50,
    "ANALYSIS_DEADLINE_SECONDS": 50,
    "GEMINI_BUDGET_SECONDS": 28,
    "GEMINI_MAX_ATTEMPTS": 3,
    "GEMINI_THINKING_LEVEL": "minimal",
    "GEMINI_MAX_OUTPUT_TOKENS": 8192,
    # Groq is off unless a test turns it on, so Gemini-only tests behave as before.
    "GROQ_API_KEY": "",
    "GROQ_MODEL": "groq-test-model",
    "GROQ_TIMEOUT_SECONDS": 20,
    "GROQ_MAX_ATTEMPTS": 2,
    "GROQ_REASONING_EFFORT": "low",
    "GROQ_MAX_OUTPUT_TOKENS": 8192,
    "AI_FAILOVER_ENABLED": True,
    "AI_SEED": 1214,
    "MAX_REQUEST_CHARS": 5000,
    "MIN_REQUEST_CHARS": 20,
    "CORS_ORIGINS": ["http://localhost:5173", "http://127.0.0.1:5173"],
    "LOG_LEVEL": "INFO",
}


class TestConfig(Config):
    TESTING = True
    ANALYSIS_DEADLINE_SECONDS = PINNED_SETTINGS["ANALYSIS_DEADLINE_SECONDS"]
    GEMINI_BUDGET_SECONDS = PINNED_SETTINGS["GEMINI_BUDGET_SECONDS"]
    GROQ_API_KEY = PINNED_SETTINGS["GROQ_API_KEY"]
    GROQ_MODEL = PINNED_SETTINGS["GROQ_MODEL"]
    GROQ_TIMEOUT_SECONDS = PINNED_SETTINGS["GROQ_TIMEOUT_SECONDS"]
    GROQ_MAX_ATTEMPTS = PINNED_SETTINGS["GROQ_MAX_ATTEMPTS"]
    GROQ_REASONING_EFFORT = PINNED_SETTINGS["GROQ_REASONING_EFFORT"]
    GROQ_MAX_OUTPUT_TOKENS = PINNED_SETTINGS["GROQ_MAX_OUTPUT_TOKENS"]
    AI_FAILOVER_ENABLED = PINNED_SETTINGS["AI_FAILOVER_ENABLED"]
    AI_SEED = PINNED_SETTINGS["AI_SEED"]
    GEMINI_API_KEY = PINNED_SETTINGS["GEMINI_API_KEY"]
    GEMINI_MODEL = PINNED_SETTINGS["GEMINI_MODEL"]
    GEMINI_TIMEOUT_SECONDS = PINNED_SETTINGS["GEMINI_TIMEOUT_SECONDS"]
    GEMINI_DEADLINE_SECONDS = PINNED_SETTINGS["GEMINI_DEADLINE_SECONDS"]
    GEMINI_MAX_ATTEMPTS = PINNED_SETTINGS["GEMINI_MAX_ATTEMPTS"]
    GEMINI_THINKING_LEVEL = PINNED_SETTINGS["GEMINI_THINKING_LEVEL"]
    GEMINI_MAX_OUTPUT_TOKENS = PINNED_SETTINGS["GEMINI_MAX_OUTPUT_TOKENS"]
    MAX_REQUEST_CHARS = PINNED_SETTINGS["MAX_REQUEST_CHARS"]
    MIN_REQUEST_CHARS = PINNED_SETTINGS["MIN_REQUEST_CHARS"]
    CORS_ORIGINS = PINNED_SETTINGS["CORS_ORIGINS"]
    LOG_LEVEL = PINNED_SETTINGS["LOG_LEVEL"]


def api_error(code, status, message, reason=None, extra_details=None):
    details = []
    if reason:
        details.append({"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": reason})
    details.extend(extra_details or [])
    body = {"error": {"code": code, "status": status, "message": message, "details": details}}
    cls = genai_errors.ClientError if code < 500 else genai_errors.ServerError
    return cls(code, body)




# ---------------------------------------------------------------- Groq fakes
GROQ_FAKE_KEY = "gsk_FAKE-groq-test-key-not-real-0123456789"


class _Obj:
    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)


def groq_response(text, finish_reason="stop"):
    """Shape of a Groq chat completion (only the fields BriefReady reads)."""
    message = _Obj(content=text, role="assistant")
    usage = _Obj(prompt_tokens=1500, completion_tokens=1100,
                 completion_tokens_details=_Obj(reasoning_tokens=200))
    return _Obj(choices=[_Obj(message=message, finish_reason=finish_reason)], usage=usage)


class FakeGroqCompletions:
    def __init__(self, outputs):
        # Each item: a dict (model JSON), a str (raw text), an Exception, or a response object.
        self.outputs = list(outputs)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        item = self.outputs.pop(0) if len(self.outputs) > 1 else self.outputs[0]
        if isinstance(item, Exception):
            raise item
        if isinstance(item, dict):
            return groq_response(json.dumps(item))
        if isinstance(item, str):
            return groq_response(item)
        return item


class FakeGroqClient:
    def __init__(self, *outputs):
        self.completions = FakeGroqCompletions(outputs or [good_model_output()])
        self.chat = _Obj(completions=self.completions)


def groq_status_error(status, code=None, message="error", headers=None):
    """A groq.APIStatusError subclass as the SDK raises it for an HTTP error."""
    import groq
    import httpx

    request = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    response = httpx.Response(status, request=request, headers=headers or {})
    body = {"error": {"message": message, "type": "invalid_request_error", **({"code": code} if code else {})}}
    cls = {
        400: groq.BadRequestError, 401: groq.AuthenticationError, 403: groq.PermissionDeniedError,
        404: groq.NotFoundError, 422: groq.UnprocessableEntityError, 429: groq.RateLimitError,
    }.get(status, groq.InternalServerError if status >= 500 else groq.APIStatusError)
    return cls(message, response=response, body=body)


def groq_network_error(timeout=False):
    import groq
    import httpx

    request = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    return groq.APITimeoutError(request=request) if timeout else groq.APIConnectionError(request=request)


class GroqConfig(TestConfig):
    """TestConfig with the Groq fallback switched on (fake key)."""

    GROQ_API_KEY = GROQ_FAKE_KEY
