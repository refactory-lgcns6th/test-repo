# test-repo · 벤핏 ERP 연동 테스트용 개발 저장소

Re:Factory 5조 최종 프로젝트 **벤핏(Ven:Fit)** 이 고객사 ERP와 어떻게 이어지는지 로컬에서 시연·검증하는 저장소입니다. 모든 데이터는 가상입니다.

## ERP별 바로가기

ERP마다 폴더가 따로이고 포트가 겹치지 않아 함께 띄울 수 있습니다. 명령은 저장소 루트에서 실행합니다.

| ERP | 폴더 | 화면 | Ven:Fit이 붙는 주소 | 실행 |
| --- | --- | --- | --- | --- |
| **가람디스플레이** (신규 B안, 마이크로서비스) | [`mock_companies/garam/`](mock_companies/README.md#가람디스플레이-b형) | http://127.0.0.1:8100 | http://127.0.0.1:8101/api | `python -B mock_companies/run.py garam --reset --demo` |
| **도담푸드** (K-ERP형, 마이크로서비스) | [`mock_companies/dodam/`](mock_companies/README.md#도담푸드-k-erp형) | http://127.0.0.1:8200 | http://127.0.0.1:8201/erp | `python -B mock_companies/run.py dodam --reset --demo` |
| **ERP_first** (기존 시연, 벤핏 Chat·Work·메일함·법령 검토 포함) | [`ERP_first/`](ERP_first/README.md) | http://127.0.0.1:8765 | 한 서버 안 | `python -B ERP_first/server.py --setup` 후 `python -B ERP_first/server.py` |
| **나루결 ERP** (`ERP_second`, 신규 A안, 문서 분리형) | `ERP_second/` (**아직 `feature/erp-v2` 브랜치**) | http://127.0.0.1:8768 | 한 서버 안 | `python -B ERP_second/server.py --setup` 후 `python -B ERP_second/server.py` |

- 가람·도담은 서로 모르는 두 회사입니다. DB, Kafka, 네트워크, 인증이 모두 따로입니다.
  - 두 회사를 함께 띄우려면 `run.py`에서 회사 이름을 빼면 됩니다.
  - `--demo`를 빼면 회사와 관리자 계정만 있는 빈 ERP로 시작합니다.
  - Docker(`docker compose up --build`)나 kind + Argo CD(`mock_companies/deploy/local-up.ps1`)로도 띄울 수 있습니다. 주소는 같습니다. 자세한 내용은 [mock_companies/README.md](mock_companies/README.md)에 있습니다.
- 벤핏 쪽 연결 방법(주소, 헤더, 허용 경로, 오류 형식)은 [mock_companies/docs/venfit-integration.md](mock_companies/docs/venfit-integration.md)에 있습니다.
- 사용하는 포트:
  - 가람 8100–8113, 도담 8200–8213
  - ERP_first 8765–8767
  - ERP_second 8768

| 그 밖의 폴더 | 내용 |
| --- | --- |
| [`docs/`](docs/) | 브랜치 규칙, 에이전트 작업 기록, 법령 원문 보관본(ERP_first 법령 검토가 읽음) |

## 준비물

- Python 3.11 이상 (세 폴더 모두 표준 라이브러리만 사용, `pip install` 불필요). mock_companies의 Docker 이미지만 Kafka 연결에 `kafka-python`을 설치합니다.
- mock_companies를 Docker나 kind로 띄울 때만 Docker Desktop, kind, kubectl, PowerShell 7이 필요합니다.
- SQLite 3.37 이상 (Python에 포함된 것으로 충분)
- ERP_first의 자연어 접수·법령 기능만 `ANTHROPIC_API_KEY`가 필요합니다. `ERP_first/.env.example`을 `.env.local`로 복사해서 씁니다. 키와 `.env.local`은 커밋하지 않습니다.

## 테스트

```bat
python -B -m unittest discover -s ERP_first/tests -v
cd mock_companies && python -B -m unittest discover -s tests -t . -v
```

## 협업 규칙

- 브랜치·커밋·PR 규칙: [docs/BRANCH_RULES.md](docs/BRANCH_RULES.md)
- AI 에이전트(Claude Code, Codex, Cursor, Copilot 등) 공통 지침: [AGENTS.md](AGENTS.md)
- AI가 한 작업은 [docs/agent-log.md](docs/agent-log.md)에 남깁니다.
