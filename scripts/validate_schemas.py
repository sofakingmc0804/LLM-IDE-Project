"""Validate repository JSON/YAML schemas and Node package manifests."""

from __future__ import annotations

import json
from pathlib import Path

import yaml


def validate_repo(root: Path | None = None) -> list[str]:
    """Validate all JSON and YAML files under schemas/ and package manifests."""
    repo_root = root or Path(__file__).resolve().parents[1]
    checked: list[str] = []

    for json_file in sorted((repo_root / "schemas").glob("*.json")):
        json.loads(json_file.read_text(encoding="utf-8"))
        checked.append(json_file.relative_to(repo_root).as_posix())

    for yaml_file in sorted((repo_root / "schemas").glob("*.yaml")):
        yaml.safe_load(yaml_file.read_text(encoding="utf-8"))
        checked.append(yaml_file.relative_to(repo_root).as_posix())

    for pkg in (
        repo_root / "package.json",
        repo_root / "src" / "ui" / "extension" / "package.json",
        repo_root / "src" / "ui" / "web" / "package.json",
        repo_root / ".devcontainer" / "devcontainer.json",
    ):
        json.loads(pkg.read_text(encoding="utf-8"))
        checked.append(pkg.relative_to(repo_root).as_posix())

    return checked


if __name__ == "__main__":
    files = validate_repo()
    print(f"Validated {len(files)} schema/manifest files.")
