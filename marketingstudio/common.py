"""Shared helpers: errors, JSON files, checksums, external programs, fonts and project folders."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from PIL import ImageFont

VERSION = "0.1.0"
STUDIO_ID = "marketing-studio"
PACKAGE = Path(__file__).resolve().parent
ROOT = PACKAGE.parent

# Result states of every check, from best to worst.
STATES = ("PASS", "WARNING", "NEEDS_HUMAN_REVIEW", "BLOCKED", "FAIL")
# Error category -> exit code, the same table as AI Game Studio Core (docs/integration/ERROR_HANDLING.md).
EXIT_CODES = {"validation": 2, "not_found": 3, "conflict": 4, "permission": 5, "approval_required": 5, "budget": 6,
              "unsupported": 7, "unavailable": 8, "transient": 8, "resource": 8, "timeout": 9, "tool_failure": 10,
              "artifact": 11, "cancelled": 12, "internal": 1}


class StudioError(Exception):
    def __init__(self, code: str, message: str, category: str = "tool_failure", *, retryable: bool = False, **details: Any):
        super().__init__(message)
        self.code, self.category = code, category
        self.info = {"code": code, "message": message, "category": category, "retryable": retryable,
                     "source": STUDIO_ID, "details": details}


def worst(states) -> str:
    return max(states, key=STATES.index, default="PASS")


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def read_json(path: Path | str) -> Any:
    path = Path(path)
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise StudioError("FILE_NOT_FOUND", f"no such file: {path}", "not_found") from None
    except ValueError as e:
        raise StudioError("INVALID_JSON", f"{path.name} is not valid JSON: {e}", "validation") from None


def write_text(path: Path, text: str) -> Path:
    """Write beside the target and rename, so that nobody ever reads half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)
    return path


def write_json(path: Path, data: Any) -> Path:
    return write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return "sha256:" + h.hexdigest()


def tool(name: str) -> str:
    found = os.environ.get(f"MARKETINGSTUDIO_{name.upper()}") or shutil.which(name)
    if not found:
        raise StudioError("TOOL_MISSING", f"'{name}' is not installed or not on PATH", "unavailable")
    return found


def run(args: list[str], *, timeout: float = 600, input_bytes: bytes | None = None) -> subprocess.CompletedProcess:
    """Run one external program without a shell. A failure carries the end of stderr."""
    try:
        done = subprocess.run(args, capture_output=True, timeout=timeout, input=input_bytes)
    except subprocess.TimeoutExpired:
        raise StudioError("PROCESS_TIMEOUT", f"{Path(args[0]).stem} did not finish in {timeout} s", "timeout") from None
    if done.returncode:
        tail = done.stderr.decode("utf-8", "replace").strip().splitlines()[-6:]
        raise StudioError("PROCESS_FAILED", f"{Path(args[0]).stem} failed: " + " | ".join(tail), "tool_failure")
    return done


def probe(path: Path) -> dict[str, Any]:
    """Facts about a media file from ffprobe."""
    if not Path(path).is_file():
        raise StudioError("FILE_NOT_FOUND", f"no such file: {path}", "not_found")
    try:
        out = run([tool("ffprobe"), "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)], timeout=60)
    except StudioError as e:
        if e.code == "PROCESS_FAILED":
            raise StudioError("INVALID_MEDIA", f"{Path(path).name} is not a readable media file", "artifact") from None
        raise
    data = json.loads(out.stdout)
    video = next((s for s in data.get("streams", []) if s["codec_type"] == "video"), None)
    audio = next((s for s in data.get("streams", []) if s["codec_type"] == "audio"), None)
    info: dict[str, Any] = {"size_bytes": Path(path).stat().st_size,
                            "duration_s": float(data.get("format", {}).get("duration") or 0.0),
                            "has_video": bool(video), "has_audio": bool(audio)}
    if video:
        num, _, den = video.get("avg_frame_rate", "0/1").partition("/")
        info.update(width=video["width"], height=video["height"], video_codec=video["codec_name"],
                    pix_fmt=video.get("pix_fmt"), fps=round(float(num) / float(den or 1), 3) if float(den or 1) else 0.0,
                    frames=int(video.get("nb_frames") or 0))
    if audio:
        info.update(audio_codec=audio["codec_name"], sample_rate=int(audio.get("sample_rate") or 0))
    return info


# --- fonts ----------------------------------------------------------------------------------------------------------
# Windows system fonts. They may be used to RENDER images and video; the font files are never copied into an output.

FONT_DIR = Path(os.environ.get("MARKETINGSTUDIO_FONT_DIR", "C:/Windows/Fonts"))
FONTS = {
    "latin": {"bold": ["bahnschrift.ttf", "arialbd.ttf", "segoeuib.ttf"], "regular": ["segoeui.ttf", "arial.ttf"]},
    "ko": {"bold": ["malgunbd.ttf"], "regular": ["malgun.ttf"]},
    "zh-CN": {"bold": ["msyhbd.ttc"], "regular": ["msyh.ttc"]},
    "zh-TW": {"bold": ["msjhbd.ttc"], "regular": ["msjh.ttc"]},
    "ja": {"bold": ["YuGothB.ttc", "meiryob.ttc"], "regular": ["YuGothM.ttc", "meiryo.ttc"]},
}
LINUX_FALLBACK = ["DejaVuSans-Bold.ttf", "DejaVuSans.ttf"]


def font(size: int, lang: str = "en", weight: str = "bold") -> ImageFont.FreeTypeFont:
    family = FONTS.get(lang, FONTS["latin"])
    for name in family[weight] + FONTS["latin"][weight] + LINUX_FALLBACK:
        for candidate in (FONT_DIR / name, Path(name)):
            try:
                face = ImageFont.truetype(str(candidate), size)
            except OSError:
                continue
            if name.lower().startswith("bahnschrift") and weight == "bold":
                try:
                    face.set_variation_by_name("Bold")
                except (OSError, ValueError):
                    pass
            return face
    raise StudioError("FONT_MISSING", f"no font found for language '{lang}'", "unavailable")


def missing_glyphs(face: ImageFont.FreeTypeFont, text: str) -> str:
    """Characters the font would draw as an empty box."""
    def shape(ch: str):
        mask = face.getmask(ch)
        return mask.size, bytes(mask)

    empty = shape("\U0010fffd")
    return "".join(sorted({c for c in text if not c.isspace() and shape(c) == empty}))


def font_for(text: str, size: int, lang: str = "en", weight: str = "bold") -> ImageFont.FreeTypeFont:
    """The language's font, or another installed one that has every character. Never a font with holes."""
    for candidate in [lang, *(l for l in ("ko", "zh-CN", "zh-TW", "ja") if l != lang)]:
        face = font(size, candidate, weight)
        if not missing_glyphs(face, text):
            return face
    raise StudioError("MISSING_GLYPH", f"no installed font can draw: {missing_glyphs(font(size, lang, weight), text)}", "validation")


# --- project folders ------------------------------------------------------------------------------------------------

def home() -> Path:
    return Path(os.environ.get("MARKETINGSTUDIO_HOME") or ROOT / "workspace").resolve()


def project_dir(project_id: str, *parts: str) -> Path:
    path = home() / "projects" / project_id
    for p in parts:
        path /= p
    path.mkdir(parents=True, exist_ok=True)
    return path
