# LLM-IDE-Project: Referee Gate & Signed Audit Log

A deterministic Referee engine, FastAPI service layer, OpenAPI contract suite, and HMAC-SHA256 audit log for gating LLM outputs offline before they reach downstream tools or users. Runs locally with zero external API keys.

## 60-Second Offline Quickstart

```bash
git clone https://github.com/sofakingmc0804/LLM-IDE-Project.git
cd LLM-IDE-Project
python -m pip install -r requirements.txt
python examples/run_offline_demo.py
```

Expected output (captured offline):

```json
{
  "verdict": "pass",
  "attempts": 2,
  "selected_output": "Evaluate every applicant consistently against objective job criteria.",
  "signed_audit_events": 2,
  "all_signatures_valid": true,
  "tamper_rejected": true
}
```

The first candidate is rejected by `src/referee/rules_engine.py`, the second passes, both audit log lines carry valid HMAC-SHA256 signatures, and modifying a logged payload fails signature verification immediately.

## Architecture

| Component | Path | Role |
|---|---|---|
| Referee rules engine | `src/referee/rules_engine.py` | Local regex/YAML bias rule loader and scorer (`detect_bias`, `load_rules`) |
| Validation gate | `src/referee/validation.py` | Scores text, emits `pass` / `flag` / `reject`, logs signed audit event |
| Orchestrator | `src/orchestrator/orchestrator.py`, `api.py` | Loops candidate responses through the Referee (`POST /orchestrate`) |
| HMAC signer & logger | `src/referee/utils/signer.py`, `audit_logger.py` | Canonical JSON HMAC-SHA256 signing and append-only JSONL log |
| HTTP APIs | `src/referee/api.py`, `src/audit/api.py`, `src/orchestrator/api.py` | FastAPI endpoints (`/referee/validate`, `/orchestrate`, `/audit/log`, `/audit/search`) |
| Contracts | `schemas/*.json`, `schemas/*.yaml` | OpenAPI specs and JSON/YAML rule & audit log schemas |
| Worked examples | `examples/` | Custom rule YAML, sample request JSON, runnable offline demo |

## Customize Rules & Signing Key

- Copy `examples/sample_rule.yaml` to define or toggle rule entries passed to `load_rules(path)` or `detect_bias(text, schema_path=path)`.
- Set `AUDIT_SIGNING_KEY` in your environment to pin a persistent HMAC secret across restarts (defaults to an ephemeral per-process key for local dev).
- Set `AUDIT_LOG_PATH` to choose where JSONL audit logs are written.

## Verify Locally

```bash
ruff check src scripts tests
python scripts/validate_schemas.py
python -m pytest -v
```

Verify locally with the commands above; CI runs `ruff`, schema/manifest validation, and `pytest` on every push.
