"""Truth rules, schema, strategy gates, platform checks and statistics."""
import json

import pytest
from PIL import Image

from conftest import EXAMPLE, ROOT
from marketingstudio import analytics, claims, copydeck, platforms, registry, strategy
from marketingstudio import spec as spec_module
from marketingstudio.common import StudioError, write_json


def codes(issues):
    return {i["code"] for i in issues}


@pytest.mark.parametrize("text", ["Wipe out endless hordes", "몰려오는 적을 쓸어버려라", "海量敌潮一扫而空", "敵の群れを焼き払え", "Play with friends in co-op"])
def test_features_the_game_lacks_are_blocked_in_every_language(spec, text):
    issues = claims.check_text(text, ["auto_fire"], spec)
    assert "NOT_IN_GAME" in codes(issues) and claims.state_of(issues) == "BLOCKED"


@pytest.mark.parametrize("text,code", [("The #1 idle game", "RANKING_CLAIM"), ("全球第一放置游戏", "RANKING_CLAIM"), ("Award-winning lasers", "AWARD_CLAIM"),
                                       ("Join 2M downloads", "POPULARITY_CLAIM"), ("Out now", "AVAILABILITY_CLAIM"), ("지금 다운로드", "AVAILABILITY_CLAIM")])
def test_unsupported_claims_are_blocked(spec, text, code):
    assert code in codes(claims.check_text(text, [], spec))


@pytest.mark.parametrize("text", ["先点击赚到第一笔资金", "从第一发到第10关之后", "Every 10th stage is a boss"])
def test_ordinals_are_not_ranking_claims(spec, text):
    assert "RANKING_CLAIM" not in codes(claims.check_text(text, ["boss"], spec))


def test_planned_feature_cannot_support_a_claim(spec):
    assert "UNVERIFIED_FEATURE" in codes(claims.check_text("Watch it transform", ["weapon_evolution_art"], spec))
    assert "UNKNOWN_FEATURE" in codes(claims.check_text("x", ["no_such_feature"], spec))


def test_numbers_have_to_come_from_the_features(spec):
    assert not claims.check_text("Offline income for up to 8 hours", ["offline"], spec)
    assert "UNTRACED_NUMBER" in codes(claims.check_text("Offline income for up to 24 hours", ["offline"], spec))


def test_example_deck_has_no_blocked_text(spec, deck):
    glossary = json.loads((EXAMPLE / "glossary.json").read_text(encoding="utf-8"))
    report = copydeck.check(deck, spec, glossary)
    assert [f for f in report["findings"] if f["state"] in ("FAIL", "BLOCKED")] == []
    assert report["state"] == "NEEDS_HUMAN_REVIEW"                     # no native speaker has read it


def test_missing_translation_length_and_language_notice(spec, deck):
    del deck["items"]["tagline"]["text"]["ja"]
    deck["items"]["google_title"]["text"]["en"] = "x" * 31
    deck["items"]["language_notice"]["text"].pop("ko")
    found = {(f["item"], f["language"], f["code"]) for f in copydeck.check(deck, spec)["findings"]}
    assert {("tagline", "ja", "MISSING_TRANSLATION"), ("google_title", "en", "TOO_LONG"), ("language_notice", "ko", "NO_LANGUAGE_NOTICE")} <= found


def test_blocked_text_is_left_out_of_the_store_page(spec, deck, tmp_path):
    deck["items"]["google_short"]["text"]["en"] = "Crush huge enemy hordes"
    copydeck.store_pages(deck, spec, tmp_path, only=["en"], platforms=["google_play"])
    page = json.loads((tmp_path / "google_play" / "en.json").read_text(encoding="utf-8"))
    assert "short_description" not in page["fields"] and "title" in page["fields"]


def test_specification_schema(spec, tmp_path):
    spec_module.validate(spec)
    spec["constraints"]["require_publish_approval"] = False
    with pytest.raises(StudioError) as e:
        spec_module.validate(spec)
    assert e.value.category == "validation"


def test_positioning_rejects_what_the_game_does_not_do(spec):
    data = json.loads((EXAMPLE / "strategy_input.json").read_text(encoding="utf-8"))
    ranked = strategy.positioning(spec, data)
    rejected = {c["id"] for c in ranked if not c["usable"]}
    assert rejected == {"watch_it_transform", "wipe_the_hordes", "build_your_beam"} and ranked[0]["usable"]


def test_platform_checks(tmp_path):
    good, bad = tmp_path / "a.png", tmp_path / "b.png"
    Image.new("RGB", (1024, 500)).save(good)
    Image.new("RGB", (1000, 500)).save(bad)
    assert platforms.validate_asset(good, "google_play.feature_graphic")["state"] in ("PASS", "WARNING")
    assert platforms.validate_asset(bad, "google_play.feature_graphic")["state"] == "FAIL"
    assert "SPEC_NOT_OFFICIAL" in codes(platforms.validate_asset(good, "bilibili.cover")["issues"])
    (tmp_path / "broken.png").write_bytes(b"not an image")
    with pytest.raises(StudioError) as e:
        platforms.validate_asset(tmp_path / "broken.png", "google_play.feature_graphic")
    assert e.value.code == "INVALID_MEDIA"
    with pytest.raises(StudioError) as e:
        platforms.validate_asset(good, "myspace.banner")
    assert e.value.category == "unsupported"


def test_every_spec_records_source_and_verification():
    for s in platforms.listing():
        assert s["official_source"].startswith("https://") and s["verified_at"]
        assert s["verification_status"] in {"verified_official", "secondary_source", "unverified"}


