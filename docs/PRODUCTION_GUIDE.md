# 제작 가이드

## 프로젝트 폴더의 입력 파일
| 파일 | 내용 | 없으면 |
|---|---|---|
| `marketing_spec.json` | 기능(상태·근거), 게임에 없는 것, 빌드, 플랫폼 | 모든 단계 중단 |
| `strategy_input.json` | 포지셔닝 평가, 페르소나, 캠페인 | 전략 중단 |
| `competitors.json` | 경쟁작(출처 URL) | 비교 없이 진행 |
| `brand.json` | 색, 색의 출처, 톤, 금지 사항 | 이미지 중단 |
| `copy.json`, `glossary.json` | 언어별 문구와 근거 기능 | 문구·이미지 중단 |
| `capture*.json` | 촬영 시나리오 | 촬영 건너뜀 |
| `videos/*.json` | 영상 타임라인. 파일명에 `trailer` 가 있으면 트레일러 | 영상 없음 |
| `production.json` | 정지 화면, 이미지 규격, 스크린샷, 음악, GIF, 평가 | 이미지 중단 |

`examples/modular_laser_idle/` 을 복사해서 시작하는 것이 가장 빠릅니다. Design Studio 브리프가 있으면
`import-design --brief <marketing_brief.json>` 이 초안을 만듭니다(모든 기능 `unverified`).

## 순서
1. `strategy create` → 2. `brand create` → 3. `gameplay capture` → 4. `highlights detect` →
5. `creative generate` → 6. `trailer generate`, `shorts generate` → 7. `store-page generate` →
8. `qa validate` → 9. `creative evaluate` → 10. `presskit generate` → 11. `report generate`

`run-all` 이 한 번에 실행합니다. 녹화가 있으면 다시 촬영하지 않습니다.

## 입력을 바꿨을 때
`marketing_spec.json`, `brand.json`, `copy.json` 이 바뀌면 이전 산출물은 QA 에서 `STALE_INPUT` 으로 FAIL 입니다. 다시 만드세요.
`production.json` 과 타임라인 변경은 자동으로 감지하지 않습니다.

## 게시 전 사람이 할 일
원어민 검수, 그림의 과장 여부 확인, 개인정보 처리방침·등급·가격·출시일 결정, 대상 플랫폼 빌드, 그리고 `approve`.
