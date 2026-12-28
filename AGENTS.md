# 에이전트 작업 지침

- 명령: `uv run python -m marketingstudio <명령> --project <폴더>`. 모든 명령은 JSON 하나를 출력한다.
- 테스트: `uv run pytest`. Core 계약 테스트: `<core>/.venv/Scripts/python.exe -m pytest -p no:cacheprovider test_contract.py`.
- 쓰기 가능한 곳은 이 저장소와 `workspace/`(또는 `MARKETINGSTUDIO_HOME`)뿐이다. 게임 프로젝트, Core, 다른 Studio 는 수정하지 않는다.
- `approve` 는 실행하지 않는다. 게시·광고·메일·유료 API 는 사용자의 명시적 승인 없이는 하지 않는다.
- 만든 이미지와 영상은 열어서 확인한 뒤에 확인했다고 말한다.
- 판단(점수, 페르소나, 문구)은 입력 파일에 근거와 함께 적는다. 코드는 측정과 검증만 한다.

## 하위 에이전트 (`.claude/agents/`)
`competitive-intel`, `marketing-qa`, `copy-localization`, `creative-director`. 필요한 역할만 부른다. 정의 파일이 있다는 것만으로 실행한 것이 아니다.

## Skill (`.claude/skills/`)
`marketing-strategy`, `gameplay-video`, `store-creative`, `store-copy-localization`, `marketing-qa-publishing`.
