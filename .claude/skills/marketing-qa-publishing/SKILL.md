---
name: marketing-qa-publishing
description: Marketing QA, publishing readiness, press kit, metrics import and A/B analysis. Use before asking a person to approve anything, and when real campaign data arrives.
---

# QA · 게시 준비 · 분석

**목적** 게시 전에 차단 사유를 모두 드러내고, 실제 지표만 축적한다.
**절차**
1. `uv run python -m marketingstudio` `qa validate --project <폴더>` — 상태: PASS / WARNING / NEEDS_HUMAN_REVIEW / BLOCKED / FAIL
2. `uv run python -m marketingstudio` `presskit generate`, `report generate`(대시보드)
3. 사람이 확인한 뒤 `approve --artifact <id>` 를 직접 실행한다. 에이전트는 실행하지 않는다. 승인해도 게시되지 않는다.
4. 게시 후 지표: `analytics import --project <폴더> --csv <파일>` (데모 데이터는 `--sample`), `analytics funnel`, `experiment analyze --input <json>`.
**검증** 출시 준비표의 BLOCKED 항목, 원본 영상 해시, 라이선스 누락, 빌드 없는 플랫폼의 스토어 자산 차단.
**실패 사례** 지표를 채우려고 값을 만드는 것. 표본이 부족한 A/B 를 결론으로 쓰는 것(분석기는 계획 표본 미달을 표시한다).
**스크립트** `marketingstudio/qa.py`, `analytics.py`, `registry.py`, `dashboard.py`.
**예제** 예제 프로젝트는 Android/iOS 빌드가 없어 해당 스토어 자산이 BLOCKED 다.
