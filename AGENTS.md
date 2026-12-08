# AI 에이전트 공통 지침

Claude Code, Codex, Cursor, GitHub Copilot, Gemini 등 이 저장소에서 일하는 모든 AI 에이전트가 따르는 규칙입니다. 사람 팀원에게도 같은 규칙이 적용됩니다.

## 저장소 한눈에

| 폴더 | 무엇 | 담당 | 실행 | 테스트 |
| --- | --- | --- | --- | --- |
| `ERP_first/` | 기존 시연 (ERP + 벤핏 Chat·Work 한 서버) | yhi9839 | `python -B ERP_first/server.py` | `python -B -m unittest discover -s ERP_first/tests -v` |
| `ERP_second/` | 나루결 ERP: 신규 A안, 문서 분리형 구매 (한 서버) | kmg8187 | `python -B ERP_second/server.py` | `python -B -m unittest discover -s ERP_second/tests -v` |
| `mock_companies/` | Ven:Fit이 연결할 고객사 ERP 두 곳의 mock (VDF B안, 도담 K-ERP형). 둘 다 마이크로서비스, 회사마다 Ven:Fit 전용 외부 API(gateway) 하나 | 반정욱 | `python -B mock_companies/run.py` | `cd mock_companies && python -B -m unittest discover -s tests -t . -v` |
| `docs/law_file/` | 법령 공식 원문 보관본 | ERP_first 법령 기능 | | |
| `docs/manuals/`, `docs/images/` | ERP별 사용 매뉴얼 PDF·원본, README·매뉴얼 화면과 로고 | 공용 | `python -B docs/manuals/src/build.py` (PDF 다시 만들기) | |

담당이 아닌 폴더는 고치기 전에 사용자에게 먼저 확인합니다.

## 언어와 의존성

- **Python 3.11 이상, 표준 라이브러리만** 씁니다 (`http.server`, `sqlite3`, `urllib`, `unittest`). 팀원이 Windows에서 `pip install` 없이 바로 실행하는 것이 전제입니다.
- 외부 패키지를 더해야 하면 먼저 사용자에게 묻고, 이유를 PR 본문에 적습니다.
- 예외: `mock_companies/`의 컨테이너 이미지는 Kafka 연결에 `kafka-python`을 씁니다(사용자 승인 2026-12-07). 로컬 `run.py`와 테스트는 여전히 pip 없이 돕니다.
- 테스트는 `unittest`로 씁니다. 실행은 `python -B`(바이트코드 파일을 만들지 않음)로 합니다.
- 명령 예시는 Windows cmd 기준으로 적고, 필요하면 PowerShell을 같이 적습니다.

## 코드 스타일: Ponytail (full)

UI와 모든 코드는 [Ponytail](https://github.com/DietrichGebert/ponytail)(MIT) 규칙을 따릅니다. Claude Code는 `.claude/settings.json`에 플러그인이 등록되어 있습니다(작업 공간 신뢰 후 `claude plugin install ponytail@ponytail --scope project`). 다른 에이전트도 아래 요약을 따릅니다.

- 요청을 끝까지 해내되 새 코드는 가장 적게 씁니다. 바꾸기 전에 호출하는 곳, 테스트, 설정까지 영향 범위를 먼저 확인합니다.
- 확인 순서는 이렇습니다. 꼭 필요한가 → 이 저장소에 이미 있는가(헬퍼·패턴) → 표준 라이브러리 → 이미 설치된 의존성 → 한눈에 읽히는 한 줄 → 그래도 안 되면 최소한의 코드.
- 요청받지 않은 추상화, 래퍼, 옵션, 설정, "나중을 위한" 코드는 넣지 않습니다. 추가보다 삭제를 먼저 봅니다.
- 한계가 있는 지름길에는 `shortcut: <한계>, <언제 바꿀지>` 주석을 답니다. 새 분기·루프·파서·금액·보안 로직에는 작은 테스트를 남깁니다.
- 줄이지 않는 것: 신뢰 경계의 검증, 데이터 손실을 막는 오류 처리, 보안, 접근성, 사용자가 요청한 것.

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

아래 블록의 DESIGN.md(OMD 디자인 시스템)는 `mock_companies/vdf/web` 직원 화면에만 적용합니다. 다른 폴더의 화면에는 적용하지 않습니다.

<!-- omd:start v=1 hash=fcd83d14cd18 -->
## Design System (oh-my-design)

**Before any UI, styling, copy, or motion change, open and read `./DESIGN.md` in full.** It is the standalone design contract. If an exact valid adopted Core v2 manifest exists, its hash-bound System Graph is machine authority and DESIGN.md is the projection. A migration candidate remains non-authoritative.

If present, read `./.omd/preferences.md` — pending explicit corrections override the current contract until atomically folded into the graph/projection. Apply them and flag conflicts.
<!-- omd:end -->
