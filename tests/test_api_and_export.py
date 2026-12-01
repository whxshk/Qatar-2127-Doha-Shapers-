import io
import json
from urllib.error import HTTPError
from zipfile import ZipFile

import pytest
from pydantic import ValidationError

from qatar.config import Config, Decision
from qatar.engine import run_experiment
from qatar.policy import AIPolicy, SandboxPolicy
from qatar.results import export_zip


@pytest.mark.parametrize("changes", [
    {"scale": 4}, {"scale": "1"}, {"start_in": -1}, {"cell": "not-a-site"},
    {"project": "novel"}, {"rationale": ""}, {"invented_capacity": 999},
])
def test_investment_schema_validation(changes):
    values = {"project": "solar", "cell": "Q-00001", "rationale": "Test portfolio"}
    with pytest.raises(ValidationError):
        Decision.model_validate({**values, **changes})


def test_ai_records_request_provider_and_invalid_decision(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    seen = []

    def respond(request, timeout):
        seen.append(json.loads(request.data))
        args = {"decisions": [{"project": "solar", "cell": "Q-00001", "rationale": "Test", "scale": 5}]}
        return io.BytesIO(json.dumps({"model": "returned-model", "usage": {"total_tokens": 42},
                                      "choices": [{"message": {"tool_calls": [
                                          {"function": {"name": "submit_agenda", "arguments": json.dumps(args)}}
                                      ]}}]}).encode())

    monkeypatch.setattr("qatar.policy.urlopen", respond)
    config = Config(years=10, ministers=("economist",), mode="ai", frequency=10)
    run, = run_experiment(config, AIPolicy("openai", "test-model", max_calls=1))["runs"]
    audit, = run["ai_audit"]
    assert audit["request"]["model"] == "test-model" and audit["response_model"] == "returned-model"
    assert audit["usage"]["total_tokens"] == 42 and audit["status"] == "partial"
    brief = json.loads(seen[0]["messages"][1]["content"])
    assert "future_events" not in brief and brief["observed_event"]["year"] == 2027
    assert all(row["year"] <= 2027 for row in brief["recent_outcomes"])
    assert run["decisions"][0]["status"] == "rejected" and not run["assets"]


def test_failed_ai_call_has_no_sandbox_substitution(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    def fail(request, timeout):
        raise HTTPError(request.full_url, 429, "Rate limited", {}, None)

    monkeypatch.setattr("qatar.policy.urlopen", fail)
    config = Config(years=10, ministers=("economist",), mode="ai", frequency=5)
    run, = run_experiment(config, AIPolicy("openai", "test-model", max_calls=1))["runs"]
    assert len(run["annual"]) == 11 and not run["decisions"]
    assert [audit["status"] for audit in run["ai_audit"]] == ["failed", "failed"]
    assert "limit" in run["ai_audit"][1]["errors"][0]


def test_bundle_contains_real_outputs():
    result = run_experiment(Config(years=10, ministers=("economist",)), SandboxPolicy())
    with ZipFile(io.BytesIO(export_zip(result))) as archive:
        assert {"configuration.json", "annual.csv", "decisions.csv", "comparison.csv", "state.json", "report.md",
                "provenance.json", "METHODOLOGY.md", "UTILITY_CALIBRATION.md", "utility_history.json",
                "maps/economist-1-final.png",
                "prompts/economist-1.txt"} <= set(archive.namelist())
        assert json.loads(archive.read("state.json"))["id"] == result["id"]
        assert b"2036" in archive.read("report.md")


def test_ai_valid_agenda_passes_through_shared_engine(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    def respond(request, timeout):
        prompt = json.loads(request.data)["messages"][1]["content"]
        site = json.loads(prompt)["eligible_example_sites"]["lab"]["cell"]
        args = {"decisions": [{"project": "lab", "cell": site, "scale": 1,
                              "start_in": 1, "rationale": "Build a research laboratory"}]}
        return io.BytesIO(json.dumps({"model": "stub-model", "choices": [{"message": {"tool_calls": [
            {"function": {"name": "submit_agenda", "arguments": json.dumps(args)}}
        ]}}]}).encode())

    monkeypatch.setattr("qatar.policy.urlopen", respond)
    config = Config(years=10, ministers=("technologist",), mode="ai", frequency=10,
                    assumptions={"energy_supply": 1.15})
    run, = run_experiment(config, AIPolicy("openai", "test-model", max_calls=1))["runs"]
    [decision] = run["decisions"]
    [asset] = run["assets"]
    assert decision["status"] == "approved"
    assert asset["start"] == 2029 and asset["opens"] == 2032
    assert run["annual"][-1]["operating"] == 1
