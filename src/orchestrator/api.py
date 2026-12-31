"""LLM Orchestrator FastAPI service gated by the deterministic Referee."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ValidationError, field_validator

from src.referee.types import validate_bias_threshold

from .orchestrator import orchestrate

app = FastAPI(title="LLM Orchestrator API", version="1.0.0")


class OrchestrateRequest(BaseModel):
    prompt: str
    candidates: list[str] | None = None
    bias_threshold: float = 0.5
    record_audit: bool = True

    @field_validator("prompt")
    @classmethod
    def _check_prompt(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("prompt must be a non-empty string")
        return value

    @field_validator("bias_threshold", mode="before")
    @classmethod
    def _check_bias_threshold(cls, value: Any) -> float:
        return validate_bias_threshold(value)


@app.post("/orchestrate")
def orchestrate_endpoint(request: dict[str, Any]):
    """Evaluate candidate LLM responses through the Referee gate."""
    try:
        parsed = OrchestrateRequest.model_validate(request)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=jsonable_encoder(exc.errors())) from exc

    return orchestrate(
        parsed.prompt,
        candidates=parsed.candidates,
        bias_threshold=parsed.bias_threshold,
        record_audit=parsed.record_audit,
    )
