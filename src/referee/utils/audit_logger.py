"""Structured JSONL audit event logger with integrity signatures."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from .signer import sign

DEFAULT_AUDIT_LOG_PATH = Path("storage/audit/audit_v1.jsonl")


def resolve_log_path(log_path: str | Path | None = None) -> Path:
    """Resolve the audit JSONL destination path."""
    if log_path is not None:
        return Path(log_path)
    env_path = os.environ.get("AUDIT_LOG_PATH")
    return Path(env_path) if env_path else DEFAULT_AUDIT_LOG_PATH


def log_event(
    event_type: str,
    data: dict[str, Any],
    *,
    actor_id: str = "referee",
    log_path: str | Path | None = None,
) -> dict[str, Any]:
    """Append a signed audit entry matching audit_log_schema.json and return it."""
    if not isinstance(event_type, str) or not event_type.strip():
        raise ValueError("event_type must be a non-empty string")
    if not isinstance(actor_id, str) or not actor_id.strip():
        raise ValueError("actor_id must be a non-empty string")
    if not isinstance(data, dict):
        raise TypeError("data must be a dictionary")

    entry: dict[str, Any] = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "eventType": event_type,
        "actorId": actor_id,
        "payload": data,
    }
    entry["signature"] = sign(entry)

    target = resolve_log_path(log_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def read_events(
    *,
    log_path: str | Path | None = None,
    event_type: str | None = None,
) -> list[dict[str, Any]]:
    """Read logged audit entries, optionally filtered by eventType."""
    target = resolve_log_path(log_path)
    if not target.is_file():
        return []
    events: list[dict[str, Any]] = []
    with target.open("r", encoding="utf-8") as handle:
        for line in handle:
            raw = line.strip()
            if not raw:
                continue
            item = json.loads(raw)
            if not isinstance(item, dict):
                raise ValueError("Audit log line must decode to a JSON object")
            if event_type is None or item.get("eventType") == event_type:
                events.append(item)
    return events
