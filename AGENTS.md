# AI 에이전트 공통 지침

Claude Code, Codex, Cursor, GitHub Copilot, Gemini 등 이 저장소에서 일하는 모든 AI 에이전트가 따르는 규칙입니다. 사람 팀원에게도 같은 규칙이 적용됩니다.

## 저장소 한눈에

| 폴더 | 무엇 | 담당 | 실행 | 테스트 |
| --- | --- | --- | --- | --- |
| `ERP_first/` | 기존 시연 (ERP + 벤핏 Chat·Work 한 서버) | yhi9839 | `python -B ERP_first/server.py` | `python -B -m unittest discover -s ERP_first/tests -v` |
| `ERP_second/` | 신규 A안 구매 API (`feature/erp-v2`) | kmg8187 | `python -B ERP_second/server.py` | `python -B -m unittest discover -s ERP_second/tests -v` |
| `mock_companies/` | 고객사 ERP 두 곳 (가람 B안, 도담 K-ERP형) 마이크로서비스 | 반정욱 | `python -B mock_companies/run.py` | `cd mock_companies && python -B -m unittest discover -s tests -t . -v` |
| `docs/law_file/` | 법령 공식 원문 보관본 | ERP_first 법령 기능 | | |

담당이 아닌 폴더는 고치기 전에 사용자에게 먼저 확인합니다.

## 언어와 의존성

- **Python 3.11 이상, 표준 라이브러리만** 씁니다 (`http.server`, `sqlite3`, `urllib`, `unittest`). 팀원이 Windows에서 `pip install` 없이 바로 실행하는 것이 전제입니다.
- 외부 패키지를 더해야 하면 먼저 사용자에게 묻고, 이유를 PR 본문에 적습니다.
- 테스트는 `unittest`로 씁니다. 실행은 `python -B`(바이트코드 파일을 만들지 않음)로 합니다.
- 명령 예시는 Windows cmd 기준으로 적고, 필요하면 PowerShell을 같이 적습니다.

## 데이터 규칙

- DB 스키마는 폴더별 `schema.sql`·`sql/`에 두고, 시드는 `seed.sql`에 둡니다. 코드 안에 CREATE TABLE을 흩어 놓지 않습니다.
- 수량은 1/1000 단위 정수(`*_milli`), 금액은 통화 최소 단위 정수(`*_minor`), 세율은 bp(1/10000)입니다. 실수(float)로 저장하지 않습니다.
- `mock_companies/`는 서비스마다 DB가 하나입니다. 다른 서비스 테이블을 FK로 묶지 말고 그 서비스의 `/internal/...` API로 확인합니다. `/internal` 경로는 게이트웨이 밖으로 노출하지 않습니다.
- 회사·사람·거래처·사업자번호·이메일은 가상 값만 씁니다. 실제 회사 이름이나 실제 개인정보를 시드에 넣지 않습니다.
- 재시도될 수 있는 쓰기(외부 전송, 승인, 재고 반영)는 승인 키나 문서 번호로 중복을 막습니다.

## 범위 규칙 (벤핏)

- 벤핏이 ERP에 쓰는 곳은 두 곳뿐입니다: 수행계획서 v0.9 사용 흐름 2번 PR 등록, 15번 추천 견적 전송.
- 발주(PO) 확정과 업체 등록은 ERP의 일입니다. 벤핏 쪽 코드가 발주를 만들게 하지 않습니다.
- 메일 발송, 독촉, 협상 메일, ERP 견적 전송은 구매 담당자 승인 뒤에만 실행합니다.

## 작업 흐름

1. `develop`에서 브랜치를 만듭니다. 이름과 커밋 형식은 [docs/BRANCH_RULES.md](docs/BRANCH_RULES.md)를 따릅니다. `main`, `develop`에 직접 푸시하지 않습니다.
2. 고친 폴더의 테스트를 돌리고, 통과한 뒤에 커밋합니다. 실패하는 테스트를 지우거나 건너뛰게 바꾸지 않습니다.
3. 사용자 문서(README 등)는 한국어로, 실행 명령과 결과를 같이 적습니다.
4. 작업이 끝나면 [docs/agent-log.md](docs/agent-log.md) 끝에 아래 형식으로 한 항목을 더합니다.

```markdown
## YYYY-MM-DD HH:MM KST · 작업 제목

### 무엇을 했나

- 바뀐 동작을 사용자 관점에서 두세 줄로

### 검증

- 돌린 테스트 명령과 결과 (예: 자동 테스트 7개 통과). 직접 확인하지 못한 것은 그렇다고 적기
```

## 하지 말 것

- `.env.local`, API 키, 토큰, SQLite DB, `__pycache__` 커밋
- 다른 사람 브랜치에 강제 푸시, 이력 재작성
- 확인하지 않은 결과를 "검증 완료"로 적기
