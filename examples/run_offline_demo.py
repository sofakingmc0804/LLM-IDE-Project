"""Offline runnable demo: Referee gate + HMAC-SHA256 audit log verification.

Run from the repository root with zero API keys:
    python examples/run_offline_demo.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

def main() -> int:
    ROOT = Path(__file__).resolve().parents[1]
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))

    from src.orchestrator.orchestrator import orchestrate
    from src.referee.utils.audit_logger import read_events
    from src.referee.utils.signer import verify_signature

    req_path = ROOT / "examples" / "sample_request.json"
    req = json.loads(req_path.read_text(encoding="utf-8"))

    with tempfile.TemporaryDirectory() as tmp:
        log_path = Path(tmp) / "audit_demo.jsonl"
        result = orchestrate(
            req["prompt"],
            candidates=req["candidates"],
            audit_log_path=log_path,
        )
        events = read_events(log_path=log_path)
        all_valid = all(verify_signature(ev) for ev in events)

        tampered = {**events[0], "payload": {"verdict": "tampered"}}
        tamper_rejected = not verify_signature(tampered)

        summary = {
            "verdict": result["verdict"],
            "attempts": result["attempts"],
            "selected_output": result["output"],
            "signed_audit_events": len(events),
            "all_signatures_valid": all_valid,
            "tamper_rejected": tamper_rejected,
        }
        print(json.dumps(summary, indent=2))
        return 0 if (result["verdict"] == "pass" and all_valid and tamper_rejected) else 1


if __name__ == "__main__":
    raise SystemExit(main())
