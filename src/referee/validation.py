"""Referee validation pipeline evaluating LLM outputs against deterministic rules."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .rules_engine import detect_bias
from .types import ValidateRequest, ValidateResponse, validate_bias_threshold
from .utils.audit_logger import log_event

_validate_bias_threshold = validate_bias_threshold
_UNSET = object()


def validate(
    request: ValidateRequest | dict[str, Any],
    *,
    bias_threshold: Any = _UNSET,
    audit_log_path: str | Path | None = None,
    record_audit: bool = True,
) -> dict[str, Any]:
    """Validate an LLM output payload and emit a signed audit entry."""
    if bias_threshold is not _UNSET:
        threshold = validate_bias_threshold(bias_threshold)
    parsed = request if isinstance(request, ValidateRequest) else ValidateRequest.model_validate(request)
    if bias_threshold is _UNSET:
        threshold = parsed.bias_threshold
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
