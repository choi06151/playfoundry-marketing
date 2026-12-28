"""Truth check of public text: every sentence has to trace back to a verified feature of the game.

This catches unsupported claims by rule. It does not understand meaning: a sentence that cites a real feature and still
exaggerates it passes here and needs a person.
"""
from __future__ import annotations

import re
from typing import Any

from .common import PACKAGE, read_json, worst
from .spec import verified_features

# (code, state, pattern). Patterns cover ko, en, zh-CN, zh-TW and ja wording.
GENERIC = [
    ("RANKING_CLAIM", "BLOCKED", r"#\s?1\b|\bnumber one\b|\bno\.\s?1\b|\bbest (game|idle|ever)\b|1위|최고의 게임|(?:全球|全网|全網|排名|销量|銷量|下载|下載|人气|人氣|榜单|榜單)第一|第一(?:名|的游戏|的遊戲|神作)|最强游戏|最强遊戲|最好玩|No\.1|ナンバーワン|最高のゲーム"),
    ("AWARD_CLAIM", "BLOCKED", r"\baward[- ]winning\b|\bgame of the year\b|수상작|게임 대상|获奖|獲獎|受賞"),
    ("POPULARITY_CLAIM", "BLOCKED", r"\b(millions?|thousands) of (players|downloads)\b|\b\d[\d,.]*\s?(k|m)?\+?\s?(downloads|players)\b|만 다운로드|만 명|百万玩家|万下载|萬下載|万人|万ダウンロード"),
    ("RATING_CLAIM", "BLOCKED", r"\b5[- ]star\b|\brated \d|★★|별점|好评如潮|好評如潮|高評価"),
    ("FREE_OR_NO_ADS", "NEEDS_HUMAN_REVIEW", r"\bfree\b|\bno ads\b|\bad[- ]free\b|무료|광고 없|免费|免費|无广告|無廣告|無料|広告なし"),
    ("AVAILABILITY_CLAIM", "BLOCKED_UNLESS_RELEASED", r"\b(out now|available now|download now|play now|buy now)\b|지금 (출시|다운로드|플레이)|现已上线|立即下载|立即下載|現已上線|配信中|今すぐダウンロード"),
    ("GUARANTEE", "BLOCKED", r"\bguaranteed\b|보장|保证|保證|保証"),
]
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def check_text(text: str, feature_ids: list[str], spec: dict[str, Any], *, kind: str = "", price_known: bool | None = None) -> list[dict[str, str]]:
    """Issues of one public text. An empty list means no rule found a problem."""
    issues: list[dict[str, str]] = []

    def add(state: str, code: str, message: str) -> None:
        issues.append({"state": state, "code": code, "message": message})

    verified, all_features = verified_features(spec), {f["id"]: f for f in spec["features"]}
    for fid in feature_ids:
        if fid not in all_features:
            add("FAIL", "UNKNOWN_FEATURE", f"cites feature '{fid}', which the specification does not have")
        elif fid not in verified:
            add("BLOCKED", "UNVERIFIED_FEATURE", f"cites '{fid}', which is {all_features[fid]['status']} and not verified in the game")
    released = spec.get("build_stage") == "released"
    for code, state, pattern in GENERIC:
        if m := re.search(pattern, text, re.I):
            if state == "BLOCKED_UNLESS_RELEASED":
                if released:
                    continue
                state = "BLOCKED"
            add(state, code, f"'{m.group(0)}' is not supported by any evidence in the specification")
    for rule in spec.get("not_in_game", []):
        for pattern in rule["patterns"]:
            if m := re.search(pattern, text, re.I):
                add("BLOCKED", "NOT_IN_GAME", f"'{m.group(0)}' claims something the game does not have: {rule['description']}")
                break
    if numbers := NUMBER.findall(text):
        source = " ".join(f"{all_features[f]['feature']} {all_features[f]['player_value']}" for f in feature_ids if f in all_features)
        source += " " + spec["game_title"]
        for n in numbers:
            if n not in NUMBER.findall(source):
                add("NEEDS_HUMAN_REVIEW", "UNTRACED_NUMBER", f"the number {n} is not in the cited features")
    return issues


def limits() -> dict[str, Any]:
    return read_json(PACKAGE / "data" / "copy_limits.json")["limits"]


def check_length(text: str, kind: str) -> list[dict[str, str]]:
    rule = limits().get(kind)
    if not rule:
        return []
    issues = []
    if len(text) > rule["max_chars"]:
        issues.append({"state": "FAIL", "code": "TOO_LONG", "message": f"{len(text)} characters, {kind} allows {rule['max_chars']}"})
    if rule["status"] != "verified_official":
        issues.append({"state": "WARNING", "code": "LIMIT_UNVERIFIED", "message": f"the limit of {kind} is not confirmed officially"})
    return issues


def state_of(issues: list[dict[str, str]]) -> str:
    return worst(i["state"] for i in issues)
