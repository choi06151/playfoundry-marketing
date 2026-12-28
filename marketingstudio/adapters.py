"""Read-only adapters to the sibling studios. Their folders are never written to and their code is never imported.

Studios root: MARKETINGSTUDIO_STUDIOS or the folder that holds this repository.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

from .common import PACKAGE, ROOT, StudioError, read_json

FOLDERS = {
    "core": ("코어 파이프라인", "src/gamestudio"),
    "research-lab": ("시장조사용 파이프라인", "STUDIO_MANIFEST.json"),
    "design-studio": ("게임 디자인 파이프라인", "Projects"),
    "art-studio": ("AI 애셋 생성 파이프라인", "Output"),
    "world-studio": ("레벨 디자인 생성용 파이프 라인", "Output"),
    "development-studio": ("게임 개발 파이프라인", "Output"),
    "ui-studio": ("게임 UI 파이프라인", "Output"),
    "audio-studio": ("AI 오디오 파이프라인", "Output"),
    "qa-studio": ("AI QA 파이프라인", "STUDIO_MANIFEST.json"),
}
# What this studio really reads from each. Everything else is listed as not connected.
CONNECTED = {
    "design-studio": "reads Requirements/marketing_brief.json into a draft specification (every feature 'unverified')",
    "development-studio": "finds web builds that can be captured",
    "audio-studio": "finds music and its license record",
    "core": "this studio registers in Core through STUDIO_MANIFEST.json (cli adapter)",
}


def studios_root() -> Path:
    return Path(os.environ.get("MARKETINGSTUDIO_STUDIOS") or ROOT.parent)


def path_of(studio: str) -> Path:
    return studios_root() / FOLDERS[studio][0]


def status() -> list[dict[str, Any]]:
    out = []
    for studio, (folder, marker) in FOLDERS.items():
        present = (path_of(studio) / marker).exists()
        out.append({"studio": studio, "folder": folder, "present": present,
                    "connection": ("available" if present else "missing") if studio in CONNECTED else "not_connected",
                    "uses": CONNECTED.get(studio, "nothing yet" if present else "no implementation found")})
    return out


def design_briefs() -> list[dict[str, str]]:
    root = path_of("design-studio") / "Projects"
    return [{"project": p.parent.parent.name, "brief": str(p)} for p in sorted(root.glob("*/Requirements/marketing_brief.json"))]


def import_design_brief(brief_path: Path | str) -> dict[str, Any]:
    """A draft marketing specification from a Design Studio brief. Design intent is not proof that the game does it."""
    brief = read_json(brief_path)
    project = Path(brief_path).resolve().parents[1].name
    slug = "".join(c if c.isascii() and (c.isalnum() or c in "-_") else "_" for c in project.lower()).strip("_") or "design_project"
    points = brief.get("selling_points") or []
    if not points:
        raise StudioError("EMPTY_BRIEF", "the brief has no selling points", "validation")
    features = [{"id": f"design_{i}", "feature": p if isinstance(p, str) else p.get("text", str(p)), "player_value": "to be written",
                 "status": "unverified", "evidence": f"design intent in {Path(brief_path).name}"} for i, p in enumerate(points, 1)]
    return {"project_id": slug, "game_title": brief.get("title") or project, "title_status": "working", "genre": brief.get("genre") or ["unknown"],
            "platforms": brief.get("platforms") or ["unknown"], "available_builds": [], "build_stage": "concept",
            "target_markets": brief.get("markets") or ["GLOBAL"], "features": features,
            "constraints": {"use_verified_gameplay": True, "require_publish_approval": True},
            "extensions": {"marketing-studio": {"imported_from": str(brief_path), "note": "verify every feature in a build before any public claim"}}}


def web_builds() -> list[dict[str, str]]:
    root = path_of("development-studio") / "Output"
    return [{"project": p.parent.parent.name, "web_build": str(p.parent)} for p in sorted(root.glob("*/webgl/index.html"))]


def audio_tracks() -> list[dict[str, Any]]:
    root = path_of("audio-studio") / "Output"
    out = []
    for music in sorted(root.glob("*/Engine/Music/*.wav")):
        package = music.parents[2]
        out.append({"package": package.name, "path": str(music),
                    "license": "studio-original (AI Audio Studio); not yet approved by a person",
                    "license_reports": [str(p) for p in sorted((package / "Reports").glob("*icense*"))]})
    return out


def core_check() -> dict[str, Any]:
    """Validate our manifest with Core's own validator. Registering it stays the user's job."""
    core = path_of("core")
    exe = core / ".venv" / "Scripts" / "gamestudio.exe"
    if not exe.is_file():
        return {"state": "BLOCKED", "reason": f"Core is not installed at {core}"}
    done = subprocess.run([str(exe), "schema", "validate", "--input", str(PACKAGE.parent / "STUDIO_MANIFEST.json"), "--schema", "studio_manifest"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, cwd=core,
                          env={**os.environ, "PYTHONUTF8": "1", "GAMESTUDIO_HOME": os.environ.get("GAMESTUDIO_HOME") or str(ROOT / "workspace" / "core-check")})
    return {"state": "PASS" if done.returncode == 0 else "FAIL", "validator": "gamestudio schema validate", "exit_code": done.returncode,
            "output": (done.stdout or done.stderr).strip()[-600:], "registration": "not performed; the user registers studios"}
