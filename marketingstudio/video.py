"""Code based video editing: a timeline (JSON) becomes a finished video with ffmpeg.

The same timeline and source files give the same video again. The resolved timeline, with the exact source ranges used,
is saved next to the output, so it can be edited and rendered again.
"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from .common import VERSION, StudioError, probe, read_json, run, sha256, tool, write_json, write_text
from .images import Canvas

FADE = 0.25


def resolve(timeline: dict[str, Any], library: list[dict[str, Any]], base: Path) -> tuple[list[dict], list[dict]]:
    """Turn clip queries into source ranges. Returns (shots, capture requests for what does not exist)."""
    shots, requests, used = [], [], []
    durations: dict[str, float] = {}

    def source_length(path: str) -> float:
        if path not in durations:
            durations[path] = probe(Path(path))["duration_s"]
        return durations[path]

    for index, shot in enumerate(timeline["shots"]):
        shot = dict(shot)
        if shot["type"] == "clip" and "clip_query" in shot:
            found = find_clips(library, shot["clip_query"], source_length)
            need = shot["duration"] * shot.get("speed", 1.0)
            pick = next((c for c in found if not any(c["source_video"] == s and c["start_time"] < e and c["start_time"] + need > b for s, b, e in used)), None)
            if not pick:
                requests.append({"shot": index, "purpose": shot.get("purpose"), "clip_query": shot["clip_query"],
                                 "need_seconds": need, "reason": "no verified clip matches; nothing was substituted"})
                continue
            shot["source"] = pick["source_video"]
            shot["start"] = max(0.0, min(pick["start_time"], source_length(pick["source_video"]) - need))
            shot["clip_id"] = pick["clip_id"]
        if shot["type"] == "clip":
            source = Path(shot["source"])
            shot["source"] = str(source if source.is_absolute() else (base / source).resolve())
            need = shot["duration"] * shot.get("speed", 1.0)
            if shot["start"] + need > source_length(shot["source"]) + 0.05:
                raise StudioError("CLIP_OUT_OF_RANGE", f"shot {index} reads past the end of {source.name}", "validation")
            used.append((shot["source"], shot["start"], shot["start"] + need))
        shots.append(shot)
    return shots, requests


def find_clips(library: list[dict], query: dict, source_length=None) -> list[dict]:
    """Highlight Library search. 'phase' is early, mid or late in the source recording; 'at' is a time window."""
    found = []
    for clip in library:
        if query.get("events_any") and not set(query["events_any"]) & set(clip.get("game_events", [])):
            continue
        if query.get("tags_any") and not set(query["tags_any"]) & set(clip.get("visual_tags", [])):
            continue
        if query.get("min_score") and clip["quality_score"] < query["min_score"]:
            continue
        if query.get("phase") and source_length:
            third = min(2, int(clip["start_time"] / source_length(clip["source_video"]) * 3))
            if ("early", "mid", "late")[third] != query["phase"]:
                continue
        found.append(clip)
    key = (lambda c: c["start_time"]) if query.get("order") == "earliest" else (lambda c: -c["quality_score"])
    return sorted(found, key=key)


def _overlay(size: tuple[int, int], brand: dict, caption: dict | None, disclaimer: dict | None, path: Path,
             caption_box: list[float] | None = None) -> bool:
    """Captions and labels drawn with the same fonts as the images, on a transparent frame."""
    if not caption and not disclaimer:
        return False
    w, h = size
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    vertical = h > w
    x0, y0, x1, y1 = caption_box or ((0.05, 0.035, 0.95, 0.165) if vertical else (0.05, 0.77, 0.66, 0.93))
    for item, box, role in (
        (caption, (w * x0, h * y0, w * x1, h * y1), "caption"),
        (disclaimer, (w * 0.05, h * (0.95 if vertical else 0.945), w * (0.95 if vertical else 0.66), h * (0.985 if vertical else 0.99)), "label"),
    ):
        if not item:
            continue
        probe_canvas = Canvas(size, brand)
        probe_canvas.text(item["text"], box, lang=item.get("lang", "en"), role=role, max_lines=2 if role == "caption" else 1,
                          weight="bold" if role == "caption" else "regular")
        area = probe_canvas.texts[0]["box"]
        pad = int(min(w, h) * (0.016 if role == "caption" else 0.006))
        ImageDraw.Draw(layer).rounded_rectangle([area[0] - pad * 2, area[1] - pad, area[2] + pad * 2, area[3] + pad], radius=pad, fill=(6, 8, 14, 205))
        text_canvas = Canvas(size, brand, background="#000000")
        text_canvas.text(item["text"], box, lang=item.get("lang", "en"), role=role, max_lines=2 if role == "caption" else 1,
                         stroke=False, weight="bold" if role == "caption" else "regular")
        mask = text_canvas.image.convert("L")
        layer.paste(Image.new("RGBA", size, (255, 255, 255, 255)), (0, 0), mask)
    layer.save(path)
    return True


def _segment(shot: dict, size: tuple[int, int], fps: int, overlay: Path | None, out: Path, brand: dict):
    w, h = size
    duration = shot["duration"]
    frames = round(duration * fps)
    inputs: list[str] = []
    chain: list[str] = []
    if shot["type"] == "clip":
        speed = shot.get("speed", 1.0)
        inputs += ["-ss", f"{shot['start']:.3f}", "-t", f"{duration * speed + 0.5:.3f}", "-i", shot["source"]]
        base = f"[0:v]setpts=(PTS-STARTPTS)/{speed},fps={fps}"
        regions = shot.get("layout")
        if regions:                                                    # several parts of the screen, each placed on its own
            names = [f"r{i}" for i in range(len(regions))]
            chain.append(f"{base},split={len(regions)}" + "".join(f"[{n}]" for n in names))
            chain.append(f"color=c=0x{brand['colors']['background'].lstrip('#')}:s={w}x{h}:r={fps}:d={duration}[bg0]")
            for i, region in enumerate(regions):
                sx, sy, sw, sh = region["src"]
                dx, dy, dw, dh = region["dst"]
                chain.append(f"[r{i}]crop=iw*{sw}:ih*{sh}:iw*{sx}:ih*{sy},scale={int(dw * w) // 2 * 2}:{int(dh * h) // 2 * 2}:force_original_aspect_ratio=decrease:flags=lanczos[s{i}]")
                chain.append(f"[bg{i}][s{i}]overlay=x={int(dx * w)}+({int(dw * w)}-w)/2:y={int(dy * h)}+({int(dh * h)}-h)/2:shortest=1[bg{i + 1}]")
            chain.append(f"[bg{len(regions)}]null[v0]")
        else:
            crop = ""
            if shot.get("crop"):
                cx, cy, cw, ch = shot["crop"]
                crop = f",crop=iw*{cw}:ih*{ch}:iw*{cx}:ih*{cy}"
            chain.append(f"{base}{crop},scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos,"
                         f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=0x{brand['colors']['background'].lstrip('#')}[v0]")
        chain.append(f"[v0]tpad=stop_mode=clone:stop_duration={duration}[v1]")   # hold the last frame if the source ends
    elif shot["type"] == "card":
        inputs += ["-loop", "1", "-framerate", str(fps), "-t", f"{duration}", "-i", shot["image"]]
        zoom = float(shot.get("zoom", 0.04))
        chain.append(f"[0:v]scale={w * 2}:{h * 2}:force_original_aspect_ratio=increase,crop={w * 2}:{h * 2},"
                     f"zoompan=z='1+{zoom}*on/{max(1, frames)}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={w}x{h}:fps={fps}[v1]")
    else:
        raise StudioError("UNKNOWN_SHOT_TYPE", f"unknown shot type '{shot['type']}'", "validation")
    last = "v1"
    if overlay:
        inputs += ["-i", str(overlay)]
        chain.append(f"[{last}][1:v]overlay=0:0[v2]")
        last = "v2"
    fades = []
    if shot.get("fade_in"):
        fades.append(f"fade=t=in:st=0:d={FADE}")
    if shot.get("fade_out"):
        fades.append(f"fade=t=out:st={duration - FADE}:d={FADE}")
    # Captured frames and drawn cards differ in colour range and chroma position; every segment is converted to the same, or the joined
    # file changes format half way and a decoder restarts its filters there.
    chain.append(f"[{last}]{','.join(fades + ['setsar=1', 'scale=out_range=tv:out_chroma_loc=left', 'format=yuv420p', 'setparams=range=tv:chroma_location=left'])}[out]")
    run([tool("ffmpeg"), "-y", "-v", "error", *inputs, "-filter_complex", ";".join(chain), "-map", "[out]", "-frames:v", str(frames),
         "-r", str(fps), "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-an", str(out)], timeout=900)


def _audio_args(music: dict | None, sfx: list[dict], total: float, first_input: int) -> tuple[list[str], str]:
    inputs, chain, labels = [], [], []
    n = first_input
    if music:
        inputs += ["-stream_loop", "-1", "-i", music["path"]]
        chain.append(f"[{n}:a]atrim=0:{total},volume={music.get('volume', 0.8)},afade=t=in:d=0.4,afade=t=out:st={max(0, total - 1.5)}:d=1.5[m]")
        labels.append("[m]")
        n += 1
    for i, effect in enumerate(sfx):
        if effect["at"] >= total:
            continue
        inputs += ["-i", effect["path"]]
        delay = int(effect["at"] * 1000)
        chain.append(f"[{n}:a]volume={effect.get('volume', 0.8)},adelay={delay}|{delay}[e{i}]")
        labels.append(f"[e{i}]")
        n += 1
    if not labels:                                                     # platforms expect an audio track
        inputs += ["-f", "lavfi", "-t", f"{total}", "-i", "anullsrc=r=48000:cl=stereo"]
        return inputs, f"[{n}:a]anull[a]"
    chain.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=longest:normalize=0,"
                 f"apad,atrim=0:{total},loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a]")
    return inputs, ";".join(chain)


def _srt_time(t: float) -> str:
    ms = round(t * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def render(timeline_file: Path | str, out: Path, *, brand: dict, library: list[dict] | None = None, base: Path | None = None) -> dict[str, Any]:
    """Render a timeline. Raises MISSING_CLIPS with capture requests when footage does not exist."""
    timeline = read_json(timeline_file) if not isinstance(timeline_file, dict) else timeline_file
    base = base or (Path(timeline_file).parent if not isinstance(timeline_file, dict) else Path.cwd())
    for key in ("timeline_id", "resolution", "shots"):
        if key not in timeline:
            raise StudioError("BAD_TIMELINE", f"the timeline needs '{key}'", "validation")
    size = tuple(timeline["resolution"])
    fps = int(timeline.get("fps", 30))
    shots, requests = resolve(timeline, library or [], base)
    if requests:
        raise StudioError("MISSING_CLIPS", f"{len(requests)} shot(s) have no real footage", "not_found", capture_requests=requests)

    def absolute(value: str) -> str:
        path = Path(value)
        path = path if path.is_absolute() else (base / path).resolve()
        if not path.is_file():
            raise StudioError("MISSING_ASSET", f"no such file: {path}", "not_found")
        return str(path)

    for shot in shots:
        if shot["type"] == "card":
            shot["image"] = absolute(shot["image"])
    music = dict(timeline["music"]) if timeline.get("music") else None
    sfx = [dict(e) for e in timeline.get("sfx", [])]
    for item in ([music] if music else []) + sfx:
        item["path"] = absolute(item["path"])
        if not item.get("license"):
            raise StudioError("MISSING_LICENSE", f"no license recorded for {Path(item['path']).name}", "validation")

    out.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="ms-video-"))
    try:
        segments, captions, at = [], [], 0.0
        for i, shot in enumerate(shots):
            overlay = work / f"o{i}.png"
            has = _overlay(size, brand, shot.get("caption"), timeline.get("disclaimer") if shot["type"] == "clip" else None, overlay,
                           timeline.get("caption_box"))
            segment = work / f"s{i:02}.mp4"
            _segment(shot, size, fps, overlay if has else None, segment, brand)
            segments.append(segment)
            if shot.get("caption"):
                captions.append((at, at + shot["duration"], shot["caption"]["text"]))
            at += round(shot["duration"] * fps) / fps
        listing = write_text(work / "concat.txt", "".join(f"file '{s.name}'\n" for s in segments))
        audio_inputs, audio_chain = _audio_args(music, sfx, at, 1)
        part = work / "final.mp4"
        run([tool("ffmpeg"), "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(listing), *audio_inputs,
             "-filter_complex", audio_chain, "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
             "-t", f"{at:.3f}", "-map_metadata", "-1", "-movflags", "+faststart", str(part)], timeout=900)
        shutil.move(str(part), out)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    if captions:
        write_text(out.with_suffix(".srt"), "".join(f"{n}\n{_srt_time(a)} --> {_srt_time(b)}\n{t}\n\n" for n, (a, b, t) in enumerate(captions, 1)))
    record = {
        "tool": f"marketingstudio {VERSION} video", "output": str(out), "video_facts": probe(out),
        "timeline": {**timeline, "shots": shots, "music": music, "sfx": sfx},
        "sources": {s["source"]: sha256(Path(s["source"])) for s in shots if s["type"] == "clip"},
        "licenses": sorted({i["license"] for i in ([music] if music else []) + sfx}),
    }
    write_json(out.with_suffix(".timeline.json"), record)
    return record


def gif(source: Path, out: Path, *, start: float, duration: float, width: int = 640, fps: int = 12, crop: list[float] | None = None) -> Path:
    """An animated GIF of real footage."""
    out.parent.mkdir(parents=True, exist_ok=True)
    cut = f"crop=iw*{crop[2]}:ih*{crop[3]}:iw*{crop[0]}:ih*{crop[1]}," if crop else ""
    run([tool("ffmpeg"), "-y", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{duration:.3f}", "-i", str(source), "-filter_complex",
         f"{cut}fps={fps},scale={width}:-2:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=none", str(out)])
    return out


def frame(source: Path, out: Path, at: float) -> Path:
    """One still of real footage."""
    out.parent.mkdir(parents=True, exist_ok=True)
    run([tool("ffmpeg"), "-y", "-v", "error", "-ss", f"{at:.3f}", "-i", str(source), "-frames:v", "1", str(out)])
    if not out.is_file():
        raise StudioError("FRAME_OUT_OF_RANGE", f"no frame at {at} s in {source.name}", "validation")
    return out
