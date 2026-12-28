"""Quality checks of produced files. A check that cannot be automated says so instead of passing."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from . import platforms, registry
from .common import StudioError, probe, read_json, run, sha256, tool, worst


def _issue(state: str, code: str, message: str) -> dict[str, str]:
    return {"state": state, "code": code, "message": message}


def video_issues(path: Path) -> tuple[list[dict], dict]:
    facts = probe(path)
    issues = []
    if not facts["has_video"]:
        return [_issue("FAIL", "NO_VIDEO", "no video stream")], facts
    if facts.get("video_codec") != "h264":
        issues.append(_issue("WARNING", "CODEC", f"video codec {facts.get('video_codec')}; h264 is accepted everywhere"))
    if not facts["has_audio"]:
        issues.append(_issue("WARNING", "NO_AUDIO", "no audio stream"))
    # Decode everything once: broken files fail here; black stretches and silence are measured on the way.
    args = [tool("ffmpeg"), "-v", "info", "-nostats", "-i", str(path), "-vf", "blackdetect=d=0.5:pix_th=0.04:pic_th=0.995"]
    if facts["has_audio"]:
        args += ["-af", "volumedetect"]
    try:
        log = run([*args, "-f", "null", "-"], timeout=900).stderr.decode("utf-8", "replace")
    except StudioError:
        return issues + [_issue("FAIL", "DECODE_ERROR", "the file cannot be decoded")], facts
    formats = set(run([tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries", "frame=pix_fmt,color_range,color_space,chroma_location",
                       "-of", "csv=p=0", str(path)], timeout=900).stdout.decode().split())
    facts["frame_formats"] = sorted(formats)
    if len(formats) > 1:
        issues.append(_issue("WARNING", "MIXED_FORMAT", f"the picture format changes inside the file: {', '.join(sorted(formats))}"))
    black = [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", log)]
    facts["black_segments"] = black
    inside = [s for s in black if s[0] > 0.1 and s[1] < facts["duration_s"] - 0.1]
    if inside:
        issues.append(_issue("WARNING", "BLACK_FRAMES", f"black stretches at {', '.join(f'{a:.1f}-{b:.1f}s' for a, b in inside)}"))
    if m := re.search(r"max_volume: (-?[\d.]+) dB", log):
        facts["max_volume_db"] = float(m.group(1))
        if facts["max_volume_db"] > -0.1:
            issues.append(_issue("WARNING", "CLIPPING", "audio peaks reach 0 dB"))
        if facts["max_volume_db"] < -50:
            issues.append(_issue("WARNING", "SILENT", "the audio is silent"))
    expected = round(facts["duration_s"] * facts.get("fps", 0))
    if facts.get("frames") and expected and abs(facts["frames"] - expected) > max(2, expected * 0.02):
        issues.append(_issue("WARNING", "FRAME_COUNT", f"{facts['frames']} frames, about {expected} expected"))
    return issues, facts


def check_artifact(artifact: dict, spec: dict, spec_id: str | None = None, inputs: dict[str, str] | None = None) -> dict[str, Any]:
    """All checks that apply to one registered file."""
    path = Path(artifact["file_path"])
    issues: list[dict[str, str]] = []
    facts: dict[str, Any] = {}
    if registry.verify(artifact) != "present":
        return {"artifact_id": artifact["artifact_id"], "state": "FAIL", "issues": [_issue("FAIL", "FILE_CHANGED", "the file is missing or was changed after registration")], "facts": {}}
    suffix = path.suffix.lower()
    sidecar = path.with_suffix(path.suffix + ".json")
    record = read_json(sidecar) if sidecar.is_file() else {}
    if suffix == ".mp4":
        issues, facts = video_issues(path)
        timeline_file = path.with_suffix(".timeline.json")
        if timeline_file.is_file():
            timeline = read_json(timeline_file)
            facts["sources"] = list(timeline["sources"])
            for source, checksum in timeline["sources"].items():
                if not Path(source).is_file() or sha256(Path(source)) != checksum:
                    issues.append(_issue("NEEDS_HUMAN_REVIEW", "SOURCE_CHANGED", f"source footage changed: {Path(source).name}"))
            if spec.get("build_stage") != "released" and not timeline["timeline"].get("disclaimer"):
                issues.append(_issue("BLOCKED", "NO_PROTOTYPE_LABEL", "unreleased game footage without a label saying so"))
    if spec_id:
        report = platforms.validate_asset(path, spec_id)
        issues += report["issues"]
        facts.update(report["facts"])
    for note in record.get("readability", {}).get("issues", []):
        issues.append(note)
    if artifact.get("content_class") == "promotional_illustration" and "screenshot" in (spec_id or ""):
        issues.append(_issue("BLOCKED", "ILLUSTRATION_AS_SCREENSHOT", "a store screenshot has to show the game"))
    made_from = json.loads(artifact.get("generation") or "{}").get("inputs", {})
    if inputs and (stale := sorted(n for n, checksum in made_from.items() if inputs.get(n) != checksum)):
        issues.append(_issue("FAIL", "STALE_INPUT", f"made from an older {', '.join(stale)}; produce it again"))
    if not artifact.get("license"):
        issues.append(_issue("NEEDS_HUMAN_REVIEW", "NO_LICENSE", "no license recorded"))
    if artifact.get("platform") in ("android", "ios", "google_play", "app_store"):
        wanted = "android" if artifact["platform"] in ("android", "google_play") else "ios"
        if not any(b["platform"] == wanted for b in spec.get("available_builds", [])):
            issues.append(_issue("BLOCKED", "NO_BUILD_FOR_PLATFORM", f"there is no {wanted} build; this cannot be listed for that store yet"))
    if suffix in (".png", ".jpg", ".mp4", ".gif"):
        issues.append(_issue("NEEDS_HUMAN_REVIEW", "VISUAL_REVIEW", "appearance, taste and brand fit need a person"))
    return {"artifact_id": artifact["artifact_id"], "file": str(path), "spec_id": spec_id, "state": worst(i["state"] for i in issues), "issues": issues, "facts": facts}


def publishing_readiness(spec: dict, artifacts: list[dict], copy_report: dict | None, qa_gate: str | None = None) -> dict[str, Any]:
    """What still stands between this project and a store release. Marketing material alone never makes it ready."""
    builds = {b["platform"] for b in spec.get("available_builds", [])}
    checks: list[dict[str, str]] = []

    def check(name: str, ok: bool, detail: str, state: str = "BLOCKED"):
        checks.append({"item": name, "state": "PASS" if ok else state, "detail": detail})

    for platform in spec["platforms"]:
        check(f"build for {platform}", platform in builds, "available" if platform in builds else "no build")
    check("build stage", spec.get("build_stage") in ("release_candidate", "released"), spec.get("build_stage", "unknown"))
    check("QA Studio release gate", qa_gate == "PASS", qa_gate or "no QA report", "BLOCKED")
    by_type: dict[str, list] = {}
    for a in artifacts:
        by_type.setdefault(a["artifact_type"], []).append(a)
    for kind in ("store_screenshot", "app_icon", "trailer"):
        found = by_type.get(f"marketing-studio.{kind}", [])
        check(kind, bool(found), f"{len(found)} file(s)" if found else "none")
    blocked = [a["name"] for a in artifacts if a["qa_status"] in ("FAIL", "BLOCKED")]
    check("asset QA", not blocked, f"{len(blocked)} failed or blocked: {', '.join(blocked[:4])}{' ...' if len(blocked) > 4 else ''}" if blocked else "no failed assets")
    if copy_report:
        bad = [f for f in copy_report["findings"] if f["state"] in ("FAIL", "BLOCKED")]
        check("store copy", not bad, f"{len(bad)} failed or blocked texts" if bad else "no failed texts")
        check("native review", all(v == "approved" for v in copy_report["review_status"].values()), str(copy_report["review_status"]), "NEEDS_HUMAN_REVIEW")
    else:
        check("store copy", False, "not generated")
    for item, known in (("privacy policy", False), ("content rating", False), ("pricing", bool(spec.get("price_model"))), ("release date", bool(spec.get("release_date")))):
        check(item, known, "recorded" if known else "not recorded", "NEEDS_HUMAN_REVIEW")
    approved = [a for a in artifacts if a["approval_status"] == "approved"]
    check("user approval", bool(approved), f"{len(approved)} approved artifact(s)", "NEEDS_HUMAN_REVIEW")
    return {"ready": all(c["state"] == "PASS" for c in checks), "state": worst(c["state"] for c in checks), "checks": checks}
