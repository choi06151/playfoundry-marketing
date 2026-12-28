"""Marketing specification: what the game is, which features are verified, who it is for.

Every public claim has to point at a feature of this file. A feature without evidence cannot support a claim.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import jsonschema

from .common import PACKAGE, StudioError, read_json

SCHEMA_FILE = PACKAGE.parent / "schemas" / "marketing_spec.schema.json"


def validate(data: Any, schema_file: Path = SCHEMA_FILE) -> None:
    schema = read_json(schema_file)
    errors = sorted(jsonschema.Draft202012Validator(schema).iter_errors(data), key=lambda e: list(e.path))
    if errors:
        listed = [{"path": "/".join(map(str, e.path)), "message": e.message[:300]} for e in errors[:20]]
        first = listed[0]
        raise StudioError("SCHEMA_VALIDATION_FAILED", f"{first['path'] or '(root)'}: {first['message']}", "validation", errors=listed)


def load(path: Path | str) -> dict[str, Any]:
    data = read_json(path)
    validate(data)
    ids = [f["id"] for f in data["features"]]
    if len(ids) != len(set(ids)):
        raise StudioError("DUPLICATE_FEATURE", "feature ids must be unique", "validation")
    data["_path"] = str(Path(path).resolve())
    return data


def verified_features(spec: dict) -> dict[str, dict]:
    """Features that can be shown to the public: seen in the game, with evidence."""
    return {f["id"]: f for f in spec["features"] if f["status"] == "verified" and f.get("evidence")}
