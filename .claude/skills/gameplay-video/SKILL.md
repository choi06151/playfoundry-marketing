---
name: gameplay-video
description: Record a web build, find highlight moments and render trailers and shorts with captions and licensed music. Use for any gameplay footage, trailer or short-form video task.
---

# 촬영 · 하이라이트 · 영상

**목적** 실제 플레이 화면만으로 트레일러, 쇼츠, GIF 를 만든다.
**적용 조건** 실행 가능한 웹 빌드 또는 녹화 영상이 있을 때. Unity 에디터·실행 파일 촬영은 구현돼 있지 않다(직접 녹화한 영상은 `highlights detect --input` 으로 분석).
**입력** `capture.json`(클릭·스크린샷 시나리오), `videos/*.json`(타임라인), `production.json`(음악·라이선스).
**도구** Edge/Chrome(DevTools 화면 녹화), FFmpeg.
**절차**
1. `uv run python -m marketingstudio` `gameplay capture --project <폴더> --scenario capture.json` (프로젝트 빌드는 읽기만 한다)
2. `uv run python -m marketingstudio` `highlights detect --project <폴더>` — 움직임·밝기·색·장면 변화·소리·입력 이벤트로 점수를 낸다. AI 인식이 아니다.
3. 타임라인의 `clip_query`(events_any, tags_any, phase, min_score)로 장면을 고른다.
4. `uv run python -m marketingstudio` `trailer generate` / `shorts generate`
**출력** mp4(h264/aac), srt, `*.timeline.json`(사용한 원본과 해시), 없는 장면은 `videos/capture_requests.json`.
**검증** 프레임을 실제로 열어 본다: 자막이 게임 요소를 가리지 않는가, 디버그 문구가 보이지 않는가. `qa validate` 로 디코딩·검은 화면·음량·프레임 형식 확인.
**실패 사례**
- 캡처 프레임(full range)과 그린 카드(limited)를 그대로 이어 붙이면 파일 중간에 형식이 바뀐다. 렌더러가 통일하고 QA 가 `MIXED_FORMAT` 으로 잡는다.
- 클릭과 다음 이동이 한 프레임에 겹치면 구매가 등록되지 않는다(`capture.py` 의 0.04초 대기).
- 예제 게임의 빔은 펄스당 약 0.06초만 보여 녹화에 드물게 잡힌다. 게임 쪽에서 고칠 문제다.
- 없는 장면(부품 장착)은 다른 장면으로 대체하지 않고 촬영 요청을 낸다.
**스크립트** `marketingstudio/capture.py`, `highlights.py`, `video.py`.
**예제** `examples/modular_laser_idle/videos/short_build.json` (화면을 잘라 세로 배치).
