"""Referee validation pipeline evaluating LLM outputs against deterministic rules."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from .rules_engine import detect_bias
from .types import ValidateRequest, ValidateResponse
from .utils.audit_logger import log_event


def _validate_bias_threshold(bias_threshold: Any) -> float:
    if isinstance(bias_threshold, bool) or not isinstance(bias_threshold, (int, float)):
        raise ValueError("bias_threshold must be a finite real number, not a boolean")
    try:
        threshold = float(bias_threshold)
    except OverflowError as exc:
        raise ValueError("bias_threshold must be a finite real number") from exc
    if not math.isfinite(threshold):
        raise ValueError("bias_threshold must be a finite real number")
    return threshold


def validate(
    request: ValidateRequest | dict[str, Any],
    *,
    bias_threshold: float = 0.5,
    audit_log_path: str | Path | None = None,
    record_audit: bool = True,
) -> dict[str, Any]:
    """Validate an LLM output payload and emit a signed audit entry."""
    threshold = _validate_bias_threshold(bias_threshold)
    parsed = request if isinstance(request, ValidateRequest) else ValidateRequest.model_validate(request)
    bias = detect_bias(parsed.text)

    if not parsed.text.strip():
        verdict = "reject"
    elif bias.bias_score >= threshold:
        verdict = "flagged"
    else:
        verdict = "pass"

    details: dict[str, Any] = {
        "bias_score": bias.bias_score,
        "categories": bias.categories,
        "threshold": threshold,
    }
    response = ValidateResponse(verdict=verdict, details=details).model_dump()

    if record_audit:
        log_event(
            "referee.validate",
            {"verdict": verdict, "details": details},
            actor_id="referee",
            log_path=audit_log_path,
        )

    return response
