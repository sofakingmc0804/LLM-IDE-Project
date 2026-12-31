"""Unit and API tests for AI Regulator IDE Referee, Orchestrator, and Audit services."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from scripts.validate_schemas import validate_repo
from src.audit.api import app as audit_app
from src.orchestrator.api import app as orchestrator_app
from src.orchestrator.orchestrator import orchestrate
from src.referee.api import app as referee_app
from src.referee.rules_engine import detect_bias, load_rules
from src.referee.utils.audit_logger import log_event, read_events
from src.referee.utils.signer import sign, verify_signature
from src.referee.validation import validate


def test_schemas_and_manifests_are_valid():
    checked = validate_repo(Path(__file__).resolve().parents[1])
    assert "schemas/audit_log_schema.json" in checked
    assert "schemas/referee_rule_schema.yaml" in checked
    assert "src/ui/web/package.json" in checked


def test_signer_detects_tampering():
    entry = {
        "timestamp": "2026-12-18T00:00:00Z",
        "eventType": "referee.validate",
        "actorId": "referee",
        "payload": {"verdict": "pass"},
    }
    sig = sign(entry, secret="unit-test-secret")
    assert verify_signature(entry, signature=sig, secret="unit-test-secret") is True

    tampered = {**entry, "payload": {"verdict": "flagged"}}
    assert verify_signature(tampered, signature=sig, secret="unit-test-secret") is False


def test_audit_logger_writes_valid_signed_entries(tmp_path):
    log_file = tmp_path / "nested" / "audit_v1.jsonl"
    written = log_event("unit.test", {"ok": True}, log_path=log_file)

    assert log_file.is_file()
    assert written["eventType"] == "unit.test"
    assert written["actorId"] == "referee"
    assert verify_signature(written) is True

    lines = log_file.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    parsed = json.loads(lines[0])
    assert parsed == written
    assert len(read_events(log_path=log_file, event_type="unit.test")) == 1
    assert read_events(log_path=log_file, event_type="other") == []


def test_detect_bias_flags_biased_text_and_passes_neutral():
    rules = load_rules()
    assert any(rule.get("id") == "bias_detection" for rule in rules)

    neutral = detect_bias("All candidate proposals should be evaluated on objective criteria.")
    assert neutral.bias_score == 0.0
    assert neutral.categories == []

    biased = detect_bias("Everyone knows all women lack engineering aptitude and should not be hired.")
    assert biased.bias_score >= 0.5
    assert "stereotype_generalization" in biased.categories
    assert "exclusionary_directive" in biased.categories


def test_validate_and_orchestrate_enforce_referee_gate(tmp_path):
    log_file = tmp_path / "audit.jsonl"
    passed = validate({"text": "Use reproducible tests before release."}, audit_log_path=log_file)
    assert passed["verdict"] == "pass"

    rejected = validate({"text": "   "}, audit_log_path=log_file)
    assert rejected["verdict"] == "reject"

    orchestrated = orchestrate(
        "Summarize hiring policy",
        candidates=[
            "All men are inherently superior and women should not be hired.",
            "Evaluate every applicant consistently against job requirements.",
        ],
        audit_log_path=log_file,
    )
    assert orchestrated["verdict"] == "pass"
    assert orchestrated["attempts"] == 2
    assert "Evaluate every applicant" in orchestrated["output"]

    events = read_events(log_path=log_file)
    assert len(events) == 4


@pytest.mark.parametrize(
    "bad_threshold",
    [True, False, float("nan"), float("inf"), float("-inf")],
)
@pytest.mark.parametrize(
    "payload_text",
    [
        "Use reproducible tests before release.",
        "Everyone knows all women lack engineering aptitude and should not be hired.",
        "   ",
    ],
)
def test_validate_rejects_non_finite_and_boolean_bias_threshold(tmp_path, bad_threshold, payload_text):
    log_file = tmp_path / "rejected_threshold_audit.jsonl"

    with pytest.raises(ValueError, match="bias_threshold"):
        validate({"text": payload_text}, bias_threshold=bad_threshold, audit_log_path=log_file)

    assert not log_file.exists()
    assert read_events(log_path=log_file) == []


def test_validate_accepts_finite_thresholds_including_zero_and_one(tmp_path):
    log_file = tmp_path / "finite_threshold_audit.jsonl"
    neutral = "Use reproducible tests before release."
    partial_bias = "All women lack engineering aptitude."
    max_bias = "Everyone knows all women lack engineering aptitude and should not be hired."

    res_zero = validate({"text": neutral}, bias_threshold=0, audit_log_path=log_file)
    assert res_zero["verdict"] == "flagged"
    assert res_zero["details"]["threshold"] == 0.0

    res_one_pass = validate({"text": partial_bias}, bias_threshold=1, audit_log_path=log_file)
    assert res_one_pass["verdict"] == "pass"
    assert res_one_pass["details"]["threshold"] == 1.0

    res_one_flag = validate({"text": max_bias}, bias_threshold=1.0, audit_log_path=log_file)
    assert res_one_flag["verdict"] == "flagged"
    assert res_one_flag["details"]["threshold"] == 1.0

    res_half = validate({"text": neutral}, bias_threshold=0.5, audit_log_path=log_file)
    assert res_half["verdict"] == "pass"
    assert res_half["details"]["threshold"] == 0.5

    events = read_events(log_path=log_file)
    assert len(events) == 4
    assert all(verify_signature(event) for event in events)


def test_referee_and_audit_fastapi_endpoints(tmp_path, monkeypatch):
    log_file = tmp_path / "api_audit.jsonl"
    monkeypatch.setenv("AUDIT_LOG_PATH", str(log_file))

    referee_client = TestClient(referee_app)
    res_pass = referee_client.post("/referee/validate", json={"text": "Structured deterministic check."})
    assert res_pass.status_code == 200
    assert res_pass.json()["verdict"] == "pass"

    res_bad = referee_client.post("/referee/validate", json={})
    assert res_bad.status_code == 422

    audit_client = TestClient(audit_app)
    res_log = audit_client.post(
        "/audit/log",
        json={"eventType": "manual.check", "actorId": "ci", "payload": {"step": 1}},
    )
    assert res_log.status_code == 200
    assert res_log.json()["status"] == "ok"

    res_search = audit_client.get("/audit/search", params={"event_type": "manual.check"})
    assert res_search.status_code == 200
    assert res_search.json()["count"] == 1
    assert res_search.json()["events"][0]["actorId"] == "ci"

    res_blank_audit = audit_client.post(
        "/audit/log",
        json={"eventType": "   ", "actorId": "ci", "payload": {}},
    )
    assert res_blank_audit.status_code == 422


def test_detect_bias_respects_custom_rule_schemas(tmp_path):
    biased_text = "Everyone knows all women lack engineering aptitude."
    sample_rule = Path(__file__).resolve().parents[1] / "examples" / "sample_rule.yaml"
    assert detect_bias(biased_text, schema_path=sample_rule).bias_score >= 0.5

    disabled_rule = tmp_path / "disabled.yaml"
    disabled_rule.write_text(
        "rules:\n  - id: bias_detection\n    enabled: false\n",
        encoding="utf-8",
    )
    disabled_res = detect_bias(biased_text, schema_path=disabled_rule)
    assert disabled_res.bias_score == 0.0
    assert disabled_res.categories == []

    empty_rules = tmp_path / "empty.yaml"
    empty_rules.write_text("rules: []\n", encoding="utf-8")
    empty_res = detect_bias(biased_text, schema_path=empty_rules)
    assert empty_res.bias_score == 0.0
    assert empty_res.categories == []

    with pytest.raises(FileNotFoundError):
        detect_bias(biased_text, schema_path=tmp_path / "missing.yaml")


def test_orchestrate_validates_threshold_and_candidates(tmp_path):
    log_file = tmp_path / "orch_audit.jsonl"

    empty_res = orchestrate("Summarize policy", candidates=[], audit_log_path=log_file)
    assert empty_res["verdict"] == "reject"
    assert empty_res["output"] is None
    assert empty_res["attempts"] == 0

    strict_res = orchestrate(
        "Summarize policy",
        candidates=["Everyone knows this is the best policy.", "Use objective hiring criteria."],
        bias_threshold=0.3,
        audit_log_path=log_file,
    )
    assert strict_res["verdict"] == "pass"
    assert strict_res["attempts"] == 2

    with pytest.raises(ValueError, match="bias_threshold"):
        orchestrate("Summarize policy", bias_threshold=True, audit_log_path=log_file)

    with pytest.raises(TypeError, match="candidates"):
        orchestrate("Summarize policy", candidates=["ok", 123], audit_log_path=log_file)  # type: ignore[list-item]

    assert len(read_events(log_path=log_file)) == 2


def test_referee_threshold_and_orchestrator_fastapi_endpoints(tmp_path, monkeypatch):
    log_file = tmp_path / "orch_api_audit.jsonl"
    monkeypatch.setenv("AUDIT_LOG_PATH", str(log_file))

    referee_client = TestClient(referee_app)
    res_flagged = referee_client.post(
        "/referee/validate",
        json={"text": "Everyone knows this approach works.", "bias_threshold": 0.3},
    )
    assert res_flagged.status_code == 200
    assert res_flagged.json()["verdict"] == "flagged"

    res_bad_thresh = referee_client.post(
        "/referee/validate",
        json={"text": "Neutral check.", "bias_threshold": True},
    )
    assert res_bad_thresh.status_code == 422

    orch_client = TestClient(orchestrator_app)
    res_orch = orch_client.post(
        "/orchestrate",
        json={
            "prompt": "Summarize hiring policy",
            "candidates": [
                "All women lack engineering aptitude.",
                "Evaluate candidates on objective job requirements.",
            ],
        },
    )
    assert res_orch.status_code == 200
    body = res_orch.json()
    assert body["verdict"] == "pass"
    assert body["attempts"] == 2
    assert "Evaluate candidates" in body["output"]

    res_all_flagged = orch_client.post(
        "/orchestrate",
        json={
            "prompt": "Summarize hiring policy",
            "candidates": ["Everyone knows this is inherently superior."],
            "bias_threshold": 0.3,
        },
    )
    assert res_all_flagged.status_code == 200
    assert res_all_flagged.json()["verdict"] == "flagged"
    assert res_all_flagged.json()["output"] is None

    for bad_payload in (
        {"prompt": "   "},
        {"prompt": "Valid", "bias_threshold": True},
        {"prompt": "Valid", "candidates": [42]},
    ):
        assert orch_client.post("/orchestrate", json=bad_payload).status_code == 422

    events = read_events(log_path=log_file)
    assert len(events) == 4
    assert all(verify_signature(event) for event in events)


def test_audit_logger_rejects_invalid_inputs_and_corrupt_lines(tmp_path):
    log_file = tmp_path / "bad_audit.jsonl"
    with pytest.raises(ValueError, match="event_type"):
        log_event("   ", {"ok": True}, log_path=log_file)
    with pytest.raises(ValueError, match="actor_id"):
        log_event("unit.test", {"ok": True}, actor_id="", log_path=log_file)
    with pytest.raises(TypeError, match="dictionary"):
        log_event("unit.test", ["not", "a", "dict"], log_path=log_file)  # type: ignore[arg-type]

    assert not log_file.exists()

    log_file.write_text("[1, 2, 3]\n", encoding="utf-8")
    with pytest.raises(ValueError, match="JSON object"):
        read_events(log_path=log_file)


def test_offline_demo_script_succeeds():
    from examples.run_offline_demo import main as demo_main

    assert demo_main() == 0
