"""Highlight candidates from a gameplay video: deterministic signals first, judgement later.

Signals per analysis frame (small grayscale/RGB copies, streamed from ffmpeg, nothing written to disk):
motion (pixel change), brightness, colourfulness and visual change of the play area; audio loudness if there is sound;
and the events of a capture or game log, which carry the most weight because they say what happened.

The score ranks windows of one video against each other. It does not predict how viewers react.
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import numpy as np

from .common import VERSION, StudioError, probe, read_json, sha256, tool

WIDTH, HEIGHT, RATE = 160, 90, 10
EFFECT_SECONDS = 1.5      # how long after a logged event its effect is counted
# Weight of an event label (prefix match). Unknown labels count as 1.
EVENT_WEIGHTS = {"boss_kill": 5, "boss": 4, "weapon_evolution": 5, "mount_part": 3, "level_up": 3, "enemy_wave_clear": 4,
                 "explosion": 3, "buy_core": 2.5, "buy_rate": 2, "buy_crit": 2, "buy": 1}
WEIGHTS = {"motion": 0.35, "change": 0.15, "color": 0.15, "brightness": 0.10, "audio": 0.10, "events": 0.15}


def _frames(video: Path, roi: list[float] | None):
    crop = ""
    if roi:
        x, y, w, h = roi
        crop = f"crop=iw*{w}:ih*{h}:iw*{x}:ih*{y},"
    cmd = [tool("ffmpeg"), "-v", "error", "-i", str(video), "-vf", f"{crop}fps={RATE},scale={WIDTH}:{HEIGHT}",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    size = WIDTH * HEIGHT * 3
    process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        while len(chunk := process.stdout.read(size)) == size:
            yield np.frombuffer(chunk, np.uint8).reshape(HEIGHT, WIDTH, 3).astype(np.float32) / 255.0
    finally:
        process.stdout.close()
        process.wait()


def _loudness(video: Path, count: int) -> np.ndarray:
    raw = subprocess.run([tool("ffmpeg"), "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", "8000", "-f", "f32le", "-"],
                         capture_output=True, timeout=600).stdout
    samples = np.frombuffer(raw, np.float32)
    step = 8000 // RATE
    out = np.zeros(count, np.float32)
    for i in range(min(count, len(samples) // step)):
        out[i] = float(np.sqrt(np.mean(samples[i * step:(i + 1) * step] ** 2)))
    return out


def signals(video: Path, roi: list[float] | None = None) -> dict[str, np.ndarray]:
    motion, brightness, color, hist = [], [], [], []
    previous = None
    for frame in _frames(video, roi):
        gray = frame.mean(axis=2)
        motion.append(0.0 if previous is None else float((np.abs(gray - previous) > 0.08).mean()))
        previous = gray
        brightness.append(float(gray.mean()))
        rg = frame[..., 0] - frame[..., 1]
        yb = (frame[..., 0] + frame[..., 1]) / 2 - frame[..., 2]
        color.append(float(np.hypot(rg.std(), yb.std()) + 0.3 * np.hypot(rg.mean(), yb.mean())))
        hist.append(np.histogram(gray, bins=16, range=(0, 1))[0] / gray.size)
    if not motion:
        raise StudioError("INVALID_MEDIA", f"no video frames in {video.name}", "artifact")
    hist = np.array(hist)
    change = np.r_[0.0, np.abs(np.diff(hist, axis=0)).sum(axis=1) / 2]
    return {"motion": np.array(motion), "brightness": np.array(brightness), "color": np.array(color), "change": change}


def _normalize(x: np.ndarray) -> np.ndarray:
    """Scale to 0..1 between the 5th and 98th percentile; a signal that barely varies stays 0."""
    low, high = np.percentile(x, 5), np.percentile(x, 98)
    if high - low < 1e-4:
        return np.zeros_like(x, dtype=float)
    return np.clip((x - low) / (high - low), 0, 1)


def event_track(events: list[dict], count: int) -> np.ndarray:
    track = np.zeros(count)
    for event in events:
        label = event.get("label", "")
        weight = next((w for key, w in sorted(EVENT_WEIGHTS.items(), key=lambda kv: -len(kv[0])) if label.startswith(key)), 1)
        at = int(event["t"] * RATE)
        for i in range(max(0, at), min(count, at + int(EFFECT_SECONDS * RATE))):   # the effect of an input shows just after it
            track[i] = max(track[i], weight / 5)
    return track


def detect(video: Path | str, *, events: list[dict] | None = None, length: float = 4.0, count: int = 8,
           roi: list[float] | None = None, min_gap: float = 1.0) -> dict[str, Any]:
    """The best non-overlapping windows of a video, with the reason for each score."""
    video = Path(video).resolve()
    facts = probe(video)
    if not facts["has_video"]:
        raise StudioError("INVALID_MEDIA", f"{video.name} has no video stream", "artifact")
    if facts["duration_s"] < length:
        raise StudioError("VIDEO_TOO_SHORT", f"the video is {facts['duration_s']:.1f} s, shorter than one clip of {length} s", "validation")
    raw = signals(video, roi)
    n = len(raw["motion"])
    tracks = {k: _normalize(v) for k, v in raw.items()}
    tracks["audio"] = _normalize(_loudness(video, n)) if facts["has_audio"] else np.zeros(n)
    tracks["events"] = event_track(events or [], n)
    used = {k: w for k, w in WEIGHTS.items() if tracks[k].any()}       # a missing signal does not lower every score
    total = sum(used.values()) or 1.0
    combined = sum(tracks[k] * (w / total) for k, w in used.items()) if used else np.zeros(n)

    size = int(length * RATE)
    means = np.convolve(combined, np.ones(size) / size, mode="valid")
    taken: list[tuple[int, int]] = []
    clips = []
    for start in np.argsort(-means, kind="stable"):
        start = int(start)
        if len(clips) == count:
            break
        end = start + size
        if any(start < b + min_gap * RATE and end > a - min_gap * RATE for a, b in taken):
            continue
        taken.append((start, end))
        parts = {k: round(float(tracks[k][start:end].mean()), 3) for k in used}
        inside = [e for e in events or [] if e["t"] < end / RATE and e["t"] + EFFECT_SECONDS > start / RATE]
        clips.append({"start_time": round(start / RATE, 2), "end_time": round(end / RATE, 2), "duration": length,
                      "score": round(float(means[start]) * 100, 1), "signals": parts,
                      "game_events": sorted({e["label"] for e in inside}),
                      "visual_tags": _tags(parts)})
    for rank, clip in enumerate(sorted(clips, key=lambda c: -c["score"]), 1):
        clip["rank"] = rank
    return {"source_video": str(video), "source_checksum": sha256(video), "video_facts": facts,
            "method": {"tool": f"marketingstudio {VERSION} highlights", "analysis_fps": RATE, "weights_used": used, "roi": roi,
                       "note": "score ranks windows within this video only; it is not a view or click prediction"},
            "clips": sorted(clips, key=lambda c: c["rank"]),
            "timeline": [round(float(v), 3) for v in combined[::RATE]]}


def _tags(parts: dict[str, float]) -> list[str]:
    names = {"motion": "high_motion", "color": "colorful", "brightness": "bright", "change": "screen_change",
             "audio": "loud", "events": "game_event"}
    return [names[k] for k, v in parts.items() if v >= 0.5]


def library(project_id: str, detection: dict[str, Any], capture_record: dict | None = None) -> list[dict[str, Any]]:
    """Turn detected windows into Highlight Library entries."""
    record = capture_record or {}
    source = detection["source_video"]
    stem = Path(source).stem
    facts = detection["video_facts"]
    return [{
        "clip_id": f"{stem}_{int(c['start_time'] * 10):05d}", "project_id": project_id, "build_id": record.get("build_id"),
        "source_video": source, "source_checksum": detection["source_checksum"],
        "start_time": c["start_time"], "end_time": c["end_time"], "duration": c["duration"],
        "resolution": [facts["width"], facts["height"]], "fps": facts["fps"], "scene": record.get("scene"),
        "game_events": c["game_events"], "visual_tags": c["visual_tags"],
        "audio_tags": [] if facts["has_audio"] else ["no_audio"], "marketing_concepts": [],
        "quality_score": c["score"],
        "gameplay_verification_status": "verified_capture" if record.get("source_build") else "unverified_source",
        "license_status": "own_game_capture" if record.get("source_build") else "unknown",
    } for c in detection["clips"]]


def load_events(path: Path | str | None) -> list[dict]:
    if not path:
        return []
    data = read_json(path)
    return data["events"] if isinstance(data, dict) else data