def test_registry_versions_and_detects_changes(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("one")
    a = registry.register("p", f, "marketing-studio.strategy")
    assert registry.register("p", f, "marketing-studio.strategy")["version"] == 1
    f.write_text("two")
    assert registry.verify(a) == "changed"
    assert registry.register("p", f, "marketing-studio.strategy")["version"] == 2
    with pytest.raises(StudioError):
        registry.register("p", tmp_path / "none.txt", "marketing-studio.strategy")


def test_metrics_are_appended_never_overwritten(tmp_path):
    head = "metric,value,source,observed_at,platform,market,verification_status\n"
    csv = tmp_path / "m.csv"
    csv.write_text(head + "impressions,1000,console,2026-12-01,google_play,KR,observed\nclicks,40,console,2026-12-01,google_play,KR,observed\n")
    assert analytics.import_csv("p", csv)["added"] == 2
    assert analytics.import_csv("p", csv)["skipped_duplicates"] == 2
    csv.write_text(head + "impressions,1500,console,2026-12-02,google_play,KR,observed\n")
    analytics.import_csv("p", csv)
    group = analytics.funnel("p")["groups"][0]
    assert group["totals"] == {"impressions": 2500, "clicks": 40} and group["rates"][0]["rate"] == 0.016
    assert analytics.funnel("p", sample=True)["data_available"] is False


def test_experiment_statistics():
    clear = analytics.analyze_experiment([{"name": "a", "trials": 10000, "successes": 300}, {"name": "b", "trials": 10000, "successes": 420}])
    assert clear["treatments"][0]["significant_after_correction"] and "'b'" in clear["verdict"]
    small = analytics.analyze_experiment([{"name": "a", "trials": 50, "successes": 2}, {"name": "b", "trials": 50, "successes": 6}], planned_n=1000)
    assert small["verdict"] == "no conclusion" and len(small["warnings"]) == 2
    assert 13000 < analytics.sample_size(0.03, 0.2) < 14500           # textbook two proportion size for 3% -> 3.6%


def test_budget_simulation_needs_every_assumption():
    with pytest.raises(StudioError):
        analytics.simulate_budget({"budget": 100})
    r = analytics.simulate_budget({"budget": 1000, "cpm": 5, "ctr": 0.02, "install_rate": 0.25, "purchase_rate": 0.02, "average_revenue": 5, "platform_fee": 0.3})
    s = r["scenarios"]
    assert s["base"]["impressions"] == 200000 and s["base"]["installs"] == 1000 and s["base"]["revenue"] == 100
    assert s["pessimistic"]["revenue"] < s["base"]["revenue"] < s["optimistic"]["revenue"]


def test_output_made_from_an_older_input_fails_qa(project_folder):
    # Logos rendered before a brand colour change stayed in the press kit, still carrying the old colour.
    from marketingstudio.pipeline import Project

    project = Project(project_folder)
    stale = lambda: "STALE_INPUT" in (project.out("reports") / "marketing_qa.md").read_text(encoding="utf-8")
    project.brand_guide()
    project.qa()
    assert not stale()
    brand = json.loads((project_folder / "brand.json").read_text(encoding="utf-8"))
    write_json(project_folder / "brand.json", {**brand, "colors": {**brand["colors"], "accent": "#FFCC55"}})
    project.qa()
    assert stale()
    raw = project.add(project_folder / "brand.json", "gameplay_still", content_class="gameplay_capture")
    assert "inputs" not in raw["generation"]                # real frames do not go stale when the words change
    project.brand_guide()                                   # the white logo has no accent in it, so its bytes are the same
    project.qa()
    assert not stale()


def test_creative_review_scores_only_what_was_assessed_and_keeps_blocks(tmp_path):
    from marketingstudio import creative

    path = tmp_path / "art.png"
    Image.new("RGB", (64, 64), "#102030").save(path)
    row = registry.register("p", path, "marketing-studio.thumbnail", sources=[])
    judged = {"assessed_by": "test", "assets": {"art": {"game_identity": [5, "it is the game"]}}}
    top = creative.evaluate([row], judged, {})["results"][0]
    assert top["out_of"] == 25 and top["percent"] == 100.0 and "differentiation" in top["not_assessed"]     # nothing made up
    blocked = creative.evaluate([{**row, "qa_status": "BLOCKED"}], judged, {})["results"][0]
    assert not blocked["usable"]
    with pytest.raises(StudioError) as e:
        creative.evaluate([row], {"assessed_by": "test", "assets": {"art": {"game_identity": [5, ""]}}}, {})
    assert e.value.code == "BAD_JUDGEMENT"
    with pytest.raises(StudioError) as e:
        creative.evaluate([row], {**judged, "assets": {"ghost": {}}}, {})
    assert e.value.code == "UNKNOWN_ASSET"


@pytest.mark.parametrize("text", ["PICK YOUR PARTS", "One laser. Your build.", "Red Lens or Split Lens? Choose your lens.", "부품을 골라라", "조합은 내 마음",
                                  "选择你的部件", "一門雷射，你來配裝", "パーツを選べ", "Try the Heavy Core", "헤비 코어를 써 보세요"])
def test_choosing_parts_is_not_something_this_game_can_be_sold_on(spec, text):
    # Found by the marketing-qa review: one button mounts the first part that fits, and the heavy core never fits.
    assert "NOT_IN_GAME" in codes(claims.check_text(text, [], spec))


@pytest.mark.parametrize("text", ["Choose what grows next", "you choose its upgrades, mount dropped parts with one button", "다음에 키울 것을 고르세요", "Mount the parts bosses drop", "决定下一步升级什么"])
def test_choosing_upgrades_is_still_allowed(spec, text):
    assert "NOT_IN_GAME" not in codes(claims.check_text(text, [], spec))
