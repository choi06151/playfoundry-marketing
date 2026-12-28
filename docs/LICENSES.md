# 라이선스

## 파이썬 의존성 (설치된 패키지 메타데이터 기준)
| 패키지 | 버전 | 라이선스 |
|---|---|---|
| pillow | 13.0.0 | MIT-CMU |
| numpy | 2.5.5 | BSD-3-Clause 외 |
| jsonschema | 4.26.0 | MIT |
| websockets | 17.4 | BSD-3-Clause |
| mcp | 2.4.1 | MIT |
| pytest (개발용) | 9.2.0 | MIT |

간접 의존성의 라이선스는 따로 조사하지 않았습니다.

## 외부 프로그램
- FFmpeg: 설치된 빌드는 `--enable-gpl --enable-version3` 입니다. 별도 프로세스로 실행만 하고 배포하지 않습니다.
- Edge/Chrome: 촬영에 실행만 합니다.

## 산출물에 들어가는 것
| 항목 | 상태 |
|---|---|
| 글꼴(Windows 시스템 글꼴로 글자를 그림) | 상업적 홍보물 사용 조건을 게시 전에 확인해야 함. 글꼴 파일은 배포하지 않음 |
| 예제 음악(AI Audio Studio `music_incremental.wav`) | studio-original 기록. 사람의 승인 전 |
| 게임 화면 | 사용자의 게임 |
| 그림·로고 | 이 도구가 도형과 글자로 생성. 제목 "Incremental Laser" 는 가제이며 상표·중복 이름 검색을 하지 않음 |
| 경쟁작 정보 | 출처 URL 만 기록. 경쟁작의 이미지·영상은 가져오거나 쓰지 않음 |

음악과 효과음은 `license` 가 없으면 렌더러가 거부합니다(`MISSING_LICENSE`).
