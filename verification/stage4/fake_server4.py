"""Runs the REAL Flask backend with fake Gemini AND fake Groq clients, for browser tests only.

Keywords in the request text pick the behaviour:
  GEMINIDOWN  Gemini always 503, Groq answers        -> fallback result
  BOTHDOWN    Gemini 503 and Groq 503                 -> all_providers_failed
  BOTHRATE    both rate-limited for 40s               -> countdown
  FLAKY       Gemini 503 on odd calls, then succeeds  -> Gemini after 2 attempts
  SLOW        Gemini takes 4s                         -> loading state
"""
import json, sys, time
sys.path.insert(0, "/home/user/briefready/backend")
from app import create_app
EVAL = json.load(open("/home/user/briefready/backend/eval/cases.json"))["cases"]
SIM = json.load(open("/home/user/briefready/backend/eval/simulated_outputs.json"))["outputs"]
from tests.helpers import (GroqConfig, FakeResponse, FakeModelInfo, api_error, good_model_output,
                           groq_response, groq_status_error)

def req_of(text):
    return json.loads(text[text.index("{"):])["client_request"]

class Models:
    def __init__(self):
        self.flaky_seen = 0
    def get(self, *, model, config=None):
        return FakeModelInfo(["generateContent"])
    def generate_content(self, *, model, contents, config=None):
        req = req_of(contents)
        if "SLOW" in req:
            time.sleep(4)
        if "GEMINIDOWN" in req or "BOTHDOWN" in req:
            raise api_error(503, "UNAVAILABLE", "This model is currently experiencing high demand.")
        if "BOTHRATE" in req:
            raise api_error(429, "RESOURCE_EXHAUSTED", "quota", extra_details=[{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "40s"}])
        if "FLAKY" in req:
            self.flaky_seen += 1
            if self.flaky_seen % 2 == 1:
                raise api_error(503, "UNAVAILABLE", "busy")
        time.sleep(0.3)
        for case in EVAL:  # evaluation requests get their simulated (mistake-containing) output
            if req.strip() == case["request"]:
                return FakeResponse(json.dumps(SIM[case["id"]]))
        return FakeResponse(json.dumps(good_model_output()))

class GeminiClient:
    models = Models()

class Completions:
    def create(self, **kwargs):
        req = req_of(kwargs["messages"][1]["content"])
        if "BOTHDOWN" in req:
            raise groq_status_error(503, "service_unavailable")
        if "BOTHRATE" in req:
            raise groq_status_error(429, "rate_limit_exceeded", headers={"retry-after": "40"})
        time.sleep(0.5)
        return groq_response(json.dumps(good_model_output()))

class GroqClient:
    class chat:
        completions = Completions()

class Cfg(GroqConfig):
    GEMINI_MODEL = "gemini-3.5-flash-lite"
    GROQ_MODEL = "openai/gpt-oss-120b"

app = create_app(Cfg, gemini_client=GeminiClient(), groq_client=GroqClient())
app.run(host="127.0.0.1", port=5001)
