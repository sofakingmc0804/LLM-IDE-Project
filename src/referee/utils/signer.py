"""HMAC-SHA256 signing and verification helpers for audit log entries."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
from typing import Any

_EPHEMERAL_DEV_KEY = secrets.token_bytes(32)


def _resolve_key(secret: str | bytes | None = None) -> bytes:
    if secret is not None:
        return secret.encode("utf-8") if isinstance(secret, str) else secret
    env_secret = os.environ.get("AUDIT_SIGNING_KEY")
    if env_secret:
        return env_secret.encode("utf-8")
    return _EPHEMERAL_DEV_KEY


def _canonical_payload(entry: dict[str, Any]) -> bytes:
    unsigned = {k: v for k, v in entry.items() if k != "signature"}
    return json.dumps(unsigned, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sign(entry: dict[str, Any], secret: str | bytes | None = None) -> str:
    """Return a hex HMAC-SHA256 signature over the canonicalized audit entry."""
    key = _resolve_key(secret)
    return hmac.new(key, _canonical_payload(entry), hashlib.sha256).hexdigest()


def verify_signature(entry: dict[str, Any], signature: str | None = None, secret: str | bytes | None = None) -> bool:
    """Verify an audit entry's HMAC-SHA256 signature in constant time."""
    expected = signature if signature is not None else entry.get("signature")
    if not isinstance(expected, str) or not expected:
        return False
    computed = sign(entry, secret=secret)
    return hmac.compare_digest(computed, expected)
