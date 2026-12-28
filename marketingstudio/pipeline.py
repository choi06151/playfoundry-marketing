"""The stages of one marketing project. CLI, Core jobs and MCP all call these functions.

A project is a folder of inputs (see examples/modular_laser_idle):
  marketing_spec.json  brand.json  copy.json  glossary.json  strategy_input.json  competitors.json
  production.json (stills, image list, audio)  capture*.json  videos/*.json (timelines)
Outputs go to <home>/projects/<project_id>/ and are recorded in the registry.
"""
from __future__ import annotations

import shutil
import zipfile
from pathlib import Path
from typing import Any

from PIL import Image

from . import capture, copydeck, creative, highlights, images, platforms, qa, registry, strategy, video
from . import spec as spec_module
from .common import VERSION, StudioError, now, project_dir, read_json, sha256, write_json, write_text

FONT_NOTE = "text rendered with Windows system fonts; no font file is included"
ILLUSTRATION = "drawn by marketingstudio from the game's shapes and colours; no third-party art; " + FONT_NOTE
CAPTURE = "captured from the project's own build; " + FONT_NOTE


class Project:
    def __init__(self, folder: Path | str):
        self.folder = Path(folder).resolve()
        if not (self.folder / "marketing_spec.json").is_file():
            raise StudioError("PROJECT_NOT_FOUND", f"no marketing_spec.json in {self.folder}", "not_found")
        self.spec = spec_module.load(self.folder / "marketing_spec.json")
        self.id = self.spec["project_id"]

    def out(self, *parts: str) -> Path:
        return project_dir(self.id, *parts)

    def input(self, name: str, required: bool = True) -> dict | None:
        path = self.folder / name
        if path.is_file():
            return read_json(path)
        if required:
            raise StudioError("MISSING_INPUT", f"this stage needs {name} in {self.folder}", "not_found")
        return None

    def brand(self) -> dict:
        self.input("brand.json")
        return images.load_brand(self.folder / "brand.json")

    def deck(self) -> dict:
        self.input("copy.json")
        return copydeck.load(self.folder / "copy.json")

    def input_hashes(self) -> dict[str, str]:
        """The files whose change makes earlier output out of date."""
        names = ("marketing_spec.json", "brand.json", "copy.json")
        return {n: sha256(self.folder / n) for n in names if (self.folder / n).is_file()}

    def add(self, path: Path, kind: str, **kwargs) -> dict:
        kwargs.setdefault("sources", [])
        if kwargs.get("content_class") != "gameplay_capture":             # untouched footage does not depend on copy or brand
            kwargs["generation"] = {**(kwargs.get("generation") or {}), "inputs": self.input_hashes()}
        return registry.register(self.id, path, f"marketing-studio.{kind}", **kwargs)

    # --- research and strategy ------------------------------------------------------------------------------------

    def strategy(self) -> dict[str, Any]:
        out = self.out("strategy")
        result = strategy.build(self.spec, self.input("strategy_input.json"), self.input("competitors.json", required=False), out)
        for name, kind in [("strategy.md", "strategy"), ("audience.md", "audience_profile"), ("content_calendar.md", "campaign_plan"),
                           ("competitors.md", "competitor_report")]:
            if (out / name).is_file():
                self.add(out / name, kind, license="own text", content_class="document", language="ko",
                         generation={"tool": f"marketingstudio {VERSION}", "judgements_by": result["assessed_by"]})
        best = result["recommended_positioning"]
        return {"recommended": best["message"], "concept": best["concept"], "score": best["score"],
                "rejected": [c["id"] for c in result["positioning"] if not c["usable"]],
                "marketability": f"{result['marketability']['score']}/{result['marketability']['max']}", "files": str(out)}

    def brand_guide(self) -> dict[str, Any]:
        brand, out = self.brand(), self.out("brand")
        logos = images.logo_set(brand, out / "logos")
        for path in logos:
            self.add(path, "logo", license=ILLUSTRATION, content_class="promotional_illustration")
        colors = "\n".join(f"| {k} | `{v}` | {brand.get('color_sources', {}).get(k, '-')} |" for k, v in brand["colors"].items())
        text_contrast = images.contrast_ratio(images.rgb(brand["colors"]["text"]), images.rgb(brand["colors"]["background"]))
        rows = lambda items: "\n".join(f"- {i}" for i in items)
        competitors = self.input("competitors.json", required=False) or {"competitors": []}
        taken = {c["name"].lower() for c in competitors["competitors"]}
        names = "\n".join(f"| {n['name']} | {len(n['name'])} | {'조사한 경쟁작과 같음' if n['name'].lower() in taken else '조사한 목록에는 없음'} | {n['note']} |"
                          for n in brand.get("name_candidates", []))
        guide = f"""# 브랜드 가이드: {brand['title']}

## 색
| 이름 | 값 | 출처 |
|---|---|---|
{colors}

본문 글자와 배경의 대비: {text_contrast:.1f}:1

## 서체
{rows(f"{k}: {v}" for k, v in brand.get('typography', {}).items())}

## 톤과 말투
{brand.get('tone', '-')}

{rows(brand.get('voice_rules', []))}

## 구성 규칙
{rows(brand.get('composition_rules', []))}

- 배경: {brand.get('background_style', '-')}
- 조명: {brand.get('lighting', '-')}
- UI: {brand.get('ui_presentation', '-')}
- 캐릭터: {brand.get('character_presentation', '-')}

## 금지
{rows(brand.get('prohibited', []))}

## 현지화
{rows(brand.get('localization_rules', []))}

## 로고
`logos/`의 가로형, 세로형, 흰색, 어두운 색.

## 이름 후보
| 이름 | 글자 수 | 충돌 확인 | 메모 |
|---|---|---|---|
{names}

충돌 확인은 수집한 경쟁작 {len(taken)}개와의 비교뿐입니다. 스토어 전체 검색과 상표 확인은 하지 않았고, 확정 전에 전문 상표 검토가 필요합니다.
"""
        path = write_text(out / "brand_guide.md", guide)
        self.add(path, "brand_guide", license="own text", content_class="document", language="ko")
        return {"guide": str(path), "logos": len(logos), "text_contrast": round(text_contrast, 1)}

    # --- capture and highlights -----------------------------------------------------------------------------------

    def capture(self, scenario: str = "capture.json") -> dict[str, Any]:
        path = Path(scenario) if Path(scenario).is_absolute() else self.folder / scenario
        record = capture.capture(path, self.out("capture"), base=self.folder)
        self.add(Path(record["video"]), "gameplay_recording", license=CAPTURE, content_class="gameplay_capture",
                 generation={"scenario": str(path), "build": record["source_build"], "build_id": record["build_id"]})
        return {"video": record["video"], "seconds": record["video_facts"]["duration_s"], "inputs": len(record["events"]),
                "effective_fps": record["effective_fps"]}

    def captures(self) -> dict[str, dict]:
        records = [read_json(p) for p in sorted(self.out("capture").glob("*.capture.json"))]
        return {r["capture_id"]: r for r in records}

    def highlights(self, count: int = 24, length: float = 4.0) -> dict[str, Any]:
        records = self.captures()
        if not records:
            raise StudioError("NO_CAPTURE", "no gameplay capture yet", "not_found")
        roi = (self.input("production.json", required=False) or {}).get("play_area")
        out, library = self.out("highlights"), []
        for capture_id, record in records.items():
            found = highlights.detect(record["video"], events=record["events"], count=count, length=length, roi=roi)
            write_json(out / f"{capture_id}.highlights.json", found)
            library += highlights.library(self.id, found, record)
        path = write_json(out / "library.json", library)
        self.add(path, "highlight_library", license=CAPTURE, content_class="gameplay_capture")
        return {"clips": len(library), "captures": list(records), "library": str(path)}

    def library(self) -> list[dict]:
        path = self.out("highlights") / "library.json"
        return read_json(path) if path.is_file() else []

    def stills(self) -> dict[str, Path]:
        """Named stills of real footage, listed in production.json as {name: {capture, t}}."""
        records, out, found = self.captures(), self.out("stills"), {}
        for name, item in (self.input("production.json").get("stills") or {}).items():
            record = records.get(item["capture"])
            if not record:
                raise StudioError("NO_CAPTURE", f"still '{name}' needs capture '{item['capture']}'", "not_found")
            found[name] = video.frame(Path(record["video"]), out / f"{name}.png", item["t"])
            self.add(found[name], "gameplay_still", license=CAPTURE, content_class="gameplay_capture", sources=[record["video"]])
        return found

    # --- images ---------------------------------------------------------------------------------------------------

    def images(self) -> dict[str, Any]:
        brand, deck, plan = self.brand(), self.deck(), self.input("production.json")
        stills = self.stills()
        made: list[dict] = []
        # A colour the profile says comes from the game has to be visible in real footage, or the art drifts from the game.
        claimed = {k: brand["colors"][k] for k, v in brand.get("color_sources", {}).items() if v.startswith("game")}
        absent = sorted(k for k, colour in claimed.items() if not any(images.colour_present(p, colour) for p in stills.values()))
        if absent:
            raise StudioError("BRAND_NOT_FROM_GAME", f"brand colours said to come from the game are in none of the stills: {', '.join(absent)}", "validation")

        def save(canvas, path: Path, kind: str, content: str, spec_id: str | None = None, lang: str | None = None, platform: str | None = None,
                 extra: dict | None = None, name: str | None = None):
            if canvas is not None:
                canvas.save(path)
            extra = dict(extra or {})
            if canvas is not None and any(t["role"] == "title" for t in canvas.texts):
                extra["readability"] = images.readability(canvas, tuple(extra.pop("display", (168, 94))))
            images.write_render_record(path, canvas, content, {"spec_id": spec_id, **extra})
            row = self.add(path, kind, name=name, license=CAPTURE if content == "gameplay_composite" else ILLUSTRATION, content_class=content,
                           platform=platform, language=lang, generation={"tool": f"marketingstudio {VERSION}", "spec_id": spec_id})
            made.append({"artifact_id": row["artifact_id"], "file": str(path), "spec_id": spec_id})

        source = deck["source_language"]
        text = lambda item, lang: deck["items"][item]["text"][lang]

        art = self.out("images", "keyart")
        for name, size in [("keyart_landscape", (3840, 2160)), ("keyart_portrait", (2160, 3840)), ("keyart_square", (2160, 2160))]:
            save(images.key_art(brand, size, tagline=text("tagline", source)), art / f"{name}.png", "key_art", "promotional_illustration")

        headlines = {k.removeprefix("thumb_"): text(k, source) for k in deck["items"] if k.startswith("thumb_")}
        thumbs = self.out("images", "thumbnails")
        candidates = images.thumbnails(brand, thumbs, headlines, stills, source)
        for name, concept, canvas, content in candidates:
            path = thumbs / f"{name}.jpg"
            save(canvas, path, "thumbnail", content, "youtube.thumbnail", source, "youtube", {"concept": concept})

        for spec_id, path, canvas in images.capsule_set(brand, self.out("images", "platform"), plan.get("image_specs", []), text("tagline", source)):
            platform = platforms.get(spec_id)["platform"]
            kind = "app_icon" if "icon" in spec_id else "steam_capsule" if platform == "steam" else "platform_banner"
            display = {"steam.small_capsule": (120, 45)}.get(spec_id, (231, 87) if platform == "steam" else (315, 250))
            if canvas is None:
                save(None, path, kind, "promotional_illustration", spec_id, source, platform)
            else:
                canvas_path = path
                save(canvas, canvas_path, kind, "promotional_illustration", spec_id, source, platform, {"display": display}, name=spec_id)

        for shot_set in plan.get("store_screenshots", []):
            spec = platforms.get(shot_set["spec_id"])
            for lang in shot_set["languages"]:
                folder = self.out("images", "screenshots", shot_set["spec_id"].replace(".", "_"), lang)
                for n, shot in enumerate(shot_set["shots"], 1):
                    if shot["still"] not in stills:
                        raise StudioError("MISSING_STILL", f"store screenshot needs still '{shot['still']}'", "not_found")
                    canvas = images.store_screenshot(brand, stills[shot["still"]], text(shot["caption"], lang),
                                                     (spec["width"], spec["height"]), lang=lang, crop_play=spec["height"] > spec["width"] and not shot.get("full_screen"))
                    name = f"{n:02}_{shot['still']}"
                    save(canvas, folder / f"{name}.png", "store_screenshot", "gameplay_composite", shot_set["spec_id"], lang, spec["platform"],
                         {"source_still": str(stills[shot["still"]]), "display": [spec["width"], spec["height"]]}, f"{shot_set['spec_id']}_{lang}_{name}")

        sheet = images.contact_sheet([Path(m["file"]) for m in made if "thumbnails" in m["file"] or "keyart" in m["file"]],
                                     self.out("images") / "contact_sheet.png")
        return {"images": len(made), "contact_sheet": str(sheet), "game_colours_verified": sorted(claimed)}

    # --- video ----------------------------------------------------------------------------------------------------

    def videos(self, only: str | None = None, kind_wanted: str | None = None) -> dict[str, Any]:
        """Render the timelines in videos/. A file with "trailer" in its name is a trailer, any other is a short."""
        brand, deck, plan = self.brand(), self.deck(), self.input("production.json")
        library = self.library()
        if not library:
            raise StudioError("NO_HIGHLIGHTS", "run highlight detection first", "not_found")
        cards = self.out("videos", "cards")
        done, missing, rendered = [], [], set()
        for timeline_file in sorted((self.folder / "videos").glob("*.json")):
            kind = "trailer" if "trailer" in timeline_file.stem else "short_video"
            if (only and timeline_file.stem != only) or (kind_wanted and kind != kind_wanted):
                continue
            rendered.add(timeline_file.stem)
            timeline = read_json(timeline_file)
            lang = timeline.get("language", deck["source_language"])
            size = tuple(timeline["resolution"])
            text = lambda item: deck["items"][item]["text"][lang]
            for shot in timeline["shots"]:
                if "caption_id" in shot:
                    shot["caption"] = {"text": text(shot.pop("caption_id")), "lang": lang}
                if shot["type"] == "card" and "image" not in shot:
                    card = images.key_art(brand, size, tagline=text(shot.pop("tagline_id", "end_card")), lang=lang)
                    shot["image"] = str(card.save(cards / f"{timeline_file.stem}_card.png"))
            if "disclaimer_id" in timeline:
                timeline["disclaimer"] = {"text": text(timeline.pop("disclaimer_id")), "lang": lang}
            if music := plan.get("music"):
                timeline.setdefault("music", dict(music))
            out = self.out("videos") / f"{timeline_file.stem}.mp4"
            try:
                record = video.render(timeline, out, brand=brand, library=library, base=self.folder)
            except StudioError as e:
                if e.code != "MISSING_CLIPS":
                    raise
                missing += [{"timeline": timeline_file.stem, **r} for r in e.info["details"]["capture_requests"]]
                continue
            row = self.add(out, kind, license=f"{CAPTURE}; music: {', '.join(record['licenses']) or 'none'}", content_class="gameplay_composite",
                           language=lang, platform=timeline.get("platform"), sources=sorted(record["sources"]),
                           generation={"timeline": str(out.with_suffix('.timeline.json'))})
            done.append({"artifact_id": row["artifact_id"], "file": str(out), "seconds": record["video_facts"]["duration_s"]})
        for item in plan.get("gifs", []):
            if only or kind_wanted:
                break
            record = self.captures()[item["capture"]]
            out = video.gif(Path(record["video"]), self.out("videos") / f"{item['name']}.gif", start=item["start"], duration=item["duration"], crop=item.get("crop"))
            row = self.add(out, "gif", license=CAPTURE, content_class="gameplay_capture", sources=[record["video"]])
            done.append({"artifact_id": row["artifact_id"], "file": str(out)})
        requests_file = self.out("videos") / "capture_requests.json"
        kept = [r for r in (read_json(requests_file) if requests_file.is_file() else []) if r["timeline"] not in rendered]
        write_json(requests_file, kept + missing)
        return {"videos": done, "capture_requests": missing}

    # --- store pages and press kit --------------------------------------------------------------------------------

    def store_pages(self, languages: list[str] | None = None, platform_names: list[str] | None = None) -> dict[str, Any]:
        out = self.out("store")
        report = copydeck.store_pages(self.deck(), self.spec, out, self.input("glossary.json", required=False), languages, platform_names)
        for page in report["pages"]:
            path = Path(page)
            self.add(path, "store_description", name=f"{path.parent.name}_{path.stem}", license="own text", content_class="document",
                     language=path.stem, platform=path.parent.name)
        competitors = self.input("competitors.json", required=False)
        if competitors:
            copydeck.keyword_report(self.deck(), self.spec, competitors, out)
        blocked = [f for f in report["findings"] if f["state"] in ("FAIL", "BLOCKED")]
        return {"pages": len(report["pages"]), "languages": report["languages"], "state": report["state"], "blocked_or_failed": blocked, "files": str(out)}

    def press_kit(self) -> dict[str, Any]:
        brand, deck, out = self.brand(), self.deck(), self.out("presskit")
        lang = deck["source_language"]
        text = lambda item: deck["items"][item]["text"][lang]
        verified = spec_module.verified_features(self.spec)
        rows = registry.latest(self.id)
        assets = [r for r in rows if r["artifact_type"].split(".")[1] in ("logo", "key_art", "store_screenshot", "trailer", "app_icon")
                  and r["language"] in (None, lang) and r["qa_status"] not in ("FAIL", "BLOCKED")]
        # Plain frames of the game, for the press to crop and caption themselves. They are not tied to a store.
        seen: set[str] = set()
        for name, path in self.stills().items():
            row = next(r for r in registry.latest(self.id, "marketing-studio.gameplay_still") if r["name"] == name)
            if row["checksum"] not in seen and row["qa_status"] not in ("FAIL", "BLOCKED"):   # two names can be one moment
                seen.add(row["checksum"])
                assets.append(row)
        fact = {"Title": self.spec["game_title"] + (" (working title)" if self.spec.get("title_status") == "working" else ""),
                "Developer": self.spec.get("developer", "unknown"), "Genre": ", ".join(self.spec["genre"]),
                "Status": self.spec.get("build_stage", "unknown"), "Release date": self.spec.get("release_date") or "not decided",
                "Price": self.spec.get("price_model") or "not decided", "Playable builds": ", ".join(sorted({b["platform"] for b in self.spec.get("available_builds", [])})) or "none",
                "Planned platforms": ", ".join(self.spec["platforms"]), "In-game languages": ", ".join(self.spec.get("languages_in_game", [])) or "unknown",
                "Press contact": "not provided — add only contact details the owner approved"}
        md = "\n".join([f"# {self.spec['game_title']} — Press Kit (draft, not for distribution)", "", "## Fact sheet", "| | |", "|---|---|",
                        *[f"| {k} | {v} |" for k, v in fact.items()], "", "## Overview", text("elevator_pitch"), "",
                        "## Features", *[f"- {f['feature']}" for f in verified.values()], "",
                        "## Assets", *[f"- assets/{r['artifact_type'].split('.')[1]}/{Path(r['file_path']).name}" for r in assets], "",
                        "## Asset usage", "Gameplay images and video show a prototype build; label them as such. Illustrations are promotional art, not screenshots.",
                        "Nothing here may be published before the owner's approval.", ""])
        write_text(out / "presskit.md", md)
        write_text(out / "index.html", _html_page(f"{self.spec['game_title']} — Press Kit", md, assets))
        # The page links to assets/ beside it, so the folder has to hold them as much as the zip does.
        shutil.rmtree(out / "assets", ignore_errors=True)
        files = [out / "presskit.md", out / "index.html"]
        for r in assets:
            copy = out / "assets" / r["artifact_type"].split(".")[1] / Path(r["file_path"]).name
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(r["file_path"], copy)
            files.append(copy)
        archive = out / f"{self.id}_presskit.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
            for path in files:
                zf.write(path, path.relative_to(out).as_posix())
        self.add(archive, "press_kit", license="own material; see each asset", content_class="document", language=lang,
                 sources=[r["artifact_id"] for r in assets])
        return {"zip": str(archive), "assets": len(assets), "pdf": "not implemented; print index.html from a browser"}

    # --- quality ----------------------------------------------------------------------------------------------------

    def qa(self) -> dict[str, Any]:
        results, inputs = [], self.input_hashes()
        for row in registry.latest(self.id):
            if row["content_class"] == "document":
                continue
            spec_id = registry_spec_id(row)
            result = qa.check_artifact(row, self.spec, spec_id, inputs)
            registry.set_qa(row["artifact_id"], result["state"])
            results.append(result)
        counts: dict[str, int] = {}
        for r in results:
            counts[r["state"]] = counts.get(r["state"], 0) + 1
        copy_report = self.out("store") / "copy_report.json"
        readiness = qa.publishing_readiness(self.spec, registry.latest(self.id), read_json(copy_report) if copy_report.is_file() else None)
        out = self.out("reports")
        report = {"project_id": self.id, "checked_at": now(), "counts": counts, "results": results, "publishing_readiness": readiness}
        write_json(out / "marketing_qa.json", report)
        lines = [f"# Marketing QA: {self.spec['game_title']}", "", f"검사한 파일 {len(results)}개: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())), "",
                 "## 출시 준비 상태", "| 항목 | 상태 | 내용 |", "|---|---|---|", *[f"| {c['item']} | {c['state']} | {c['detail']} |" for c in readiness["checks"]], "",
                 "## 자동 검사에서 나온 문제 (사람의 시각 검토 항목 제외)", "| 파일 | 상태 | 코드 | 내용 |", "|---|---|---|---|"]
        for r in results:
            for i in r["issues"]:
                if i["code"] != "VISUAL_REVIEW":
                    lines.append(f"| {r['artifact_id'].split(':')[2]} | {i['state']} | {i['code']} | {i['message']} |")
        write_text(out / "marketing_qa.md", "\n".join(lines) + "\n")
        return {"checked": len(results), "counts": counts, "ready_to_publish": readiness["ready"], "report": str(out / "marketing_qa.md")}

    def evaluate(self) -> dict[str, Any]:
        """Review of the images named in production.json "evaluation". Run after qa, so blocks are known."""
        judgements = self.input("production.json").get("evaluation") or {}
        if not judgements.get("assets"):
            return {"evaluated": 0, "note": 'nothing judged: add "evaluation" to production.json'}
        result = creative.evaluate(registry.latest(self.id), judgements, self.input_hashes())
        out = self.out("reports")
        write_json(out / "creative_evaluation.json", result)
        write_text(out / "creative_evaluation.md", creative.report(result))
        return {"evaluated": len(result["results"]), "notice": result["notice"],
                "ranking": [{k: r[k] for k in ("name", "percent", "out_of", "usable")} for r in result["results"]],
                "report": str(out / "creative_evaluation.md")}

    def run_all(self, *, recapture: bool = False) -> dict[str, Any]:
        """The whole chain. Existing captures are reused unless recapture is asked for."""
        done: dict[str, Any] = {"strategy": self.strategy(), "brand": self.brand_guide()}
        if recapture or not self.captures():
            done["capture"] = [self.capture(p.name) for p in sorted(self.folder.glob("capture*.json"))]
        done["highlights"] = self.highlights()
        done["images"] = self.images()
        done["videos"] = self.videos()
        done["store"] = self.store_pages()
        done["qa"] = self.qa()
        done["evaluation"] = self.evaluate()
        done["press_kit"] = self.press_kit()
        return done


