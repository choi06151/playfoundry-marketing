# 도구 조사 (Phase 0, 2026-12)

확인 방법: 이 PC 에 설치된 것을 점검했습니다. 대안 도구를 설치해 비교하는 시험은 하지 않았습니다.

| 영역 | 사용 | 확인만 함 / 쓰지 않음 |
|---|---|---|
| 영상 편집 | FFmpeg 9.1 (코드로 타임라인 렌더) | DaVinci Resolve(설치됨, 자동화 안 함). Remotion, MoviePy 는 시험하지 않음 |
| 이미지 | Pillow (도형·글자·프레임 합성) | ComfyUI·ImageMagick 없음. 이미지 생성 모델 연결 없음 |
| 촬영 | Edge + Chrome DevTools Protocol | Unity 6000.3, UE 5.8 설치됨. 에디터·실행 파일 촬영 미구현. OBS 미확인 |
| 하이라이트 | numpy 신호 분석 + 입력 이벤트 | PySceneDetect, 영상 인식 모델 미사용 |
| 로컬 LLM | 사용 안 함 | Ollama 설치됨. 판단과 문구는 에이전트(Claude)가 입력 파일로 작성 |
| 서브 에이전트 | Claude Code Agent 도구로 실제 실행 | |

제약: C: 드라이브 여유가 작업 중 2GB 대까지 내려간 적이 있어 대형 모델·도구를 설치하지 않았습니다.
Unreal MCP 서버는 연결되지 않았고 이 작업에 필요하지 않았습니다.
