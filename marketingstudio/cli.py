"""marketingstudio command line. Every command prints one JSON object; the exit code follows the error category."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import adapters, analytics, capture, dashboard, highlights, platforms, registry, video
from .common import EXIT_CODES, VERSION, StudioError, home, read_json, run, tool, write_json
from .pipeline import Project


def doctor() -> dict[str, Any]:
    checks: dict[str, Any] = {}
    for name, probe in {
        "ffmpeg": lambda: run([tool("ffmpeg"), "-version"]).stdout.decode().splitlines()[0],
        "ffprobe": lambda: tool("ffprobe"),
        "libx264": lambda: "libx264" in run([tool("ffmpeg"), "-hide_banner", "-encoders"]).stdout.decode() or False,
        "browser_for_capture": capture.browser_path,
    }.items():
        try:
            value = probe()
            checks[name] = {"ok": bool(value), "detail": str(value)}
        except StudioError as e:
            checks[name] = {"ok": False, "detail": e.info["message"]}
    from .common import font
    for lang in ("en", "ko", "zh-CN", "zh-TW", "ja"):
        try:
            checks[f"font_{lang}"] = {"ok": True, "detail": " ".join(font(20, lang).getname())}
        except StudioError as e:
            checks[f"font_{lang}"] = {"ok": False, "detail": e.info["message"]}
    checks["platform_specs"] = {"ok": bool(platforms.specs()), "detail": f"{len(platforms.specs())} specifications"}
    required = ["ffmpeg", "ffprobe", "libx264", "font_en", "platform_specs"]
    return {"ok": all(checks[k]["ok"] for k in required), "version": VERSION, "home": str(home()), "checks": checks}


def approve(artifact_id: str, decision: str, note: str) -> dict[str, Any]:
    """Approval is a person's decision: it needs a terminal and the artifact id typed again."""
    project_id = artifact_id.split(":")[0]
    row = next((r for r in registry.latest(project_id) if r["artifact_id"] == artifact_id), None)
    if not row:
        raise StudioError("ARTIFACT_NOT_FOUND", f"no current artifact '{artifact_id}'", "not_found")
    if decision == "approved" and row["qa_status"] in ("FAIL", "BLOCKED", "NOT_RUN"):
        raise StudioError("NOT_APPROVABLE", f"QA status is {row['qa_status']}", "conflict")
    if not sys.stdin.isatty():
        raise StudioError("NEEDS_A_PERSON", "run this command yourself in a terminal", "approval_required")
    print(f"{row['file_path']}\nQA: {row['qa_status']}\nType the artifact id to record '{decision}':", file=sys.stderr)
    if input().strip() != artifact_id:
        raise StudioError("NOT_CONFIRMED", "the typed id does not match", "cancelled")
    import getpass
    registry.record_approval(project_id, artifact_id, "publish", decision, getpass.getuser(), note)
    return {"artifact_id": artifact_id, "decision": decision, "published": False}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="marketingstudio", description="AI Game Marketing Studio")
    top = parser.add_subparsers(dest="group", required=True)

    def command(group: str, action: str | None = None, *, project: bool = False, help: str = ""):
        if group not in groups:
            p = top.add_parser(group, help=help if action is None else "")
            groups[group] = p.add_subparsers(dest="action", required=True) if action else p
        p = groups[group].add_parser(action, help=help) if action else groups[group]
        if project:
            p.add_argument("--project", type=Path, required=True, help="folder with marketing_spec.json and the other inputs")
        return p

    groups: dict[str, Any] = {}
    command("doctor", help="check tools, fonts and data")
    command("research", project=True, help="competitor report and strategy from the collected research")
    command("strategy", "create", project=True)
    command("campaign", "create", project=True)
    command("brand", "create", project=True)
    command("creative", "generate", project=True)
    command("creative", "evaluate", project=True, help="review the images judged in production.json")
    command("thumbnail", "generate", project=True)
    command("capsule", "generate", project=True)
    command("store-assets", "generate", project=True)
    p = command("gameplay", "capture", project=True)
    p.add_argument("--scenario", default="capture.json")
    p = command("highlights", "detect")
    p.add_argument("--project", type=Path)
    p.add_argument("--input", type=Path, help="any gameplay video (without a project)")
    p.add_argument("--events", type=Path)
    p.add_argument("--count", type=int, default=12)
    p.add_argument("--length", type=float, default=4.0)
    p.add_argument("--out", type=Path)
    p = command("highlights", "search", project=True)
    p.add_argument("--event", action="append")
    p.add_argument("--tag", action="append")
    p.add_argument("--phase", choices=["early", "mid", "late"])
    p = command("trailer", "generate", project=True)
    p.add_argument("--spec", help="name of a timeline in videos/ (without .json)")
    command("shorts", "generate", project=True)
    p = command("localize", project=True)
    p.add_argument("--languages", help="comma separated, e.g. en,ko,zh-CN,ja")
    p = command("store-page", "generate", project=True)
    p.add_argument("--platform", action="append", choices=["steam", "google_play", "app_store", "social"])
    command("presskit", "generate", project=True)
    p = command("qa", "validate")
    p.add_argument("--project", type=Path)
    p.add_argument("--file", type=Path)
    p.add_argument("--spec-id")
    command("report", "generate", project=True)
    command("run-all", project=True, help="every stage in order, reusing existing captures")
    command("platforms", "list").add_argument("--platform")
    command("artifacts", "list", project=True)
    p = command("analytics", "import", project=True)
    p.add_argument("--csv", type=Path, required=True)
    p.add_argument("--sample", action="store_true", help="made up demonstration data, kept apart from observations")
    command("analytics", "funnel", project=True).add_argument("--sample", action="store_true")
    command("analytics", "simulate").add_argument("--input", type=Path, required=True)
    command("experiment", "analyze").add_argument("--input", type=Path, required=True)
    p = command("experiment", "design")
    p.add_argument("--baseline", type=float, required=True)
    p.add_argument("--lift", type=float, required=True)
    command("integration", "check")
    command("import-design").add_argument("--brief", type=Path, required=True)
    p = command("approve", help="a person records a publish decision (nothing is published)")
    p.add_argument("--artifact", required=True)
    p.add_argument("--decision", choices=["approved", "rejected"], default="approved")
    p.add_argument("--note", default="")
    return parser


