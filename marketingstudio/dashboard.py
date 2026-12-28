"""A static Korean dashboard of one project: one HTML file beside its outputs, no server."""
from __future__ import annotations

import os
from html import escape
from pathlib import Path

from . import registry
from .common import now, read_json, write_text

CSS = """
:root{color-scheme:dark;--bg:#0f131b;--panel:#171d29;--line:#2a3346;--text:#e6eaf2;--muted:#8f9bb3;--accent:#5cc8ff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.6 'Malgun Gothic',system-ui,sans-serif}
header,main{max-width:1180px;margin:0 auto;padding:16px}nav a{color:var(--accent);margin-right:14px;text-decoration:none}
h1{margin:0 0 4px}h2{margin:36px 0 10px;border-bottom:1px solid var(--line);padding-bottom:6px}
table{width:100%;border-collapse:collapse;background:var(--panel)}td,th{border:1px solid var(--line);padding:6px 10px;text-align:left;vertical-align:top}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:10px}.card{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:12px}
.card b{display:block;font-size:24px}.muted{color:var(--muted)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px}figure{margin:0;background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:8px}
img,video{width:100%;max-height:300px;object-fit:contain;background:#05070b}figcaption{font-size:12px;color:var(--muted);word-break:break-all}
.PASS{color:#6fdc8c}.WARNING{color:#ffd166}.NEEDS_HUMAN_REVIEW{color:#8ecbff}.BLOCKED,.FAIL{color:#ff7a85}
.scroll{overflow-x:auto}
"""


def _table(head, rows) -> str:
    cells = lambda tag, row: "".join(f"<{tag}>{c}</{tag}>" for c in row)
    return f'<div class="scroll"><table><tr>{cells("th", head)}</tr>' + "".join(f"<tr>{cells('td', r)}</tr>" for r in rows) + "</table></div>"


def _state(s: str) -> str:
    return f'<span class="{escape(s)}">{escape(s)}</span>'


