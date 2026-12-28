"""Platform asset specifications and the check of a produced file against one of them."""
from __future__ import annotations

import datetime as dt
from functools import lru_cache
from pathlib import Path
from typing import Any

from PIL import Image

from .common import PACKAGE, StudioError, probe, read_json, worst

DATA = PACKAGE / "data" / "platform_specs.json"
STALE_DAYS = 90
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}


@lru_cache(maxsize=1)
def specs() -> dict[str, dict[str, Any]]:
    return {s["id"]: s for s in read_json(DATA)["specs"]}


def get(spec_id: str) -> dict[str, Any]:
    try:
        return specs()[spec_id]
    except KeyError:
        raise StudioError("UNKNOWN_PLATFORM_SPEC", f"no platform specification '{spec_id}'", "unsupported",
                          known=sorted(s for s in specs() if s.split(".")[0] == spec_id.split(".")[0])) from None


def listing(platform: str | None = None) -> list[dict[str, Any]]:
    return [s for s in specs().values() if platform in (None, s["platform"])]


def validate_asset(path: Path | str, spec_id: str, today: dt.date | None = None) -> dict[str, Any]:
    """Compare a file with one specification. What could not be confirmed stays a warning, never a pass."""
    path, spec = Path(path), get(spec_id)
    issues: list[dict[str, str]] = []

    def add(state: str, code: str, message: str) -> None:
        issues.append({"state": state, "code": code, "message": message})

    if not path.is_file():
        raise StudioError("FILE_NOT_FOUND", f"no such file: {path}", "not_found")
    suffix = path.suffix.lower()
    facts: dict[str, Any] = {"size_bytes": path.stat().st_size}
    if suffix in IMAGE_SUFFIXES:
        try:
            with Image.open(path) as im:
                im.load()
                facts.update(width=im.width, height=im.height, mode=im.mode)
        except OSError:
            raise StudioError("INVALID_MEDIA", f"{path.name} is not a readable image", "artifact") from None
    else:
        facts.update(probe(path))

    w, h = facts.get("width"), facts.get("height")
    want_w, want_h, rule = spec.get("width"), spec.get("height"), spec.get("size_rule", "exact")
    if want_w and want_h and w and h:
        same_ratio = abs(w / h - want_w / want_h) / (want_w / want_h) < 0.01
        if rule == "exact" and (w, h) != (want_w, want_h):
            add("FAIL", "WRONG_SIZE", f"{w}x{h}, must be {want_w}x{want_h}")
        elif rule == "minimum" and (w < want_w or h < want_h):
            add("FAIL", "TOO_SMALL", f"{w}x{h}, at least {want_w}x{want_h} is needed")
        elif rule == "minimum" and not same_ratio:
            add("WARNING", "RATIO_DIFFERS", f"ratio of {w}x{h} differs from {spec.get('aspect_ratio')}")
        elif rule == "recommended" and (w, h) != (want_w, want_h):
            add("WARNING", "NOT_RECOMMENDED_SIZE", f"{w}x{h}, recommended is {want_w}x{want_h}")
    elif not (want_w and want_h):
        add("WARNING", "SIZE_UNSPECIFIED", "no confirmed size for this asset")

    formats = [f.lower() for f in spec.get("file_formats") or []]
    ext = suffix.lstrip(".")
    if formats and ext not in formats and not (ext == "jpg" and "jpeg" in formats):
        add("FAIL", "WRONG_FORMAT", f".{ext} is not one of {', '.join(formats)}")
    elif not formats:
        add("WARNING", "FORMAT_UNSPECIFIED", "the official page states no file format")
    if spec.get("max_file_size_bytes") and facts["size_bytes"] > spec["max_file_size_bytes"]:
        add("FAIL", "FILE_TOO_LARGE", f"{facts['size_bytes']} bytes, at most {spec['max_file_size_bytes']}")
    duration = facts.get("duration_s") if suffix not in IMAGE_SUFFIXES else None
    if duration is not None:
        if spec.get("min_duration_s") and duration < spec["min_duration_s"] - 0.05:
            add("FAIL", "TOO_SHORT", f"{duration:.1f} s, at least {spec['min_duration_s']} s")
        if spec.get("max_duration_s") and duration > spec["max_duration_s"] + 0.05:
            add("FAIL", "TOO_LONG", f"{duration:.1f} s, at most {spec['max_duration_s']} s")
        if spec.get("fps") and facts.get("fps", 0) > spec["fps"] * 2 + 0.5:
            add("WARNING", "HIGH_FPS", f"{facts['fps']} fps, the specification says {spec['fps']}")

    if spec["verification_status"] != "verified_official":
        add("NEEDS_HUMAN_REVIEW", "SPEC_NOT_OFFICIAL", f"this specification is {spec['verification_status']}; check the platform before use")
    age = ((today or dt.date.today()) - dt.date.fromisoformat(spec["verified_at"])).days
    if age > STALE_DAYS:
        add("WARNING", "SPEC_STALE", f"specification was verified {age} days ago")
    return {"spec_id": spec_id, "file": str(path), "facts": facts, "issues": issues,
            "state": worst(i["state"] for i in issues), "official_source": spec["official_source"], "verified_at": spec["verified_at"]}
