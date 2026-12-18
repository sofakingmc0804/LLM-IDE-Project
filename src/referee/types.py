"""Pydantic data contracts for Referee bias detection and validation."""

from __future__ import annotations

from pydantic import BaseModel


class BiasResult(BaseModel):
    bias_score: float
    categories: list[str]


class ValidateRequest(BaseModel):
    text: str


class ValidateResponse(BaseModel):
    verdict: str
    details: dict
