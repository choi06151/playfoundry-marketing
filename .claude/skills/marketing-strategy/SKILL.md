---
name: marketing-strategy
description: Positioning, audience, competitor analysis, funnel, launch and campaign planning for a game. Use when starting marketing for a game or when its features or market change.
---

# 전략 수립

**목적** 검증된 게임 기능에서 출발해 권장 메시지, 타깃, 일정을 만든다.
**적용 조건** 게임 명세가 있거나 만들 수 있을 때. 없는 기능을 팔기 위한 전략은 만들지 않는다.
**입력** `marketing_spec.json`(스키마: `schemas/marketing_spec.schema.json`), `strategy_input.json`(평가·페르소나·캠페인), `competitors.json`(출처 URL 포함).
**절차**
1. 게임 소스나 빌드에서 기능을 확인하고 `verified`/`planned`/`unverified` 와 근거(파일:줄)를 적는다. Design Studio 브리프는 `import-design` 으로 초안만 만든다(전부 unverified).
2. `competitive-intel` 에이전트로 경쟁작을 조사한다. 공개 페이지만, 모든 값에 출처.
3. 포지셔닝 후보마다 기준 6개(진실성·차별성·명확성·시각성·타깃 적합·경쟁 구분)를 0-5로 근거와 함께 매긴다. 진실성 3 미만은 점수와 무관하게 탈락한다.
4. `uv run python -m marketingstudio` `strategy create --project <폴더>`
**출력** `strategy/strategy.md`, `audience.md`, `competitors.md`, `content_calendar.md`, `strategy.json`.
**검증** 탈락 사유가 기록됐는지, 권장 메시지의 기능이 모두 verified 인지, 홍보 가능성 8문항의 0점 항목을 게임 개선 과제로 넘겼는지.
**실패 사례** 가장 높은 점수였던 "One laser, your build"(75점)는 독립 QA 에서 탈락했다. 데이터에는 부품이 있었지만 플레이어가 고를 수 있는 화면이 없었다. 기능은 데이터 파일이 아니라 **플레이어가 실제로 할 수 있는 조작**으로 확인한다. "무기 외형이 변한다"(68점)는 외형 변화 아트가 planned 라서 탈락했고 "적 무리를 녹인다"는 적이 한 마리씩 나와서 탈락했다.
**스크립트** `marketingstudio/strategy.py`, `marketingstudio/analytics.py`(실험 설계·예산 시뮬레이션: `experiment design|analyze`, `analytics simulate`).
**예제** `examples/modular_laser_idle/strategy_input.json` → 권장 "30 seconds to beat the boss" 73점, 홍보 가능성 7/16.
