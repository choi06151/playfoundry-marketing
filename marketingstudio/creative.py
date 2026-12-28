"""Creative evaluation: how well a marketing image does its job, with a reason for every point.

What can be measured (legibility, platform rules, file state) is measured. Identity, mechanic, difference,
audience and brand are judgements: they come from a named assessor in production.json, with reasons.
A criterion nobody assessed stays unassessed. The result is not a prediction of clicks.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import platforms, registry
from .common import StudioError, read_json

WEIGHTS = {"visual_clarity": 15, "game_identity": 15, "core_mechanic": 15, "differentiation": 15,
           "audience_fit": 10, "brand_consistency": 10, "platform_fit": 10, "technical_quality": 10}
MEASURED = ("visual_clarity", "platform_fit", "technical_quality")
NOTICE = "A structured review of the files, not a prediction of click-through or installs."


def measure(row: dict, inputs: dict[str, str]) -> dict[str, list]:
    """{criterion: [0-5, how it was measured]} for what the file itself can show."""
    path = Path(row["file_path"])
    found: dict[str, list] = {}
    generation = json.loads(row["generation"] or "{}")
    if registry.verify(row) != "present":
        return {"technical_quality": [0, "the file is missing or changed"]}
    stale = [n for n, checksum in generation.get("inputs", {}).items() if inputs.get(n) != checksum]
    found["technical_quality"] = [0, f"made from an older {', '.join(stale)}"] if stale else [5, "registered file, unchanged, made from the current inputs"]
    sidecar = path.with_suffix(path.suffix + ".json")
    seen = read_json(sidecar).get("readability", {}) if sidecar.is_file() else {}
    if "title_px_at_display" in seen:                                  # without a title, legibility is a judgement
        passed = [(2, seen["title_contrast_ratio"] >= 4.5), (2, seen["title_px_at_display"] >= 9), (1, seen["small_luminance_stddev"] >= 25)]
        found["visual_clarity"] = [sum(p for p, ok in passed if ok),
                                   f"title {seen['title_px_at_display']} px at {seen['display_size']}, contrast {seen['title_contrast_ratio']}:1"]
    if spec_id := generation.get("spec_id"):
        state = platforms.validate_asset(path, spec_id)["state"]
        found["platform_fit"] = [{"PASS": 5, "WARNING": 4, "NEEDS_HUMAN_REVIEW": 4}.get(state, 0), f"{spec_id}: {state}"]
    return found


def evaluate(rows: list[dict], judgements: dict[str, Any], inputs: dict[str, str]) -> dict[str, Any]:
    """judgements: {"assessed_by": str, "assets": {artifact name: {criterion: [0-5, reason]}}}"""
    assets = judgements.get("assets") or {}
    if assets and not judgements.get("assessed_by"):
        raise StudioError("NO_ASSESSOR", "evaluation judgements need assessed_by", "validation")
    by_name = {r["name"]: r for r in rows}
    if unknown := sorted(set(assets) - set(by_name)):
        raise StudioError("UNKNOWN_ASSET", f"judged but not produced: {', '.join(unknown)}", "not_found")
    results = []
    for name, judged in assets.items():
        for criterion, value in judged.items():
            if criterion not in WEIGHTS:
                raise StudioError("UNKNOWN_CRITERION", f"{name}: '{criterion}'", "validation")
            if not (isinstance(value, list) and len(value) == 2 and 0 <= value[0] <= 5 and str(value[1]).strip()):
                raise StudioError("BAD_JUDGEMENT", f"{name}.{criterion} needs [0-5, reason]", "validation")
        row = by_name[name]
        measured = measure(row, inputs)
        scores = {c: {"score": v[0], "reason": v[1], "from": "judgement"} for c, v in judged.items()}
        scores.update({c: {"score": v[0], "reason": v[1], "from": "measurement"} for c, v in measured.items()})   # measured wins
        possible = sum(WEIGHTS[c] for c in scores)
        points = sum(WEIGHTS[c] * s["score"] / 5 for c, s in scores.items())
        results.append({"name": name, "artifact_id": row["artifact_id"], "scores": scores,
                        "points": round(points, 1), "out_of": possible, "percent": round(100 * points / possible, 1) if possible else 0.0,
                        "not_assessed": [c for c in WEIGHTS if c not in scores],
                        "qa_status": row["qa_status"], "usable": row["qa_status"] not in ("FAIL", "BLOCKED")})   # a score never lifts a block
    results.sort(key=lambda r: (not r["usable"], bool(r["not_assessed"]), -r["percent"]))
    return {"notice": NOTICE, "weights": WEIGHTS, "assessed_by": judgements.get("assessed_by"), "results": results}


def report(result: dict[str, Any]) -> str:
    lines = ["# 크리에이티브 평가", "", "파일을 기준으로 한 검토입니다. 클릭률이나 설치 수를 예측하지 않습니다.",
             f"판단 항목 평가자: {result['assessed_by']}. 측정 항목: {', '.join(MEASURED)}.", "",
             "| 순위 | 산출물 | 점수 | 평가한 배점 | 사용 가능 | 미평가 |", "|---|---|---|---|---|---|"]
    for n, r in enumerate(result["results"], 1):
        lines.append(f"| {n} | {r['name']} | {r['percent']} | {r['out_of']}/100 | {'예' if r['usable'] else '아니오 (' + r['qa_status'] + ')'} | {', '.join(r['not_assessed']) or '-'} |")
    for r in result["results"]:
        lines += ["", f"## {r['name']}", "", "| 항목 | 점수(0-5) | 방식 | 근거 |", "|---|---|---|---|",
                  *[f"| {c} | {s['score']} | {'측정' if s['from'] == 'measurement' else '판단'} | {s['reason']} |" for c, s in r["scores"].items()]]
    return "\n".join(lines) + "\n"
