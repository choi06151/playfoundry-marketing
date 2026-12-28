"""Strategy documents: positioning, personas, marketability, competitor view, campaigns and calendar.

The judgements (ratings, personas, messages) are written by a person or an agent into strategy_input.json. This module
checks them against the verified features, applies the gates and lays the result out. It does not invent market data.
"""
from __future__ import annotations

import datetime as dt
from collections import Counter
from pathlib import Path
from typing import Any

from .common import StudioError, now, write_json, write_text
from .spec import verified_features

CRITERIA = {"truth": 0.30, "difference": 0.15, "clarity": 0.15, "visual": 0.15, "audience_fit": 0.15, "distinct_from_competitors": 0.10}
QUESTIONS = {
    "one_sentence": "한 문장으로 설명할 수 있는가", "three_seconds": "3초 영상으로 핵심 재미가 전달되는가",
    "screenshot_genre": "스크린샷만으로 장르를 알 수 있는가", "strong_visual_moment": "시각적으로 강한 순간이 있는가",
    "differentiated": "경쟁작과 구분되는 특징이 있는가", "repeatable_content": "홍보 콘텐츠를 반복 생산할 수 있는가",
    "visible_progression": "진행에 따른 시각적 변화가 있는가", "shareable_moment": "공유하고 싶은 순간이 있는가",
}


def positioning(spec: dict, data: dict) -> list[dict[str, Any]]:
    """Rank candidates. A message that rests on something unverified is rejected whatever its score."""
    verified = verified_features(spec)
    ranked = []
    for c in data["positioning_candidates"]:
        missing = set(CRITERIA) - set(c["ratings"])
        if missing:
            raise StudioError("BAD_STRATEGY_INPUT", f"candidate '{c['id']}' lacks ratings: {', '.join(sorted(missing))}", "validation")
        score = round(sum(c["ratings"][k] / 5 * w for k, w in CRITERIA.items()) * 100, 1)
        unverified = [f for f in c["features"] if f not in verified]
        blocked = []
        if unverified:
            blocked.append(f"rests on unverified features: {', '.join(unverified)}")
        if c["ratings"]["truth"] < 3:
            blocked.append("does not match the game as it is")
        ranked.append({**c, "score": score, "usable": not blocked, "blocked_reason": "; ".join(blocked)})
    ranked.sort(key=lambda c: (not c["usable"], -c["score"]))
    return ranked


def marketability(data: dict) -> dict[str, Any]:
    answers = data["marketability"]
    missing = set(QUESTIONS) - set(answers)
    if missing:
        raise StudioError("BAD_STRATEGY_INPUT", f"marketability lacks: {', '.join(sorted(missing))}", "validation")
    total = sum(answers[k]["score"] for k in QUESTIONS)
    return {"score": total, "max": 2 * len(QUESTIONS),
            "weak_points": [QUESTIONS[k] for k in QUESTIONS if answers[k]["score"] == 0],
            "items": [{"id": k, "question": QUESTIONS[k], **answers[k]} for k in QUESTIONS]}


def competitor_view(competitors: dict) -> dict[str, Any]:
    items = competitors.get("competitors", [])
    angles = Counter(a for c in items for a in c.get("marketing_angles", []))
    return {"collected_at": competitors.get("collected_at"), "count": len(items),
            "angle_frequency": dict(angles.most_common()), "competitors": items, "gaps": competitors.get("gaps", []),
            "keywords": competitors.get("keywords", {}), "blocked": competitors.get("blocked", [])}


