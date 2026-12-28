---
name: store-copy-localization
description: Steam, Google Play, App Store and social copy in English, Korean, Simplified and Traditional Chinese and Japanese, with claim checks and platform limits. Use for any public text.
---

# 스토어 문구 · 현지화

**목적** 검증된 기능만 주장하는 플랫폼별 문구를 여러 언어로 만든다.
**입력** `copy.json`(항목별 문구 + 근거 기능 id), `glossary.json`, `marketing_spec.json`.
**절차** 1) `copy-localization` 지침으로 작성 2) `uv run python -m marketingstudio` `store-page generate --project <폴더>` 3) `store/copy_report.json` 의 BLOCKED/FAIL 수정 4) `marketing-qa` 에이전트로 게임 소스와 대조 5) 원어민 검수.
**출력** `store/<플랫폼>/<언어>.md`, `keywords.json`.
**검증** 길이 제한(`data/copy_limits.json`, Apple 키워드·Steam 요약 길이는 공식 확인 전), 순위·수상·인기·출시 주장 차단, 숫자는 명세에서 추적.
**실패 사례** 중국어 "第一笔资金"(첫 자금)이 1위 주장으로 오탐 → 패턴 좁힘. 규칙 검사는 과장된 어감을 판단하지 못한다.
**한계** 모든 언어가 `needs_native_review` 상태다.
**스크립트** `marketingstudio/claims.py`, `copydeck.py`.
**예제** `examples/modular_laser_idle/copy.json`.
