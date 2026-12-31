"""Pydantic data contracts for Referee bias detection and validation."""

from __future__ import annotations

import math
from typing import Any

from pydantic import BaseModel, field_validator


def validate_bias_threshold(bias_threshold: Any) -> float:
    """Validate that bias_threshold is a finite int/float and not a boolean."""
    if isinstance(bias_threshold, bool) or not isinstance(bias_threshold, (int, float)):
        raise ValueError("bias_threshold must be a finite real number, not a boolean")
    try:
        threshold = float(bias_threshold)
    except OverflowError as exc:
        raise ValueError("bias_threshold must be a finite real number") from exc
    if not math.isfinite(threshold):
        raise ValueError("bias_threshold must be a finite real number")
    return threshold


class BiasResult(BaseModel):
    bias_score: float
    categories: list[str]


class ValidateRequest(BaseModel):
    text: str
    bias_threshold: float = 0.5

    @field_validator("bias_threshold", mode="before")
    @classmethod
    def _check_bias_threshold(cls, value: Any) -> float:
        return validate_bias_threshold(value)


class ValidateResponse(BaseModel):
    verdict: str
    details: dict
