# 설치

## 필요한 것
| 도구 | 용도 | 확인한 버전 |
|---|---|---|
| Python 3.12–3.13, uv | 실행 | Python 3.13, uv 0.13.4 |
| FFmpeg / ffprobe (libx264) | 영상, 분석 | 9.1 |
| Edge 또는 Chrome | 웹 빌드 촬영 | Windows Edge |
| Windows 글꼴(Bahnschrift, 맑은 고딕, YaHei, JhengHei, Yu Gothic) | 다국어 글자 | Windows 11 |

Windows 11 에서만 확인했습니다. macOS·Linux 는 글꼴과 브라우저 경로를 확인하지 않았습니다.

## 설치와 확인
```bash
uv sync
uv run python -m marketingstudio doctor
uv run pytest
```
환경 변수: `MARKETINGSTUDIO_HOME`(산출물 폴더, 기본 `workspace/`), `PYTHONUTF8=1`(Windows 콘솔 한글).

## MCP
`.mcp.json` 이 `marketing-studio` 서버를 stdio 로 등록합니다. 게시·승인·비용 관련 도구는 없습니다. 점검: `uv run python tests/mcp_probe.py`.

## Studio Core 등록 (사용자가 직접)
Core 폴더에서:
```bash
uv run gamestudio studio register --manifest "<이 저장소>/STUDIO_MANIFEST.json"
```
이 저장소는 등록을 수행하지 않았습니다. 촬영 기능의 상대 경로 `web_build` 는 이 저장소 기준입니다.
