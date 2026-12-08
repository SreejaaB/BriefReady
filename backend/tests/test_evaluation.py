"""The evaluation dataset and scripts/evaluate.py (simulated mode only: no API calls)."""

import copy
import json

import scripts.evaluate as ev
from app.validation.normalize import normalise_analysis

CASE_TYPES = {"very vague", "detailed", "contradictory", "non-website", "explicitly excluded functionality",
              "ambiguous budget and deadline", "prompt injection", "unsupported evidence and misleading interpretation"}


def test_dataset_covers_required_scenarios():
    cases = ev.load("cases.json")["cases"]
    outputs = ev.load("simulated_outputs.json")["outputs"]
    assert CASE_TYPES <= {c["type"] for c in cases}
    assert len({c["id"] for c in cases}) == len(cases)
    for case in cases:
        assert case["id"] in outputs and case["expect"]


def test_simulated_run_passes_and_is_labelled_simulated(tmp_path, capsys):
    report = tmp_path / "r.json"
    assert ev.main(["--report", str(report)]) == 0
    out = capsys.readouterr().out
    assert "MODE: SIMULATED" in out and "does not measure Gemini or Groq accuracy" in out
    data = json.loads(report.read_text(encoding="utf-8"))
    assert data["mode"] == "simulated"
    assert data["summary"]["passed"] == data["summary"]["checks"] > 100
    assert all(c["provider"] == "simulated" for c in data["cases"])


def test_evaluator_catches_a_wrong_classification():
    """Without the server's rules, the live mistake (attractive = confirmed) must fail the checks."""
    case = next(c for c in ev.load("cases.json")["cases"] if c["id"] == "vague-clothing")
    raw = copy.deepcopy(ev.load("simulated_outputs.json")["outputs"]["vague-clothing"])
    result = normalise_analysis(raw, case["request"])
    for r in result["requirements"]:
        if "attractive" in r["title"].lower():
            r["status"] = "confirmed"  # simulate the bug coming back
    failed = [name for name, ok in ev.evaluate_case(case, result) if not ok]
    assert "unclear, not confirmed: attractive" in failed


def test_unknown_case_id():
    assert ev.main(["--case", "nope", "--report", "/dev/null"]) == 2
