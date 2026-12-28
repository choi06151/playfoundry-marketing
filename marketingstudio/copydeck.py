"""Copy deck -> checked store pages per platform and language.

A deck is written by a person or an agent: every item has one text per language and the features it relies on.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from . import claims
from .common import StudioError, read_json, worst, write_json, write_text

PAGES = {
    "google_play": [("title", "google_title", "google_title"), ("short_description", "google_short", "google_short"), ("full_description", "google_full", "google_full")],
    "app_store": [("name", "apple_name", "apple_name"), ("subtitle", "apple_subtitle", "apple_subtitle"), ("keywords", "apple_keywords", "apple_keywords"), ("description", "google_full", "apple_description")],
    "steam": [("short_description", "steam_short", "steam_short"), ("about_this_game", "steam_about", "")],
    "social": [("pitch", "one_line_pitch", ""), ("elevator_pitch", "elevator_pitch", ""), ("social_post", "social_post", ""), ("video_caption", "video_caption", ""),
               ("developer_update", "developer_update", ""), ("ad_power", "ad_copy_power", ""), ("ad_parts", "ad_copy_parts", ""), ("ad_boss", "ad_copy_boss", ""), ("cta", "cta", "")],
}
LENGTH_KIND = {item: kind for fields in PAGES.values() for _, item, kind in fields if kind}
# A translation has to be written in its own script; this finds untranslated or mixed-up entries.
SCRIPT = {"ko": r"[가-힣]", "zh-CN": r"[一-鿿]", "zh-TW": r"[一-鿿]", "ja": r"[぀-ヿ一-鿿]"}
SIMPLIFIED_ONLY = "戏击关级组线队发开龙选强装轮钟镜"
TRADITIONAL_ONLY = "戲擊關級組線隊發開龍選強裝輪鐘鏡"
# Items that are short labels or lists; a missing script match is normal for numbers and arrows.
NO_SCRIPT_CHECK = {"apple_keywords"}


def load(path: Path | str) -> dict[str, Any]:
    deck = read_json(path)
    if not isinstance(deck.get("items"), dict) or not deck.get("source_language"):
        raise StudioError("BAD_COPY_DECK", "a copy deck needs 'source_language' and 'items'", "validation")
    return deck


def languages(deck: dict) -> list[str]:
    found: list[str] = []
    for item in deck["items"].values():
        found += [l for l in item["text"] if l not in found]
    return found


def check(deck: dict, spec: dict, glossary: dict | None = None, only: list[str] | None = None) -> dict[str, Any]:
    """Every item in every language. Returns issues per (item, language)."""
    langs = only or languages(deck)
    source = deck["source_language"]
    in_game = spec.get("languages_in_game") or []
    findings: list[dict[str, Any]] = []

    def add(item: str, lang: str, issues: list[dict]):
        findings.extend({"item": item, "language": lang, **i} for i in issues)

    for name, item in deck["items"].items():
        for lang in langs:
            text = item["text"].get(lang)
            if not text:
                add(name, lang, [{"state": "FAIL", "code": "MISSING_TRANSLATION", "message": "no text for this language"}])
                continue
            add(name, lang, claims.check_text(text, item.get("features", []), spec, kind=name))
            add(name, lang, claims.check_length(text, LENGTH_KIND.get(name, "")))
            if lang != source and name not in NO_SCRIPT_CHECK and lang in SCRIPT and not re.search(SCRIPT[lang], text):
                add(name, lang, [{"state": "FAIL", "code": "NOT_TRANSLATED", "message": f"the text has no {lang} characters"}])
            wrong = SIMPLIFIED_ONLY if lang == "zh-TW" else TRADITIONAL_ONLY if lang == "zh-CN" else ""
            if mixed := sorted(set(text) & set(wrong)):
                add(name, lang, [{"state": "WARNING", "code": "MIXED_CHINESE_SCRIPT", "message": f"characters of the other Chinese script: {''.join(mixed)}"}])
    for term, translations in (glossary or {}).get("terms", {}).items():
        for name, item in deck["items"].items():
            if term.lower() not in item["text"].get(source, "").lower():
                continue
            for lang in langs:
                text = item["text"].get(lang, "")
                if lang != source and text and term.lower() not in text.lower() and translations.get(lang, term) not in text:
                    add(name, lang, [{"state": "WARNING", "code": "GLOSSARY", "message": f"'{term}' should appear as '{translations.get(lang, term)}'"}])
    foreign = [l for l in langs if in_game and l not in in_game]
    notice = deck["items"].get("language_notice", {}).get("text", {})
    for lang in foreign:
        if not notice.get(lang):
            add("language_notice", lang, [{"state": "BLOCKED", "code": "NO_LANGUAGE_NOTICE", "message": "the game is not playable in this language and no text says so"}])
    review = {l: deck.get("review_status", {}).get(l, "needs_native_review") for l in langs}
    for lang, status in review.items():
        if status != "approved":
            add("(all)", lang, [{"state": "NEEDS_HUMAN_REVIEW", "code": "NATIVE_REVIEW", "message": f"not reviewed by a native speaker ({status})"}])
    return {"languages": langs, "findings": findings, "state": worst(f["state"] for f in findings), "review_status": review}


def store_pages(deck: dict, spec: dict, out: Path, glossary: dict | None = None, only: list[str] | None = None,
                platforms: list[str] | None = None) -> dict[str, Any]:
    """Write one page per platform and language. A text that fails or is blocked is left out and named."""
    report = check(deck, spec, glossary, only)
    blocked = {(f["item"], f["language"]): f["message"] for f in report["findings"] if f["state"] in ("FAIL", "BLOCKED")}
    pages = []
    for platform in platforms or list(PAGES):
        if platform not in PAGES:
            raise StudioError("UNKNOWN_PLATFORM", f"no store page layout for '{platform}'", "unsupported", known=list(PAGES))
        for lang in report["languages"]:
            fields, body = {}, [f"# {platform} — {lang}", f"> 검토 상태: {report['review_status'][lang]} · 게시 승인: not_requested", ""]
            for label, item, kind in PAGES[platform]:
                entry = deck["items"].get(item)
                if not entry:
                    continue
                if reason := blocked.get((item, lang)):
                    body += [f"## {label}", f"_차단됨: {reason}_", ""]
                    continue
                text = entry["text"][lang]
                fields[label] = text
                limit = claims.limits().get(kind)
                body += [f"## {label}" + (f" ({len(text)}/{limit['max_chars']})" if limit else ""), text, ""]
            if notice := deck["items"].get("language_notice", {}).get("text", {}).get(lang):
                body += ["---", notice, ""]
            write_text(out / platform / f"{lang}.md", "\n".join(body))
            write_json(out / platform / f"{lang}.json", {"platform": platform, "language": lang, "fields": fields, "approval_status": "not_requested"})
            pages.append(str(out / platform / f"{lang}.md"))
    write_json(out / "copy_report.json", report)
    return {**report, "pages": pages}


def keyword_report(deck: dict, spec: dict, competitors: dict | None, out: Path) -> dict[str, Any]:
    """Which candidate keywords the store texts already contain. Search volume is not known and is not guessed."""
    if not competitors:
        raise StudioError("NO_KEYWORD_SOURCE", "keyword analysis needs competitor research", "not_found")
    rows = []
    for lang, words in competitors.get("keywords", {}).items():
        text = " ".join(item["text"].get(lang, "") for item in deck["items"].values()).lower()
        for word in words:
            unsupported = claims.check_text(word, [], spec)
            rows.append({"keyword": word, "language": lang, "in_our_copy": word.lower() in text,
                         "search_volume": "unknown", "competition": "unknown",
                         "relevance": "not_in_game" if any(i["code"] == "NOT_IN_GAME" for i in unsupported) else "needs_judgement"})
    write_json(out / "keywords.json", {"keywords": rows, "note": "No search volume source is connected; values are unknown, not zero."})
    return {"keywords": rows}
