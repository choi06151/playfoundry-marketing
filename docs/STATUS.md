# 상태 (2026-12-28)

검증 환경: Windows 11, 예제 프로젝트 `modular_laser_idle`(Development Studio 의 `kit_incremental` 웹 빌드, 임시 그래픽 프로토타입).

## 기능별 상태

| 기능 | 상태 | 근거와 한계 |
|---|---|---|
| 명세 입력·스키마 검증 | Fully Verified | 테스트 |
| 진실성 검사(없는 기능·순위·수상·출시 주장, 숫자 추적) | Partially Verified | 테스트. 정규식 규칙이라 표현을 바꾸면 놓칠 수 있음. 플레이어가 실제로 조작할 수 있는지는 판단 못 함 |
| 전략·타깃·캘린더 문서 | Needs Human Review | 판단은 에이전트가 입력. 시장 반응으로 검증 안 됨 |
| 경쟁작 분석 | Partially Verified | 공개 페이지 조사 8건. 자동 갱신 없음 |
| Brand Profile·로고 시안 | Needs Human Review | 워드마크. 상표·중복 검색 안 함 |
| 키 아트·썸네일·캡슐·아이콘 | Needs Human Review | 규격 검사는 통과. 도형 합성이며 완성도는 낮음 |
| 플랫폼 규격 검증 | Partially Verified | 60개 규격 중 공식 55, 2차 2, 미확인 3. 실제 업로드 시험 안 함 |
| 웹 빌드 촬영 | Fully Verified | 210초·420초 녹화, 계약 테스트. 실효 약 26fps, 1/30초급 효과는 놓칠 수 있음 |
| Unity 에디터·UE·실행 파일 촬영 | Not Implemented | |
| 하이라이트 탐지·라이브러리 | Partially Verified | 신호 기반. '이벤트'는 게임 확인이 아니라 촬영 스크립트의 **입력** (`mount_part` 는 장착 실패도 포함) |
| 트레일러·쇼츠·GIF·자막 | Partially Verified | 프레임 검토·디코딩 검사. 소리를 사람이 듣지 않음. 음악 미승인, 효과음 없음 |
| 스토어 문구 5개 언어 | Needs Human Review | 전부 `needs_native_review` |
| 크리에이티브 평가 | Partially Verified | 측정 3항목 + 에이전트 판단 5항목. 클릭률 예측 아님 |
| 마케팅 QA·출시 준비표 | Partially Verified | 시각 품질은 사람 검토 |
| 프레스킷(MD·HTML·ZIP) | Partially Verified | PDF 없음, 연락처 없음 |
| 지표 CSV·퍼널·A/B·예산 시뮬레이션 | Mock Verified | 샘플·가정 데이터로만 시험 |
| 광고·스토어 분석 API 연동 | Not Implemented | |
| 대시보드(정적 HTML, 한국어) | Partially Verified | 생성 후 화면 확인. 조작 기능 없음 |
| REST API, PostgreSQL, Next.js | Not Implemented | SQLite 와 CLI·MCP 사용 |
| CLI | Partially Verified | 주요 명령 실행 확인 |
| MCP 서버 | Fully Verified | 실제 stdio 클라이언트 점검 |
| Studio Core 연동 | Fully Verified (임시 Core) | 계약 테스트, manifest 검증. **실제 Core 등록은 안 함** |
| Design Studio 브리프 가져오기 | Partially Verified | 초안 생성 확인 |
| Art·World·UI·QA Studio, Research Lab 연동 | Not Implemented | |
| 서브 에이전트 | Partially Verified | competitive-intel, marketing-qa 실제 실행. copy-localization, creative-director 는 정의만 |
| Skill 5종 | Implemented but Untested | 새 세션에서 불러 쓰는 시험 안 함 |
| 지식베이스 | Partially Verified | 일부 지역·장르만 |
| 인플루언서 탐색·연락, 커뮤니티 파이프라인, 게임 이름 시스템 | Not Implemented | 이름 후보 4개만 있음 |
| 중국·글로벌 플랫폼별 콘텐츠 분석 | Not Implemented | 출시 조건 조사만 |
| 테스트 프로젝트 B–E | Not Implemented | |
| 게시·광고 집행 | Blocked | 의도적으로 없음. 사용자 승인과 계정 필요 |
| 모바일 스토어 출시 자산 | Blocked | Android·iOS 빌드 없음 |

## 알려진 문제
게임 쪽 (마케팅으로 해결되지 않음):
- 부품을 고르거나 뺄 수 없다. 버튼 하나가 첫 부품을 끼운다.
- Heavy Core 는 코어 칸이 차 있어 장착할 수 없다.
- Split Lens 가 먼저 끼워지면 Inferno 시너지가 영구히 막힐 수 있다.
- 빔이 펄스당 약 0.06초만 보이고 타격·파괴 효과가 없다. 진행에 따른 외형 변화가 없다.
- 부품 장착 장면이 녹화에 없다(`videos/capture_requests.json`).

Studio 쪽:
- 이미지의 광채는 게임에 없는 표현이다.
- 스토어 스크린샷은 웹 녹화를 휴대폰 규격에 배치한 것이다.
- `production.json`·타임라인 변경은 오래된 산출물로 감지하지 않는다.
- 게임 코드가 바뀌어도 명세의 `verified` 는 자동으로 다시 확인되지 않는다.
- Windows 11 외 환경 미확인.
- 독립 QA 지적을 반영한 뒤의 문구는 다시 QA 에이전트를 돌리지 않았다.

## 로드맵
1. 게임: 부품 화면, 효과, Android 빌드, 이벤트 로그.
2. 다시 촬영해 소재 교체, 원어민 검수.
3. 이벤트 로그 기반 하이라이트, Unity 촬영.
4. Art Studio 에셋으로 키 아트 교체, QA Studio 출시 게이트 연결.
5. 실제 지표가 생기면 분석 API 와 실험 기록.
