<div align="center">

# test-repo

**벤핏(Ven:Fit) ERP 연동 테스트용 개발 저장소**

Re:Factory 5조 최종 프로젝트 벤핏이 고객사 ERP와 어떻게 이어지는지 로컬에서 시연·검증합니다.

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![stdlib](https://img.shields.io/badge/dependencies-stdlib%20only-2ea44f)
![Kafka](https://img.shields.io/badge/Kafka-per%20company-231F20?logo=apachekafka&logoColor=white)
![Argo CD](https://img.shields.io/badge/Argo%20CD-kind-EF7B4D?logo=argo&logoColor=white)

모든 회사·사람·거래처·금액은 가상 데이터입니다.

</div>

---

## 한눈에 보기

| ERP | 성격 | 직원 화면 | Ven:Fit이 붙는 주소 | 실행 (저장소 루트) |
| --- | --- | --- | --- | --- |
| **가람디스플레이** · [`mock_companies/garam`](mock_companies/README.md#가람디스플레이-b형) | 신규 B안, Odoo 18형 구매 화면, 마이크로서비스 | http://127.0.0.1:8100 | http://127.0.0.1:8101/api | `python -B mock_companies/run.py garam --reset --demo` |
| **도담푸드** · [`mock_companies/dodam`](mock_companies/README.md#도담푸드-k-erp형) | K-ERP형, 청구품의 → 발주 → 입고, 마이크로서비스 | http://127.0.0.1:8200 | http://127.0.0.1:8201/erp | `python -B mock_companies/run.py dodam --reset --demo` |
| **ERP_first** · [`ERP_first`](ERP_first/README.md) | 기존 시연. 벤핏 Chat·Work·메일함·법령 검토 포함 | http://127.0.0.1:8765 | 한 서버 안 | `python -B ERP_first/server.py --setup` 후 `python -B ERP_first/server.py` |
| **나루결 ERP** · `ERP_second` | 신규 A안, 문서 분리형 (**아직 `feature/erp-v2` 브랜치**) | http://127.0.0.1:8768 | 한 서버 안 | `python -B ERP_second/server.py --setup` 후 `python -B ERP_second/server.py` |

> [!TIP]
> 처음이라면 **[팀원용 실행·사용 설명서 (PDF)](mock_companies/docs/mock-erp-manual.pdf)** 부터 보세요. mock ERP 두 곳을 띄우고 화면으로 업무를 해 보는 방법을 캡처와 함께 설명합니다.

## 빠른 시작

```bat
:: 가람·도담을 시연 데이터와 함께 띄운다 (Python 3.11+, pip 설치 없음)
python -B mock_companies\run.py --reset --demo
```

브라우저로 http://127.0.0.1:8100 (가람)과 http://127.0.0.1:8200 (도담)을 엽니다. 로그인 대신 화면 위에서 계정이나 사번을 고릅니다.

- `--demo`를 빼면 회사와 관리자 계정만 있는 **빈 ERP**로 시작합니다.
- Docker(`docker compose up --build`)나 kind + Argo CD(`mock_companies/deploy/local-up.ps1`)로도 띄울 수 있고, 주소는 같습니다.

## mock ERP는 이렇게 이어집니다

```mermaid
flowchart LR
  VF["Ven:Fit<br/>(이 저장소 밖)"]
  subgraph G["가람디스플레이"]
    GG["gateway :8101<br/>Ven:Fit 허용 경로만"] --> GS["기준정보 · 구매 · 메일"]
    GW["web :8100<br/>직원 화면"] --> GS
    GS -. 상태 변화 .- GK[("Kafka")]
  end
  subgraph D["도담푸드"]
    DG["gateway :8201<br/>Ven:Fit 허용 경로만"] --> DS["기준정보 · 구매 · 입고"]
    DW["web :8200<br/>직원 화면"] --> DS
    DS -. 상태 변화 .- DK[("Kafka")]
  end
  VF -- "PR 등록, 추천 견적 전송, 조회" --> GG
  VF -- "PR 등록, 추천 견적 전송, 조회" --> DG
```

- 가람과 도담은 **서로 모르는 두 회사**입니다. DB, Kafka, 네트워크, 인증이 모두 따로입니다.
- Ven:Fit은 회사마다 외부 API(gateway) 하나로만 붙고, 쓰기는 **PR 등록**과 **추천 견적 전송** 두 곳입니다. 승인·발주 확정·입고는 회사 직원이 직원 화면에서 합니다.
- 벤핏 쪽 연결 방법(주소, 헤더, 허용 경로, 오류 형식, 워크북과 다른 점)은 [Ven:Fit 연결 대응표](mock_companies/docs/venfit-integration.md)에 있습니다.

## 문서

| 문서 | 내용 |
| --- | --- |
| [mock_companies/README.md](mock_companies/README.md) | mock ERP 전체 설명: 실행, 기준정보, 직원 화면, 구조, Kafka 이벤트, 회사별 API |
| [mock_companies/docs/mock-erp-manual.pdf](mock_companies/docs/mock-erp-manual.pdf) | 팀원용 실행·사용 설명서 (화면 캡처 포함) |
| [mock_companies/docs/venfit-integration.md](mock_companies/docs/venfit-integration.md) | Ven:Fit 연결 대응표 |
| [ERP_first/README.md](ERP_first/README.md) | 기존 시연 ERP |
| [docs/BRANCH_RULES.md](docs/BRANCH_RULES.md) | 브랜치·커밋·PR 규칙 |
| [AGENTS.md](AGENTS.md) | AI 에이전트(Claude Code, Codex, Cursor, Copilot 등) 공통 지침 |
| [docs/agent-log.md](docs/agent-log.md) | AI 작업 기록 |
| [`docs/law_file/`](docs/law_file/) | 법령 원문 보관본 (ERP_first 법령 검토가 읽음) |

## 준비물

- **Python 3.11 이상**. 세 폴더 모두 표준 라이브러리만 씁니다. mock_companies의 Docker 이미지만 Kafka 연결에 `kafka-python`을 설치합니다.
- **SQLite 3.37 이상** (Python에 포함된 것으로 충분)
- mock_companies를 Docker나 kind로 띄울 때만: Docker Desktop, kind, kubectl, PowerShell 7
- ERP_first의 자연어 접수·법령 기능만 `ANTHROPIC_API_KEY`가 필요합니다. `ERP_first/.env.example`을 `.env.local`로 복사해서 씁니다. 키와 `.env.local`은 커밋하지 않습니다.

## 포트

| 사용처 | 포트 |
| --- | --- |
| 가람디스플레이 | 8100 화면 · 8101 Ven:Fit API · 8111–8113 내부 서비스 |
| 도담푸드 | 8200 화면 · 8201 Ven:Fit API · 8211–8213 내부 서비스 |
| ERP_first | 8765–8767 |
| ERP_second | 8768 |

ERP마다 포트가 겹치지 않아 함께 띄울 수 있습니다.

## 테스트

```bat
python -B -m unittest discover -s ERP_first/tests -v
cd mock_companies && python -B -m unittest discover -s tests -t . -v
```

## 협업 규칙

- `feature/*` → `develop` → `main` 순서로 PR로만 합칩니다. 자세한 규칙은 [docs/BRANCH_RULES.md](docs/BRANCH_RULES.md)에 있습니다.
- 다른 사람 폴더(`ERP_first/`, `ERP_second/`)를 고쳐야 하면 먼저 담당자에게 알립니다.
- AI가 한 작업은 [docs/agent-log.md](docs/agent-log.md)에 남깁니다.
