"""Audit logging FastAPI service matching schemas/audit_openapi.yaml."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field, ValidationError, field_validator

from src.referee.utils.audit_logger import log_event, read_events

app = FastAPI(title="Audit Logging API", version="1.0.0")


class AuditLogRequest(BaseModel):
    eventType: str = Field(min_length=1)
    actorId: str = Field(min_length=1)
    payload: dict[str, Any]

    @field_validator("eventType", "actorId")
    @classmethod
    def _must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value


@app.post("/audit/log")
def log_audit(entry: dict[str, Any]):
    """Validate and append a signed audit entry."""
    try:
        parsed = AuditLogRequest.model_validate(entry)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=jsonable_encoder(exc.errors())) from exc

    written = log_event(parsed.eventType, parsed.payload, actor_id=parsed.actorId)
    return {"status": "ok", "entry": written}


@app.get("/audit/search")
def search_audit(event_type: str | None = Query(default=None)):
    """Return logged audit entries, optionally filtered by event_type."""
    events = read_events(event_type=event_type)
    return {"count": len(events), "events": events}
