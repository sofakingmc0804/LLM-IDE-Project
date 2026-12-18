"""Referee FastAPI service exposing output validation."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import ValidationError

from .types import ValidateRequest
from .validation import validate

app = FastAPI(title="Referee Agent API", version="1.0.0")


@app.post("/referee/validate")
def referee_validate(request: dict):
    """Validate an LLM response payload via the deterministic Referee engine."""
    try:
        parsed = ValidateRequest.model_validate(request)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors()) from exc
    return validate(parsed)
