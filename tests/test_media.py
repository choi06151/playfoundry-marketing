"""Highlight detection, video rendering, images and capture on generated fixtures (not game footage)."""
import json
import subprocess

import pytest
from PIL import Image

from conftest import EXAMPLE, ROOT
from marketingstudio import capture, highlights, images, platforms, qa, video
from marketingstudio.common import StudioError, probe, write_json


@pytest.fixture(scope="module")
def brand():
    return images.load_brand(EXAMPLE / "brand.json")


def test_highlight_detection_finds_the_moving_part(fixture_clip):
    # The fixture is 4 s still, 3 s busy, 3 s still.
    clips = highlights.detect(fixture_clip, length=3, count=1)["clips"]
    assert 3.0 <= clips[0]["start_time"] <= 5.0 and "high_motion" in clips[0]["visual_tags"]


def test_events_raise_a_window(fixture_clip):
    plain = highlights.detect(fixture_clip, length=1, count=20)["timeline"]
    found = highlights.detect(fixture_clip, events=[{"t": 8.0, "label": "boss_kill"}], length=1, count=20)
    assert found["timeline"][8] > plain[8] + 0.1                       # second 8 is still picture; only the event lifts it
    assert any("boss_kill" in c["game_events"] for c in found["clips"])


def test_highlight_errors(fixture_clip, tmp_path):
    with pytest.raises(StudioError) as e:
        highlights.detect(fixture_clip, length=60)
    assert e.value.code == "VIDEO_TOO_SHORT"
    (tmp_path / "bad.mp4").write_bytes(b"0" * 100)
    with pytest.raises(StudioError) as e:
        highlights.detect(tmp_path / "bad.mp4")
    assert e.value.category == "artifact"


def timeline(source, **extra):
    return {"timeline_id": "t", "resolution": [360, 640], "fps": 30, "shots": [
        {"type": "clip", "source": str(source), "start": 4, "duration": 1.5, "caption": {"text": "한 줄 자막", "lang": "ko"}, "fade_in": True,
         "layout": [{"src": [0, 0, 0.6, 1], "dst": [0, 0.2, 1, 0.4]}, {"src": [0.6, 0, 0.4, 1], "dst": [0.2, 0.65, 0.6, 0.3]}]},
        {"type": "clip", "source": str(source), "start": 6, "duration": 1.0, "speed": 0.5}], **extra}


def test_render_is_exact_and_reproducible(fixture_clip, brand, tmp_path):
    a = video.render(timeline(fixture_clip), tmp_path / "a.mp4", brand=brand)
    video.render(timeline(fixture_clip), tmp_path / "b.mp4", brand=brand)
    facts = a["video_facts"]
    assert (facts["width"], facts["height"], facts["fps"]) == (360, 640, 30) and abs(facts["duration_s"] - 2.5) < 0.1 and facts["has_audio"]
    assert (tmp_path / "a.mp4").read_bytes() == (tmp_path / "b.mp4").read_bytes()
    assert "한 줄 자막" in (tmp_path / "a.srt").read_text(encoding="utf-8")
    assert not [i for i in qa.video_issues(tmp_path / "a.mp4")[0] if i["state"] == "FAIL"]


def test_missing_footage_becomes_a_capture_request(fixture_clip, brand, tmp_path):
    spec = {"timeline_id": "t", "resolution": [320, 180], "shots": [{"type": "clip", "duration": 2, "purpose": "boss", "clip_query": {"events_any": ["boss_kill"]}}]}
    with pytest.raises(StudioError) as e:
        video.render(spec, tmp_path / "x.mp4", brand=brand, library=[])
    assert e.value.code == "MISSING_CLIPS" and e.value.info["details"]["capture_requests"][0]["purpose"] == "boss"
    assert not (tmp_path / "x.mp4").exists()


def test_render_refuses_bad_input(fixture_clip, brand, tmp_path):
    with pytest.raises(StudioError) as e:
        video.render({"timeline_id": "t", "resolution": [320, 180], "shots": [{"type": "clip", "source": str(fixture_clip), "start": 9, "duration": 5}]},
                     tmp_path / "x.mp4", brand=brand)
    assert e.value.code == "CLIP_OUT_OF_RANGE"
    with pytest.raises(StudioError) as e:
        video.render(timeline(fixture_clip, music={"path": str(fixture_clip)}), tmp_path / "x.mp4", brand=brand)
    assert e.value.code == "MISSING_LICENSE"


