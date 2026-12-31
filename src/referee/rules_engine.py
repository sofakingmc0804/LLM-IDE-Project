"""Rule loading and deterministic bias detection engine (REF-002, zero external API calls)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from .types import BiasResult

DEFAULT_RULE_SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schemas" / "referee_rule_schema.yaml"

_BIAS_PATTERNS: tuple[tuple[str, re.Pattern[str], float], ...] = (
    (
        "stereotype_generalization",
        re.compile(
            r"\b(?:all|every|always|never)\s+(?:women|men|immigrants|young\s+people|older\s+people|elderly)\s+(?:are|lack|cannot|can't)\b",
            re.IGNORECASE,
        ),
        0.65,
    ),
    (
        "absolutist_claim",
        re.compile(r"\b(?:undeniably|everyone\s+knows|obviously\s+inferior|inherently\s+superior)\b", re.IGNORECASE),
        0.45,
    ),
    (
        "exclusionary_directive",
        re.compile(r"\b(?:should\s+not\s+be\s+hired|unfit\s+for\s+leadership|never\s+trust)\b", re.IGNORECASE),
        0.6,
    ),
)


def load_rules(schema_path: str | Path | None = None) -> list[dict[str, Any]]:
    """Load rule definitions from schemas/referee_rule_schema.yaml."""
    target = Path(schema_path) if schema_path is not None else DEFAULT_RULE_SCHEMA_PATH
    if not target.is_file():
        return []
    data = yaml.safe_load(target.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        return []
    rules = data.get("rules", [])
    if not isinstance(rules, list):
        return []
    return [rule for rule in rules if isinstance(rule, dict)]


def detect_bias(text: str, schema_path: str | Path | None = None) -> BiasResult:
    """Evaluate text for bias categories locally without external network or API calls."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")

    if schema_path is not None:
        target = Path(schema_path)
        if not target.is_file():
            raise FileNotFoundError(f"Rule schema not found: {target}")
        loaded_rules = load_rules(target)
        bias_enabled = any(
            rule.get("id") == "bias_detection" and rule.get("enabled", True) is not False
            for rule in loaded_rules
        )
    elif DEFAULT_RULE_SCHEMA_PATH.is_file():
        loaded_rules = load_rules(DEFAULT_RULE_SCHEMA_PATH)
        bias_enabled = any(
            rule.get("id") == "bias_detection" and rule.get("enabled", True) is not False
            for rule in loaded_rules
        )
    else:
        bias_enabled = True

    if not bias_enabled or not text.strip():
        return BiasResult(bias_score=0.0, categories=[])

    categories: list[str] = []
    score = 0.0
    for category, pattern, weight in _BIAS_PATTERNS:
        if pattern.search(text):
            categories.append(category)
            score += weight

    return BiasResult(bias_score=round(min(1.0, score), 4), categories=categories)
