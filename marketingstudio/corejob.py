"""AI Game Studio Core job adapter (cli, job_request in, job_result out).

  python -m marketingstudio.corejob health
  python -m marketingstudio.corejob run --request FILE --result FILE

Everything a job writes goes into its output_dir. Core registers the files; this program registers nothing in Core.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from . import copydeck, highlights, platforms, strategy
from . import spec as spec_module
from .common import EXIT_CODES, ROOT, STUDIO_ID, VERSION, StudioError, font, tool, write_json


def _input_artifact(request: dict, role: str) -> dict:
    items = request.get("artifacts", {}).get(role)
    if not items or not items[0].get("file_path"):
        raise StudioError("MISSING_INPUT", f"this job needs an artifact with role '{role}'", "validation")
    return items[0]


def _spec(data: dict) -> dict:
    spec_module.validate(data)
    return data


def create_strategy(request: dict, out: Path) -> tuple[dict, list]:
    data = request["input"]
    result = strategy.build(_spec(data["spec"]), data["strategy_input"], data.get("competitors"), out)
    best = result["recommended_positioning"]
    files = [{"name": "strategy", "artifact_type": f"{STUDIO_ID}.strategy", "file_path": "strategy.md", "mime_type": "text/markdown"},
             {"name": "audience", "artifact_type": f"{STUDIO_ID}.audience_profile", "file_path": "audience.md", "mime_type": "text/markdown"},
             {"name": "calendar", "artifact_type": f"{STUDIO_ID}.campaign_plan", "file_path": "content_calendar.md", "mime_type": "text/markdown"}]
    return {"recommended": best["id"], "rejected": [c["id"] for c in result["positioning"] if not c["usable"]]}, files


def render_store_pages(request: dict, out: Path) -> tuple[dict, list]:
    data = request["input"]
    report = copydeck.store_pages(data["copy_deck"], _spec(data["spec"]), out, data.get("glossary"), data.get("languages"), data.get("platforms"))
    files = [{"name": f"{Path(p).parent.name}-{Path(p).stem}", "artifact_type": f"{STUDIO_ID}.store_description",
              "file_path": Path(p).relative_to(out).as_posix(), "mime_type": "text/markdown"} for p in report["pages"]]
    files.append({"name": "copy-report", "artifact_type": f"{STUDIO_ID}.copy_report", "file_path": "copy_report.json"})
    blocked = sum(f["state"] in ("FAIL", "BLOCKED") for f in report["findings"])
    return {"pages": len(report["pages"]), "verdict": report["state"], "blocked_or_failed": blocked}, files


def detect_highlights(request: dict, out: Path) -> tuple[dict, list]:
    data = request["input"]
    source = _input_artifact(request, "video")
    events = data.get("events", [])
    found = highlights.detect(source["file_path"], events=events, count=data.get("count", 8), length=data.get("clip_seconds", 4.0), roi=data.get("play_area"))
    found["source_artifact"] = source["artifact_id"]
    write_json(out / "highlights.json", found)
    best = found["clips"][0] if found["clips"] else None
    return {"clips": len(found["clips"]), "best_start": best["start_time"] if best else None}, [
        {"name": "highlights", "artifact_type": f"{STUDIO_ID}.highlight_library", "file_path": "highlights.json"}]


def validate_asset(request: dict, out: Path) -> tuple[dict, list]:
    source = _input_artifact(request, "asset")
    report = platforms.validate_asset(source["file_path"], request["input"]["spec_id"])
    state = report["state"]
    verdict = "FAIL" if state in ("FAIL", "BLOCKED") else "PASS" if state == "PASS" else "WARNING"
    write_json(out / "asset_report.json", {
        "verdict": verdict, "issues": [{"code": i["code"], "severity": "error" if i["state"] == "FAIL" else "warning", "message": i["message"]} for i in report["issues"]],
        "metrics": {k: v for k, v in report["facts"].items() if isinstance(v, (int, float))}, "tool": {"name": STUDIO_ID, "version": VERSION},
        "subject": {k: source[k] for k in ("artifact_id", "name", "checksum")}})
    return {"verdict": verdict, "state": state}, [{"name": f"{source['name']}-platform-qa", "artifact_type": "qa_report", "file_path": "asset_report.json", "schema_ref": "qa_report@^1"}]


def capture_gameplay(request: dict, out: Path) -> tuple[dict, list]:
    from . import capture

    scenario = dict(request["input"]["scenario"])
    if not scenario.get("web_build"):
        raise StudioError("BAD_SCENARIO", "the scenario needs web_build, a folder with index.html", "validation")
    if not Path(scenario["web_build"]).is_absolute():                    # relative paths start at the studio folder
        scenario["web_build"] = str((ROOT / scenario["web_build"]).resolve())
    path = write_json(out / "scenario.json", scenario)
    record = capture.capture(path, out)
    video = Path(record["video"]).name
    return {"seconds": record["video_facts"]["duration_s"], "inputs": len(record["events"])}, [
        {"name": scenario["capture_id"], "artifact_type": f"{STUDIO_ID}.gameplay_recording", "file_path": video, "mime_type": "video/mp4"},
        {"name": f"{scenario['capture_id']}-log", "artifact_type": f"{STUDIO_ID}.capture_log", "file_path": f"{scenario['capture_id']}.capture.json"}]


OPERATIONS = {"create_strategy": create_strategy, "render_store_pages": render_store_pages, "detect_highlights": detect_highlights,
              "validate_asset": validate_asset, "capture_gameplay": capture_gameplay}


def run(request_file: Path, result_file: Path) -> int:
    try:
        request = json.loads(request_file.read_text(encoding="utf-8"))
        operation = OPERATIONS.get(request["capability_id"].rpartition(".")[2])
        if not operation:
            raise StudioError("UNKNOWN_CAPABILITY", f"this studio does not offer '{request['capability_id']}'", "unsupported")
        out = Path(request["output_dir"])
        out.mkdir(parents=True, exist_ok=True)
        os.environ["MARKETINGSTUDIO_HOME"] = str(out / "home")
        output, files = operation(request, out)
        result, code = {"status": "succeeded", "output": output, "artifacts": files, "provenance": {"tool": f"{STUDIO_ID} {VERSION}"}}, 0
    except StudioError as e:
        result, code = {"status": "failed", "error": e.info}, EXIT_CODES[e.category]
    except Exception as e:
        error = StudioError("STUDIO_CRASHED", f"{type(e).__name__}: {e}", "tool_failure")
        result, code = {"status": "failed", "error": error.info}, EXIT_CODES["tool_failure"]
    write_json(result_file, result)
    if code:
        print(result["error"]["message"], file=sys.stderr)
    return code


def health() -> int:
    checks = {}
    for name, probe in {"ffmpeg": lambda: tool("ffmpeg"), "ffprobe": lambda: tool("ffprobe"), "fonts": lambda: font(20),
                        "platform_specs": platforms.specs}.items():
        try:
            checks[name] = bool(probe())
        except StudioError:
            checks[name] = False
    ok = all(checks.values())
    print(json.dumps({"ok": ok, "studio_id": STUDIO_ID, "version": VERSION, "checks": checks}))
    return 0 if ok else EXIT_CODES["unavailable"]


def main() -> int:
    parser = argparse.ArgumentParser(prog="marketingstudio.corejob")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("health")
    job = commands.add_parser("run")
    job.add_argument("--request", type=Path, required=True)
    job.add_argument("--result", type=Path, required=True)
    args = parser.parse_args()
    return health() if args.command == "health" else run(args.request, args.result)


if __name__ == "__main__":
    sys.exit(main())