def calendar(data: dict, start: dt.date) -> list[dict[str, Any]]:
    """Every planned content item with its date and what has to exist first. Creating is not publishing."""
    entries = []
    for campaign in data["campaigns"]:
        first = start + dt.timedelta(days=campaign["start_offset_days"])
        for item in campaign["content_plan"]:
            entries.append({"date": (first + dt.timedelta(days=item["day"])).isoformat(), "campaign_id": campaign["campaign_id"],
                            "content": item["content"], "asset": item["asset"], "depends_on": item["depends_on"], "languages": item["languages"],
                            "approval_status": "not_requested", "publication_status": "not_published",
                            "blocked_by": campaign.get("blocked_by", [])})
    return sorted(entries, key=lambda e: (e["date"], e["campaign_id"]))


def campaigns(spec: dict, data: dict, start: dt.date) -> list[dict[str, Any]]:
    personas = {p["id"] for p in data["personas"]}
    out = []
    for c in data["campaigns"]:
        unknown = set(c["target_audience"]) - personas
        if unknown:
            raise StudioError("BAD_STRATEGY_INPUT", f"campaign '{c['campaign_id']}' targets unknown personas: {', '.join(unknown)}", "validation")
        first = start + dt.timedelta(days=c["start_offset_days"])
        out.append({**{k: v for k, v in c.items() if k not in ("content_plan", "start_offset_days", "duration_days")},
                    "project_id": spec["project_id"], "start_date": first.isoformat(),
                    "end_date": (first + dt.timedelta(days=c["duration_days"])).isoformat(),
                    "content_plan": c["content_plan"], "creative_assets": sorted({i["asset"] for i in c["content_plan"]}),
                    "actual_metrics": None, "approval_status": "not_requested"})
    return out


def build(spec: dict, data: dict, competitors: dict | None, out: Path, start: dt.date | None = None) -> dict[str, Any]:
    start = start or dt.date.today()
    ranked = positioning(spec, data)
    usable = [c for c in ranked if c["usable"]]
    if not usable:
        raise StudioError("NO_TRUTHFUL_POSITIONING", "no positioning candidate matches the verified game", "validation")
    personas = [{**p, "status": "hypothesis" if p.get("confidence") != "high" else "supported"} for p in data["personas"]]
    result = {
        "project_id": spec["project_id"], "generated_at": now(), "assessed_by": data.get("assessed_by"),
        "usp": data["usp"], "recommended_positioning": usable[0], "positioning": ranked,
        "jobs_to_be_done": data.get("jobs_to_be_done", []), "feature_benefit_map": data.get("feature_benefit_map", []),
        "personas": personas, "marketability": marketability(data), "design_suggestions": data.get("design_suggestions", []),
        "channels": data.get("channels", []), "budget": data.get("budget", {}), "launch_strategy": data.get("launch_strategy"),
        "campaigns": campaigns(spec, data, start), "calendar": calendar(data, start),
        "competitors": competitor_view(competitors) if competitors else None,
    }
    write_json(out / "strategy.json", result)
    write_json(out / "content_calendar.json", result["calendar"])
    write_text(out / "strategy.md", _markdown(spec, result))
    write_text(out / "audience.md", _audience(result))
    write_text(out / "content_calendar.md", _calendar_md(result["calendar"]))
    if result["competitors"]:
        write_text(out / "competitors.md", _competitors_md(result["competitors"]))
    return result


def _table(head: list[str], rows: list[list[Any]]) -> str:
    cell = lambda v: str(v).replace("|", "\\|").replace("\n", " ")
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in rows]
    return "\n".join(lines) + "\n"