def dispatch(a: argparse.Namespace) -> dict[str, Any]:
    group, action = a.group, getattr(a, "action", None)
    if group == "doctor":
        return doctor()
    if group in ("research", "strategy", "campaign"):
        return Project(a.project).strategy()
    if group == "brand":
        return Project(a.project).brand_guide()
    if group == "creative" and action == "evaluate":
        return Project(a.project).evaluate()
    if group in ("creative", "thumbnail", "capsule", "store-assets"):
        return Project(a.project).images()                              # one renderer: all image kinds share their inputs
    if group == "gameplay":
        return Project(a.project).capture(a.scenario)
    if group == "highlights" and action == "detect":
        if a.input:
            found = highlights.detect(a.input, events=highlights.load_events(a.events), count=a.count, length=a.length)
            if a.out:
                write_json(a.out, found)
            return {"clips": found["clips"], "method": found["method"]}
        if not a.project:
            raise StudioError("MISSING_ARGUMENT", "give --project or --input", "validation")
        return Project(a.project).highlights(a.count, a.length)
    if group == "highlights":
        project = Project(a.project)
        length = {c["source_video"]: c for c in project.library()}
        from .common import probe
        query = {"events_any": a.event, "tags_any": a.tag, "phase": a.phase}
        return {"clips": video.find_clips(project.library(), query, lambda p: probe(Path(p))["duration_s"])[:10], "sources": list(length)}
    if group == "trailer":
        return Project(a.project).videos(a.spec, None if a.spec else "trailer")
    if group == "shorts":
        return Project(a.project).videos(kind_wanted="short_video")
    if group == "localize":
        return Project(a.project).store_pages(a.languages.split(",") if a.languages else None)
    if group == "store-page":
        return Project(a.project).store_pages(platform_names=a.platform)
    if group == "presskit":
        return Project(a.project).press_kit()
    if group == "qa":
        if a.file:
            if not a.spec_id:
                raise StudioError("MISSING_ARGUMENT", "--file needs --spec-id", "validation")
            return platforms.validate_asset(a.file, a.spec_id)
        if not a.project:
            raise StudioError("MISSING_ARGUMENT", "give --project or --file", "validation")
        return Project(a.project).qa()
    if group == "report":
        return {"dashboard": str(dashboard.build(Project(a.project)))}
    if group == "run-all":
        project = Project(a.project)
        done = project.run_all()
        done["dashboard"] = str(dashboard.build(project))
        return done
    if group == "platforms":
        return {"specs": platforms.listing(a.platform)}
    if group == "artifacts":
        return {"artifacts": [{**{k: r[k] for k in ("artifact_id", "file_path", "qa_status", "approval_status", "language")},
                               "file": registry.verify(r)} for r in registry.latest(Project(a.project).id)]}
    if group == "analytics":
        if action == "import":
            return analytics.import_csv(Project(a.project).id, a.csv, sample=a.sample)
        if action == "funnel":
            return analytics.funnel(Project(a.project).id, sample=a.sample)
        return analytics.simulate_budget(read_json(a.input))
    if group == "experiment":
        if action == "design":
            return {"trials_per_variant": analytics.sample_size(a.baseline, a.lift), "baseline": a.baseline, "relative_lift": a.lift, "alpha": 0.05, "power": 0.8}
        data = read_json(a.input)
        return analytics.analyze_experiment(data["variants"], planned_n=data.get("planned_trials_per_variant"))
    if group == "integration":
        return {"studios": adapters.status(), "core_manifest": adapters.core_check(), "web_builds": adapters.web_builds(),
                "audio_tracks": len(adapters.audio_tracks()), "design_briefs": len(adapters.design_briefs())}
    if group == "import-design":
        return {"marketing_spec_draft": adapters.import_design_brief(a.brief)}
    if group == "approve":
        return approve(a.artifact, a.decision, a.note)
    raise StudioError("UNKNOWN_COMMAND", group, "unsupported")


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    try:
        result = dispatch(args)
    except StudioError as e:
        print(json.dumps({"ok": False, "error": e.info}, ensure_ascii=False, indent=2))
        return EXIT_CODES[e.category]
    except Exception as e:
        print(json.dumps({"ok": False, "error": {"code": "INTERNAL", "message": f"{type(e).__name__}: {e}", "category": "internal"}}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({"ok": True, **result} if "ok" not in result else result, ensure_ascii=False, indent=2, default=str))
    return 0 if result.get("ok", True) else EXIT_CODES["unavailable"]


if __name__ == "__main__":
    sys.exit(main())