def build(project) -> Path:
    base = project.out()
    target = base / "dashboard.html"
    rel = lambda p: escape(Path(os.path.relpath(p, base)).as_posix(), quote=True)
    rows = registry.latest(project.id)
    of = lambda *kinds: [r for r in rows if r["artifact_type"].split(".")[1] in kinds]

    def gallery(items) -> str:
        out = []
        for r in sorted(items, key=lambda r: r["file_path"]):
            path = Path(r["file_path"])
            if not path.is_file():
                continue
            media = f'<video controls preload="metadata" src="{rel(path)}"></video>' if path.suffix == ".mp4" else f'<a href="{rel(path)}"><img loading="lazy" src="{rel(path)}" alt=""></a>'
            label = " · ".join(x for x in (r["name"], r["language"], r["content_class"]) if x)
            out.append(f"<figure>{media}<figcaption>{escape(label)}<br>QA {_state(r['qa_status'])} · 승인 {escape(r['approval_status'])}</figcaption></figure>")
        return f'<div class="grid">{"".join(out)}</div>' if out else '<p class="muted">아직 없음</p>'

    def load(*parts):
        path = base.joinpath(*parts)
        return read_json(path) if path.is_file() else None

    strategy, library, report = load("strategy", "strategy.json"), load("highlights", "library.json"), load("reports", "marketing_qa.json")
    sections = []

    counts = {}
    for r in rows:
        counts[r["qa_status"]] = counts.get(r["qa_status"], 0) + 1
    readiness = report["publishing_readiness"] if report else None
    cards = [("산출물", len(rows)), ("QA 통과", counts.get("PASS", 0)), ("사람 검토 필요", counts.get("NEEDS_HUMAN_REVIEW", 0)),
             ("차단·실패", counts.get("BLOCKED", 0) + counts.get("FAIL", 0)), ("출시 준비", "완료" if readiness and readiness["ready"] else "미완료"),
             ("실제 마케팅 지표", "없음")]
    body = '<div class="cards">' + "".join(f'<div class="card">{escape(k)}<b>{escape(str(v))}</b></div>' for k, v in cards) + "</div>"
    if readiness:
        body += "<h3>출시 준비 항목</h3>" + _table(["항목", "상태", "내용"], [[escape(c["item"]), _state(c["state"]), escape(c["detail"])] for c in readiness["checks"]])
    sections.append(("overview", "개요", body))

    if strategy:
        body = f"<p><b>권장 메시지:</b> {escape(strategy['recommended_positioning']['message'])}<br>{escape(strategy['usp'])}</p>"
        body += _table(["메시지", "콘셉트", "점수(판단)", "사용"], [[escape(c["message"]), escape(c["concept"]), c["score"],
                       "가능" if c["usable"] else f'<span class="BLOCKED">{escape(c["blocked_reason"])}</span>'] for c in strategy["positioning"]])
        m = strategy["marketability"]
        body += f"<h3>홍보 가능성 {m['score']}/{m['max']}</h3>" + _table(["질문", "점수", "근거"], [[escape(i["question"]), i["score"], escape(i["evidence"])] for i in m["items"]])
        sections.append(("strategy", "전략", body))
        if strategy.get("competitors"):
            body = _table(["경쟁작", "각도", "관측 지표", "출처"], [[escape(c["name"]), escape(", ".join(c.get("marketing_angles", []))),
                          escape("; ".join(f"{x['metric']}={x['value']}" for x in c.get("observed_metrics", [])[:3]) or "-"),
                          " ".join(f'<a href="{escape(u, quote=True)}">{i + 1}</a>' for i, u in enumerate(c.get("source_urls", [])[:3]) if u.startswith("https://"))]
                          for c in strategy["competitors"]["competitors"]])
            sections.append(("market", "시장", body))
        body = _table(["날짜", "캠페인", "콘텐츠", "상태", "차단"], [[e["date"], escape(e["campaign_id"]), escape(e["content"]), e["publication_status"],
                      escape(", ".join(e["blocked_by"]) or "-")] for e in strategy["calendar"]])
        sections.append(("campaign", "캠페인", body))

    review = load("reports", "creative_evaluation.json")
    ranking = ""
    if review:
        ranking = (f"<h3>평가 순위</h3><p class='muted'>파일 검토 결과이며 클릭률 예측이 아닙니다. 판단: {escape(str(review['assessed_by']))}</p>"
                   + _table(["산출물", "점수", "평가한 배점", "사용 가능"],
                            [[escape(r["name"]), r["percent"], f"{r['out_of']}/100", "가능" if r["usable"] else _state(r["qa_status"])] for r in review["results"]]))
    sections.append(("creative", "크리에이티브", ranking + "<h3>키 아트·썸네일</h3>" + gallery(of("key_art", "thumbnail")) + "<h3>로고·아이콘·플랫폼 이미지</h3>"
                     + gallery(of("logo", "app_icon", "steam_capsule", "platform_banner")) + "<h3>스토어 스크린샷</h3>" + gallery(of("store_screenshot"))))
    body = gallery(of("trailer", "short_video", "gif")) + "<h3>원본 녹화</h3>" + gallery(of("gameplay_recording"))
    if library:
        body += "<h3>하이라이트 라이브러리 (상위 12)</h3>" + _table(["클립", "구간", "점수", "신호", "입력 이벤트"], [
            [escape(c["clip_id"]), f"{c['start_time']}–{c['end_time']}s", c["quality_score"], escape(", ".join(c["visual_tags"])), escape(", ".join(c["game_events"]))]
            for c in sorted(library, key=lambda c: -c["quality_score"])[:12]])
    missing = load("videos", "capture_requests.json")
    if missing:
        body += "<h3>촬영 요청 (실제 장면 없음)</h3>" + _table(["타임라인", "목적", "조건"], [[escape(r["timeline"]), escape(r.get("purpose") or "-"), escape(str(r["clip_query"]))] for r in missing])
    sections.append(("video", "영상", body))

    documents = of("store_description", "brand_guide", "strategy", "audience_profile", "campaign_plan", "competitor_report", "press_kit")
    sections.append(("docs", "문서", _table(["문서", "종류", "언어"], [[f'<a href="{rel(r["file_path"])}">{escape(r["name"])}</a>', escape(r["artifact_type"].split(".")[1]),
                    escape(r["language"] or "-")] for r in documents])))
    if report:
        issues = [[escape(Path(r.get("file", r["artifact_id"])).name), _state(i["state"]), escape(i["code"]), escape(i["message"])]
                  for r in report["results"] for i in r["issues"] if i["code"] != "VISUAL_REVIEW"]
        sections.append(("qa", "QA", _table(["파일", "상태", "코드", "내용"], issues) if issues else "<p>자동 검사에서 문제 없음</p>"))

    nav = "".join(f'<a href="#{i}">{t}</a>' for i, t, _ in sections)
    page = (f'<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{escape(project.spec['game_title'])} · Marketing Studio</title><style>{CSS}</style>"
            f"<header><h1>{escape(project.spec['game_title'])}</h1><p class='muted'>빌드 단계 {escape(project.spec.get('build_stage', '?'))} · {now()} 생성 · 게시는 사용자 승인 필요</p><nav>{nav}</nav></header><main>"
            + "".join(f'<section id="{i}"><h2>{t}</h2>{b}</section>' for i, t, b in sections) + "</main></html>")
    return write_text(target, page)
