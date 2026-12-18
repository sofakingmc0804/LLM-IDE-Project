"""Deterministic local LLM orchestrator guarded by the Referee validator."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from src.referee.validation import validate


def orchestrate(
    prompt: str,
    candidates: list[str] | None = None,
    *,
    audit_log_path: str | Path | None = None,
    record_audit: bool = True,
) -> dict[str, Any]:
    """Select the first candidate response accepted by the non-simulatable Referee."""
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("prompt must be a non-empty string")

    pool = candidates if candidates is not None else [f"Reviewed response for: {prompt.strip()}"]
    evaluations: list[dict[str, Any]] = []

    for candidate in pool:
        result = validate(
            {"text": candidate},
            audit_log_path=audit_log_path,
            record_audit=record_audit,
        )
        evaluations.append({"candidate": candidate, "validation": result})
        if result["verdict"] == "pass":
            return {
                "verdict": "pass",
                "output": candidate,
                "validation": result,
                "attempts": len(evaluations),
            }

    last = evaluations[-1]["validation"] if evaluations else {"verdict": "reject", "details": {}}
    return {
        "verdict": last["verdict"],
        "output": None,
        "validation": last,
        "attempts": len(evaluations),
    }
