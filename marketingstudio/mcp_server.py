"""MCP server (stdio): python -m marketingstudio.mcp_server

Read-only tools and tools that write files into the studio workspace. There is no tool that publishes, spends money,
contacts anyone or records an approval: those stay with the user.
"""
from __future__ import annotations

import functools
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from . import analytics, claims, platforms, registry, spec as spec_module, video
from .common import VERSION, StudioError, probe
from .pipeline import Project

server = MCPServer("marketing-studio", version=VERSION, log_level="WARNING")
READ = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
WRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False)


def tool(annotations: ToolAnnotations):
    """Register a tool; an expected failure comes back as the studio's error object instead of an exception."""
    def wrap(function):
        @functools.wraps(function)
        def safe(*args, **kwargs):
            try:
                return function(*args, **kwargs)
            except StudioError as e:
                return {"ok": False, "error": e.info}
        return server.tool(annotations=annotations)(safe)
    return wrap


@tool(READ)
def list_platform_requirements(platform: str = "") -> dict[str, Any]:
    """Official asset specifications (size, format, duration) with source and verification date. platform: steam, google_play, app_store, youtube, tiktok, itch, taptap ... or empty for all."""
    return {"specs": platforms.listing(platform or None)}


@tool(READ)
def validate_platform_requirements(file_path: str, spec_id: str) -> dict[str, Any]:
    """Check an image or video file against one specification such as steam.header_capsule."""
    return platforms.validate_asset(file_path, spec_id)


@tool(READ)
def verify_marketing_claims(spec_path: str, text: str, feature_ids: list[str]) -> dict[str, Any]:
    """Check one public text against the verified features of a marketing_spec.json. Rule based; it cannot judge exaggeration."""
    issues = claims.check_text(text, feature_ids, spec_module.load(spec_path))
    return {"state": claims.state_of(issues), "issues": issues}


@tool(WRITE)
def create_marketing_strategy(project_dir: str) -> dict[str, Any]:
    """Build strategy, audience, competitor and calendar documents from the project's inputs."""
    return Project(project_dir).strategy()


@tool(WRITE)
def capture_gameplay(project_dir: str, scenario: str = "capture.json") -> dict[str, Any]:
    """Record the project's web build in a headless browser following a scenario file."""
    return Project(project_dir).capture(scenario)


@tool(WRITE)
def detect_gameplay_highlights(project_dir: str) -> dict[str, Any]:
    """Analyse all captures of the project and rebuild its highlight library."""
    return Project(project_dir).highlights()


@tool(READ)
def search_highlight_clips(project_dir: str, events_any: list[str] | None = None, tags_any: list[str] | None = None, phase: str = "", limit: int = 10) -> dict[str, Any]:
    """Search the highlight library by input events (buy_power, mount_part ...), visual tags (colorful, high_motion ...) and phase early/mid/late."""
    library = Project(project_dir).library()
    lengths = functools.lru_cache(maxsize=None)(lambda p: probe(Path(p))["duration_s"])
    return {"clips": video.find_clips(library, {"events_any": events_any, "tags_any": tags_any, "phase": phase or None}, lengths)[:limit]}


@tool(WRITE)
def generate_marketing_images(project_dir: str) -> dict[str, Any]:
    """Key art, thumbnails, capsules, icons and store screenshots. Needs captures."""
    return Project(project_dir).images()


@tool(WRITE)
def generate_videos(project_dir: str, timeline: str = "") -> dict[str, Any]:
    """Render trailer and short timelines from videos/*.json. Returns capture requests for footage that does not exist."""
    return Project(project_dir).videos(timeline or None)


@tool(WRITE)
def generate_store_description(project_dir: str, languages: list[str] | None = None) -> dict[str, Any]:
    """Check the copy deck and write store pages per platform and language. Submits nothing."""
    return Project(project_dir).store_pages(languages)


@tool(WRITE)
def generate_press_kit(project_dir: str) -> dict[str, Any]:
    """Draft press kit (Markdown, HTML, ZIP) from verified facts and assets."""
    return Project(project_dir).press_kit()


@tool(WRITE)
def validate_marketing_assets(project_dir: str) -> dict[str, Any]:
    """Run marketing QA on every registered asset and report publishing readiness."""
    return Project(project_dir).qa()


@tool(WRITE)
def evaluate_creative(project_dir: str) -> dict[str, Any]:
    """Score the images judged in production.json: measured criteria plus the assessor's own. Not a click prediction; blocks stay."""
    return Project(project_dir).evaluate()


@tool(READ)
def get_marketing_artifacts(project_dir: str) -> dict[str, Any]:
    """Newest version of every artifact with QA and approval status."""
    rows = registry.latest(Project(project_dir).id)
    return {"artifacts": [{k: r[k] for k in ("artifact_id", "artifact_type", "file_path", "language", "platform", "content_class", "qa_status", "approval_status")} for r in rows]}


@tool(READ)
def get_marketing_metrics(project_dir: str, sample: bool = False) -> dict[str, Any]:
    """Funnel totals of imported observations. Empty when nothing was imported; values are never invented."""
    return analytics.funnel(Project(project_dir).id, sample=sample)


@tool(READ)
def analyze_experiment(variants: list[dict], planned_trials_per_variant: int = 0) -> dict[str, Any]:
    """A/B statistics. variants: [{name, trials, successes}], control first."""
    return analytics.analyze_experiment(variants, planned_n=planned_trials_per_variant or None)


@tool(READ)
def simulate_marketing_budget(budget: float, cpm: float, ctr: float, install_rate: float, purchase_rate: float, average_revenue: float, platform_fee: float) -> dict[str, Any]:
    """Pessimistic, base and optimistic expectations from the given assumptions. A simulation, not a forecast."""
    return analytics.simulate_budget({"budget": budget, "cpm": cpm, "ctr": ctr, "install_rate": install_rate, "purchase_rate": purchase_rate,
                                      "average_revenue": average_revenue, "platform_fee": platform_fee})


def main() -> None:
    server.run("stdio")


if __name__ == "__main__":
    main()
