# AI Game Marketing Studio

> [PlayFoundry](https://github.com/choi06151/playfoundry)를 이루는 11개 스튜디오 중 하나입니다. 전체를 한 번에 설치하는 방법과 사용법은 [그곳](https://github.com/choi06151/playfoundry)에서 시작하세요.

게임 명세와 실제 플레이 녹화에서 전략, 이미지, 영상, 다국어 스토어 문구, 프레스킷, QA 보고서를 만듭니다. 유료 API 없이 로컬에서 동작합니다.
게시, 광고 집행, 메일 발송, 비용이 드는 일은 하지 않습니다.

## 빠른 시작

```bash
uv sync
uv run python -m marketingstudio doctor
uv run python -m marketingstudio run-all --project examples/modular_laser_idle
```

결과는 `workspace/projects/<project_id>/` 에 생깁니다. `dashboard.html` 을 브라우저로 여세요.

## 문서

| 문서 | 내용 |
|---|---|
| [설치](docs/INSTALL.md) | 필요한 도구, MCP 연결, Core 등록 |
| [제작 가이드](docs/PRODUCTION_GUIDE.md) | 새 게임을 넣는 순서와 입력 파일 |
| [상태·알려진 문제·로드맵](docs/STATUS.md) | 무엇이 검증됐고 무엇이 없는지 |
| [플랫폼 요구사항](docs/PLATFORM_REQUIREMENTS.md) | 규격과 출처 |
| [라이선스](docs/LICENSES.md) | 의존성, 글꼴, 음악 |
| [도구 조사](docs/TOOL_RESEARCH.md) | 쓴 도구와 조사하지 않은 것 |
| [지식베이스](knowledge/README.md) | 마케팅 원칙, 지역, 장르, 사례 |

## 지키는 규칙

- 게임에 없는 기능은 문구·이미지·영상에 사실처럼 쓰지 않는다. 그림(`promotional_illustration`)과 게임 화면(`gameplay_composite`)을 구분한다.
- 게임 프로젝트와 다른 Studio 폴더는 읽기만 한다.
- 측정하지 않은 성과를 만들지 않는다. 샘플 데이터는 따로 표시해 분리한다.
- 승인은 사람이 터미널에서 직접 한다. 승인해도 게시되지 않는다.

## 라이선스

[MIT](LICENSE). 자유롭게 쓰고 고치고 팔 수 있습니다. 함께 들어 있는 다른 사람의 폰트, 소리, 코드는 각자의 라이선스를 따릅니다.
