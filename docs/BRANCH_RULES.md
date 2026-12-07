# 브랜치·커밋·PR 규칙

팀 공지(11/11, 팩토리팀 공지 · WBS · 산출물 제출 안내)를 이 저장소에 맞춰 옮긴 규칙입니다. 사람과 AI 에이전트 모두 같은 규칙을 따릅니다.

## 1. WBS 번호

- 형식은 `대분류.중분류.작업` (예: `3.2.1`)입니다.
- 업무마다 담당자와 GitHub 이슈를 연결합니다. 말단 작업은 Jira 이슈(프로젝트 키 `RF`)와 GitHub 이슈를 둘 다 만듭니다.
- 이슈, 브랜치, 커밋, PR에 같은 WBS 번호를 씁니다.
- 봇·웹훅 없이 각 담당자가 직접 기록합니다.

## 2. 브랜치

| 브랜치 | 용도 | 어디로 합치나 |
| --- | --- | --- |
| `main` | 발표·시연 기준. 직접 푸시 금지 | `develop`에서 PR |
| `develop` | 통합 브랜치. 직접 푸시 금지 | `feature/*` 등에서 PR |
| `feature/<WBS>-<짧은-설명>` | 기능 개발 (예: `feature/3.2.1-mock-erp`) | `develop` |
| `fix/<WBS>-<짧은-설명>` | 버그 수정 | `develop` |
| `docs/<짧은-설명>` | 문서만 바꿀 때 | `develop` |
| `chore/<짧은-설명>` | 설정·정리 | `develop` |
| `hotfix/<짧은-설명>` | 시연 직전 `main`의 긴급 수정 | `main`, 이후 `develop`에도 반영 |

- 브랜치 이름은 영문 소문자·숫자·하이픈만 씁니다.
- WBS 번호가 아직 없는 작업은 번호 없이 시작하고, 번호가 생기면 PR 제목과 본문에 적습니다.
- 다른 사람 폴더(예: `ERP_first/`, `ERP_second/`)를 고쳐야 하면 먼저 담당자에게 알립니다.

## 3. 커밋

```
<type>: <무엇을 했는지 한 줄> (WBS 3.2.1)
```

- `type`: `feat` 기능 · `fix` 버그 · `docs` 문서 · `test` 테스트 · `refactor` 동작 변화 없는 정리 · `chore` 설정
- 한 커밋에는 한 가지 목적만 담습니다.
- `.env.local`, API 키, SQLite DB 파일, `__pycache__`는 커밋하지 않습니다 (`.gitignore`에 있음).
- AI 에이전트가 만든 커밋은 끝에 `Co-Authored-By:` 줄을 남겨 누가 같이 썼는지 보이게 합니다.

## 4. Pull Request

- `main`에는 PR로만 반영하고, 1인 이상 리뷰를 받습니다. `develop`도 같은 방식을 권장합니다.
- 제목: `[WBS 3.2.1] 무엇을 했는지`
- 본문에 `Closes #이슈번호`를 적어 이슈를 연결합니다. 템플릿은 `.github/pull_request_template.md`가 자동으로 채웁니다.
- 테스트를 돌린 명령과 결과를 본문에 적습니다. 화면이 바뀌었으면 스크린샷을 붙입니다.
- 리뷰에서 나온 요청은 같은 브랜치에 커밋을 더해 반영합니다.

## 5. GitHub 설정 (저장소 관리자가 할 일)

아래는 문서로만 정한 규칙입니다. 실제로 막으려면 관리자가 Settings → Branches에서 `main`, `develop`에 보호 규칙을 겁니다.

- Require a pull request before merging
- Require approvals: 1
- Do not allow bypassing the above settings (선택)
