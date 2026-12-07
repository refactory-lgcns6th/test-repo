# Claude Code 지침

공통 규칙은 AGENTS.md에 있습니다. 아래 줄이 그 파일을 불러옵니다.

@AGENTS.md

## Claude Code에서만

- 작업을 시작하면 무엇을 바꿀지 먼저 짧게 말하고, 담당이 아닌 폴더를 건드려야 하면 멈추고 묻습니다.
- 커밋 메시지 끝에 `Co-Authored-By:` 줄을 남깁니다.
- 테스트 명령은 `.claude/settings.json`에 허용해 두었습니다. 그 밖의 명령은 실행 전에 확인을 받습니다.
