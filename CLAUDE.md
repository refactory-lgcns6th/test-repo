# Claude Code 지침

공통 규칙은 AGENTS.md에 있습니다. 아래 줄이 그 파일을 불러옵니다.

@AGENTS.md

## Claude Code에서만

- 작업을 시작하면 무엇을 바꿀지 먼저 짧게 말하고, 담당이 아닌 폴더를 건드려야 하면 멈추고 묻습니다.
- 커밋 메시지 끝에 `Co-Authored-By:` 줄을 남깁니다.
- 테스트 명령은 `.claude/settings.json`에 허용해 두었습니다. 그 밖의 명령은 실행 전에 확인을 받습니다.

<!-- omd:start v=1 hash=a0905ab87d60 -->
# Design System (oh-my-design)

Read the standalone design contract at **@./DESIGN.md** before any UI,
styling, microcopy, or motion work. When a valid adopted Core v2
`.omd/system/manifest.json` declares `profile: portable-core` and binds exact
graph/projection hashes, the System Graph is machine authority and DESIGN.md is
its standalone projection. A migration candidate is never adopted authority.

Preference log (pending corrections): @./.omd/preferences.md

Precedence: pending explicit preference corrections > adopted Bound System
graph/standalone DESIGN.md > your defaults. Fold pending corrections into the
graph and regenerate the projection before clearing them.
<!-- omd:end -->