def _markdown(spec: dict, r: dict) -> str:
    best, m = r["recommended_positioning"], r["marketability"]
    parts = [
        f"# 마케팅 전략: {spec['game_title']}",
        f"작성: {r['assessed_by']}\n\n평가 점수는 판단이며 시장 반응이 아닙니다. 빌드 단계: **{spec.get('build_stage', '모름')}**",
        "## 결론", f"- 권장 메시지: **{best['message']}** ({best['concept']}, {best['score']}점)\n- USP: {r['usp']}\n- 출시 전략: {r['launch_strategy']}",
        "## 포지셔닝 후보", _table(["메시지", "콘셉트", "점수", "사용", "이유"],
                             [[c["message"], c["concept"], c["score"], "가능" if c["usable"] else f"차단: {c['blocked_reason']}", c["reason"]] for c in r["positioning"]]),
        f"## 홍보 가능성 {m['score']}/{m['max']}", _table(["질문", "점수(0-2)", "근거"], [[i["question"], i["score"], i["evidence"]] for i in m["items"]]),
        "## 다른 Studio에 보낼 제안 (결정은 각 Studio)", _table(["대상", "제안", "이유"], [[s["to"], s["suggestion"], s["why"]] for s in r["design_suggestions"]]),
        "## 채널", _table(["채널", "역할", "시장", "비용", "승인 필요"], [[c["channel"], c["role"], ", ".join(c["markets"]), c["cost"], "예" if c["needs_approval"] else "아니오"] for c in r["channels"]]),
        "## 캠페인", _table(["id", "종류", "목표", "기간", "예산(USD)", "차단 사유"],
                         [[c["campaign_id"], c["type"], c["objective"], f"{c['start_date']} ~ {c['end_date']}", c["budget_usd"], ", ".join(c.get("blocked_by", [])) or "-"] for c in r["campaigns"]]),
    ]
    return "\n\n".join(parts) + "\n"


def _audience(r: dict) -> str:
    parts = ["# 타깃 고객", "실제 사용자 데이터가 없으므로 모든 Persona는 **가설**입니다."]
    for p in r["personas"]:
        rows = [[k, ", ".join(v) if isinstance(v, list) else v] for k, v in p.items() if k not in ("id", "name")]
        parts += [f"## {p['name']} ({p['status']}, 신뢰도 {p['confidence']})", _table(["항목", "내용"], rows)]
    return "\n\n".join(parts) + "\n"


def _calendar_md(entries: list[dict]) -> str:
    rows = [[e["date"], e["campaign_id"], e["content"], ", ".join(e["depends_on"]) or "-", "/".join(e["languages"]), e["publication_status"],
             ", ".join(e["blocked_by"]) or "-"] for e in entries]
    return "# 콘텐츠 캘린더\n\n날짜는 계획입니다. 게시는 사용자 승인 뒤에만 합니다.\n\n" + _table(["날짜", "캠페인", "콘텐츠", "선행 조건", "언어", "게시 상태", "차단"], rows)


def _competitors_md(v: dict) -> str:
    rows = []
    for c in v["competitors"]:
        metrics = "; ".join(f"{m['metric']}={m['value']}" for m in c.get("observed_metrics", [])[:3]) or "-"
        rows.append([c["name"], ", ".join(c.get("platforms", [])), ", ".join(c.get("marketing_angles", [])), metrics, c.get("verification_status"),
                     " ".join(f"[{i + 1}]({u})" for i, u in enumerate(c.get("source_urls", [])[:3]))])
    themes = []
    for c in v["competitors"]:
        t = c.get("review_themes", {})
        themes.append([c["name"], "; ".join(t.get("praise", [])) or "-", "; ".join(t.get("complaints", [])) or "-"])
    return "\n\n".join([
        f"# 경쟁작 마케팅 분석 ({v['collected_at']} 수집, {v['count']}개)",
        "관측 지표는 수집 시점에 공개 페이지에 보인 값입니다. 격차(gap)는 제한된 표본에서 추론한 것입니다.",
        _table(["게임", "플랫폼", "마케팅 각도", "관측 지표", "확인", "출처"], rows),
        "## 각도 빈도", _table(["각도", "게임 수"], [[k, n] for k, n in v["angle_frequency"].items()]),
        "## 리뷰 주제", _table(["게임", "칭찬", "불만"], themes),
        "## 추정한 빈틈", _table(["빈틈", "근거", "신뢰도"], [[g["gap"], g["evidence"], g["confidence"]] for g in v["gaps"]]),
    ]) + "\n"
