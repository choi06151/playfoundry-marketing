---
name: store-creative
description: Key art, thumbnails, logo concepts, Steam capsules, app icons and store screenshots, rendered to platform sizes and reviewed. Use for any marketing image.
---

# 이미지 제작과 평가

**목적** 브랜드 색과 실제 게임 화면으로 플랫폼 규격의 이미지를 만든다.
**적용 조건** `brand.json` 과 녹화가 있을 때. 이미지 생성 모델은 쓰지 않는다(도형·글자·실제 프레임 합성).
**입력** `brand.json`, `copy.json`, `production.json`(stills, image_specs, store_screenshots, evaluation).
**절차**
1. `uv run python -m marketingstudio` `brand create --project <폴더>`
2. `uv run python -m marketingstudio` `creative generate --project <폴더>`
3. `images/contact_sheet.png` 를 열어 본다. `creative-director` 에이전트 지침으로 평가를 적는다.
4. `uv run python -m marketingstudio` `qa validate` 후 `creative evaluate`
**출력** key art, 썸네일, 캡슐, 아이콘, 스토어 스크린샷(언어별), 각 파일의 `.json` 기록.
**검증** 규격(`platforms list`), 작은 크기 가독성, 게임에서 왔다고 적은 색이 실제 프레임에 있는지(`BRAND_NOT_FROM_GAME`), 그림은 `promotional_illustration`, 게임 화면은 `gameplay_composite` 로 구분.
**실패 사례** 글꼴에 없는 "→" 가 빈 상자로 그려짐(이제 `MISSING_GLYPH` 검사). 브랜드 색을 빨강으로 잡았다가 실제 빔이 시안인 것을 보고 수정. 색을 바꾸기 전에 만든 로고가 프레스킷에 남음(이제 `STALE_INPUT`).
**주의** 그림은 게임에 없는 요소를 넣지 않는다. 예제의 초기 버전은 불꽃과 가짜 부품 선택 메뉴를 그려 QA 에서 지적받고 제거했다. 남은 은은한 광채는 게임에 없으며 게시 전에 사람이 판단한다.
**스크립트** `marketingstudio/images.py`, `platforms.py`, `creative.py`.
**예제** `examples/modular_laser_idle/production.json`.
