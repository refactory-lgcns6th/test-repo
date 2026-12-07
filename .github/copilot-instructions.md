이 저장소의 규칙은 루트의 AGENTS.md에 있습니다. 요약:

- Python 3.11+, 표준 라이브러리만 사용 (http.server, sqlite3, urllib, unittest). 외부 패키지는 팀 합의 뒤에만. 예외: mock_companies 컨테이너의 kafka-python.
- 수량은 1/1000 단위 정수(*_milli), 금액은 최소 단위 정수(*_minor). float로 저장하지 않음.
- mock_companies/는 서비스마다 DB 하나. 서비스 사이는 FK가 아니라 /internal API로 확인.
- 벤핏이 ERP에 쓰는 곳은 PR 등록과 추천 견적 전송 두 곳. 발주는 ERP의 일.
- 브랜치·커밋·PR 규칙은 docs/BRANCH_RULES.md. main, develop 직접 푸시 금지.
- 시드에는 가상 데이터만. .env.local, API 키, SQLite DB는 커밋하지 않음.