def registry_spec_id(row: dict) -> str | None:
    import json
    return json.loads(row["generation"] or "{}").get("spec_id")


def _html_page(title: str, markdown: str, assets: list[dict]) -> str:
    """A small self-contained page: fact sheet text plus the assets beside it."""
    from html import escape

    body, table = [], False
    for line in markdown.splitlines():
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if set("".join(cells)) <= {"-"} or not any(cells):
                continue
            if not table:
                body.append("<table>")
                table = True
            body.append("<tr>" + "".join(f"<td>{escape(c)}</td>" for c in cells) + "</tr>")
            continue
        if table:
            body.append("</table>")
            table = False
        if line.startswith("## "):
            body.append(f"<h2>{escape(line[3:])}</h2>")
        elif line.startswith("# "):
            body.append(f"<h1>{escape(line[2:])}</h1>")
        elif line.startswith("- assets/"):
            continue
        elif line:
            body.append(f"<p>{escape(line.lstrip('- '))}</p>")
    media = []
    for r in assets:
        src = f"assets/{r['artifact_type'].split('.')[1]}/{escape(Path(r['file_path']).name)}"
        media.append(f'<video controls src="{src}"></video>' if src.endswith(".mp4") else f'<a href="{src}"><img src="{src}" alt="{escape(r["name"])}"></a>')
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><title>{escape(title)}</title><style>'
            "body{font:16px/1.6 system-ui;max-width:900px;margin:40px auto;padding:0 16px;background:#10131a;color:#e8ecf3}"
            "td{border:1px solid #2a3346;padding:4px 10px}table{border-collapse:collapse}img,video{max-width:280px;max-height:280px;margin:6px;background:#1b2130}"
            f"</style>{''.join(body)}<h2>Media</h2>{''.join(media)}</html>")
