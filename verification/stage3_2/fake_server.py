"""Runs the REAL Flask backend with a fake Gemini client, for browser tests only."""
import json, sys, time
sys.path.insert(0, "/home/user/briefready/backend")
from app import create_app
from tests.helpers import TestConfig, FakeResponse, FakeModelInfo, api_error, good_model_output

class Models:
    def __init__(self):
        self.flaky_seen = 0
    def get(self, *, model, config=None):
        return FakeModelInfo(["generateContent"])
    def generate_content(self, *, model, contents, config=None):
        req = json.loads(contents[contents.index("{"):])["client_request"]
        if "SLOW" in req:
            time.sleep(4)
        if "ALWAYS503" in req:
            raise api_error(503, "UNAVAILABLE", "This model is currently experiencing high demand.")
        if "RATE40" in req:
            raise api_error(429, "RESOURCE_EXHAUSTED", "quota", extra_details=[{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "40s"}])
        if "FLAKY" in req:
            self.flaky_seen += 1
            if self.flaky_seen % 2 == 1:
                raise api_error(503, "UNAVAILABLE", "busy")
        return FakeResponse(json.dumps(good_model_output()))

class Client:
    models = Models()

class Cfg(TestConfig):
    GEMINI_MODEL = "gemini-3.5-flash-lite"
    GEMINI_DEADLINE_SECONDS = 50

app = create_app(Cfg, gemini_client=Client())
app.run(host="127.0.0.1", port=5001)