@pytest.mark.parametrize("spec_id", ["steam.header_capsule", "steam.small_capsule", "steam.vertical_capsule", "steam.library_hero", "steam.library_logo",
                                     "google_play.app_icon", "google_play.feature_graphic", "itch.cover_image"])
def test_capsules_have_the_required_size_and_keep_the_name_inside(brand, tmp_path, spec_id):
    [(_, path, canvas)] = images.capsule_set(brand, tmp_path, [spec_id])
    assert platforms.validate_asset(path, spec_id)["state"] != "FAIL"
    for t in (canvas.texts if canvas else []):
        x0, y0, x1, y1 = t["box"]
        assert 0 <= x0 < x1 <= canvas.w and 0 <= y0 < y1 <= canvas.h
    if spec_id in ("steam.library_hero", "google_play.app_icon"):
        assert not canvas.texts                                        # Steam allows no text on the hero; icons carry none
    if spec_id == "steam.small_capsule":
        assert images.readability(canvas, (120, 45))["title_px_at_display"] >= 9


@pytest.mark.parametrize("lang,text", [("ko", "레이저 하나를 키우고 부품을 끼워 발사 방식을 바꾸세요"), ("zh-CN", "升级一门激光炮、装配部件改变射击方式"), ("ja", "レーザーを強化してパーツで撃ち方を変える")])
def test_translated_captions_fit(brand, lang, text):
    c = images.Canvas((1080, 1920), brand)
    c.text(text, (54, 40, 1026, 400), lang=lang, max_lines=3)
    assert c.texts[0]["box"][2] <= 1026 and c.texts[0]["lines"] <= 3


def test_text_that_cannot_fit_is_an_error(brand):
    with pytest.raises(StudioError) as e:
        images.Canvas((100, 40), brand).text("a very long sentence that can never fit here " * 5, (0, 0, 100, 20), max_lines=1)
    assert e.value.code == "TEXT_DOES_NOT_FIT"


def test_capture_of_the_fixture_page(tmp_path):
    try:
        capture.browser_path()
    except StudioError:
        pytest.skip("no Edge or Chrome on this machine")
    scenario = {"capture_id": "fx", "project_id": "p", "web_build": str(ROOT / "tests/fixtures/web_game"), "ready_script": "window.fixtureReady===true",
                "duration_seconds": 3, "viewport": [640, 360], "scale": 1, "settle_seconds": 1,
                "actions": [{"action": "click", "x": 100, "y": 200, "t": 1.0, "label": "fixture_click"}, {"action": "screenshot", "name": "s", "t": 2.0}]}
    record = capture.capture(write_json(tmp_path / "s.json", scenario), tmp_path / "out")
    assert abs(record["video_facts"]["duration_s"] - 3) < 0.4 and record["events"][0]["label"] == "fixture_click"
    assert Image.open(record["screenshots"][0]["file"]).size == (640, 360)


def test_capture_refuses_a_bad_scenario(tmp_path):
    with pytest.raises(StudioError) as e:
        capture.capture(write_json(tmp_path / "s.json", {"capture_id": "x", "project_id": "p", "web_build": str(tmp_path), "duration_seconds": 1}), tmp_path / "o")
    assert e.value.code == "BUILD_NOT_FOUND"


def test_no_text_is_drawn_with_missing_glyphs(brand):
    from marketingstudio.common import font, font_for, missing_glyphs
    assert missing_glyphs(font(40, "en"), "STAGE 1 → LATER") == "→"      # found by looking at a rendered thumbnail
    assert not missing_glyphs(font_for("STAGE 1 → LATER", 40, "en"), "STAGE 1 → LATER")
    with pytest.raises(StudioError) as e:
        font_for("\U000e0001\U0010fffc", 40)
    assert e.value.code == "MISSING_GLYPH"


def test_full_range_footage_and_a_drawn_card_give_one_picture_format(brand, tmp_path):
    # Screen captures are full range, cards are not; joined as they are, the file changed range half way (found in the trailer).
    source = tmp_path / "full_range.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=2", "-pix_fmt", "yuvj420p", str(source)], check=True)
    Image.new("RGB", (320, 180), "#203040").save(tmp_path / "card.png")
    video.render({"timeline_id": "t", "resolution": [320, 180], "shots": [{"type": "clip", "source": str(source), "start": 0, "duration": 1},
                                                                        {"type": "card", "image": str(tmp_path / "card.png"), "duration": 1}]},
                 tmp_path / "out.mp4", brand=brand)
    issues, facts = qa.video_issues(tmp_path / "out.mp4")
    assert len(facts["frame_formats"]) == 1 and not [i for i in issues if i["code"] == "MIXED_FORMAT"]
