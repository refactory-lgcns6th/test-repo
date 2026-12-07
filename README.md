# test-repo · 벤핏 ERP 연동 테스트용 개발 저장소

Re:Factory 5조 최종 프로젝트 **벤핏(Ven:Fit)** 이 고객사 ERP와 어떻게 이어지는지 로컬에서 시연·검증하는 저장소입니다. 모든 데이터는 가상입니다.

## 폴더

| 폴더 | 내용 | 실행 |
| --- | --- | --- |
| [`ERP_first/`](ERP_first/README.md) | 기존 시연. ERP 화면, 벤핏 Chat·Work, 시연 메일함, 법령 검토가 한 서버에 있음 | `python -B ERP_first/server.py --setup` 후 `python -B ERP_first/server.py` → http://127.0.0.1:8765 |
| `ERP_second/` | 신규 A안(ERPNext 참고, 문서 분리형) 다품목 구매 API·화면. **아직 `feature/erp-v2` 브랜치에 있음** | `python -B ERP_second/server.py --setup` 후 `python -B ERP_second/server.py` → http://127.0.0.1:8768 |
| [`mock_companies/`](mock_companies/README.md) | 벤핏이 연결될 고객사 ERP 두 곳의 mock (둘 다 마이크로서비스, 회사마다 Ven:Fit 외부 API 하나). 가람디스플레이(B안) · 도담푸드(K-ERP형) | `python -B mock_companies/run.py --reset` → Ven:Fit API 8101, 8201 · 직원용 8100, 8200 |
| [`docs/`](docs/) | 브랜치 규칙, 에이전트 작업 기록, 법령 원문 보관본 | |

## 준비물

- Python 3.11 이상 (세 폴더 모두 표준 라이브러리만 사용, `pip install` 불필요)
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
