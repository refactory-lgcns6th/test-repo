# 벤핏 연결 대응표

벤핏 팀이 두 mock 회사에 어댑터를 붙일 때 보는 표입니다. 두 회사는 일부러 API 모양이 다릅니다. 벤핏 쪽 어댑터가 회사마다 다른 모양을 같은 내부 형식으로 바꾸는 구조를 전제로 합니다.

## 접속 정보

아래 예시 값(`C01/IC/park`, `E2001`, `PR-1042` 등)은 **시연 데이터**입니다. 시연 데이터는 `python -B run.py --reset --demo`나 compose의 `MOCK_ERP_DEMO=1`로 넣습니다. 그냥 띄우면 회사와 관리자 계정만 있는 빈 ERP이고, 사용자·품목·거래처는 고객사 관리자가 등록합니다. 계약(주소, 헤더, 요청·응답 모양)은 어느 쪽이든 같습니다. `run.py`, `docker compose`, kind(`deploy/local-up.ps1`) 어느 것으로 띄워도 주소가 같습니다.

| 항목 | 가람디스플레이 (B형) | 도담푸드 (K-ERP형) |
| --- | --- | --- |
| 기본 주소 | `http://127.0.0.1:8101/api` | `http://127.0.0.1:8201/erp` |
| 회사 인증 | `X-Api-Key: garam-demo-key` | `Authorization: Bearer dodam-demo-token` |
| 사용자 식별 | `X-Erp-User: C01/IC/park` (회사/사업장/로그인) | `X-Emp-No: E2001` (사번), 사업장은 경로 `/sites/IC` |
| 권한 모델 | 역할 3종 (requester · buyer · approver) + 회사·사업장 범위 | 사번 × 사업장 × 메뉴 × 행위 |
| 범위 밖 문서 | `404` (존재 여부도 숨김) | 권한 없으면 `403`, 문서 없으면 `404` |
| 요청 키 | `PR-1042` (숫자 ID에 접두어) | `QP20261201001` (품의번호) |
| 요청 상태 | `status.code` 10 등록 → 20 검토 완료 → 30 구매 승인 | `approval_state` draft → submitted → approved / rejected, 종결은 `closed` 따로 |

**외부 API는 아래 대응표의 경로만 엽니다.** 그 밖의 경로(검토·승인, RFQ 생성, 회신 견적 등록, 발주 확정·취소, 발주 등록, 입고 등)는 Ven:Fit 외부 API에서 `404`입니다. 그런 업무는 회사 직원이 직원용 진입점(가람 8100, 도담 8200)으로 합니다. 허용 목록은 `garam/gateway/app.py`, `dodam/gateway/app.py`의 `VENFIT_ROUTES`에 있습니다.

가람 메일은 견적요청(RFQ) 메일만 만들 수 있습니다. 발주서 메일은 ERP 구매 담당자가 보내는 것이라 외부 API에서 만들기(`POST /mail/documents`에 `template: "PO"`), 승인, 발송 모두 `403`입니다. 이 경로의 기존 호출(`template` 없이 `order_id`만)은 그대로 RFQ 메일입니다.

## 수행계획서 v0.9 사용 흐름과 대응

| 벤핏이 하는 일 | 가람디스플레이 | 도담푸드 |
| --- | --- | --- |
| 품목 규격 조회 | `GET /master/items?q=` | `GET /master/sites/IC/items` |
| 담당자 권한 확인 | `GET /master/me` (role) | `GET /master/sites/IC/me` (permissions) |
| 기존 거래처 목록 | `GET /master/suppliers` | `GET /master/sites/IC/vendors` |
| 단가 | `GET /master/prices?item=&on=` (거래처별 유효기간 단가) | `GET /master/sites/IC/prices?item=&on=` (공통·거래처 단가 이력) |
| 구매 이력·직전 단가 | `GET /purchase/purchase-history?item=` | `GET /purchase/sites/IC/purchase-history?item=` |
| **2번 PR 등록** (쓰기 ①) | `POST /purchase/purchase-requests` 요청자 계정으로 | `POST /purchase/sites/IC/approval-requests` 요청자 사번으로 (`submit: true`면 상신까지) |
| 요청 목록·상세, 품목별 잔량 | `GET /purchase/purchase-requests[/{key}]` → `lines[].requested/ordered/remaining` | `GET /purchase/sites/IC/approval-requests[/{no}]` → `lines[].requested/ordered/remaining` |
| 견적요청 메일 | 회사 메일 서비스 사용 가능: `POST /mail/documents` → `GET /mail/documents/{id}` → `approve` → `dispatch` (초안 수정 `PUT`은 직원용에서만) | 회사 ERP에 메일 기능 없음 (벤핏 쪽에서 처리) |
| 추천 견적에 넣을 견적 ID | `GET /purchase/purchase-requests/{key}/offers` (회신 견적 비교) | (견적 내용 자체를 보내므로 필요 없음) |
| **15번 추천 견적 전송** (쓰기 ②) | `POST /purchase/quote-handoffs` (회사 ERP에 등록된 견적 ID를 순위대로) | `POST /purchase/sites/IC/quote-inbox` (견적 내용 자체를 순위대로) |
| 발주 결과 조회 | `GET /purchase/purchase-requests/{key}`의 `documents[].state == purchase` | `GET /purchase/sites/IC/purchase-orders?request_no=` |
| PR 상신 | (등록 즉시 `10 등록`) | `POST /purchase/sites/IC/approval-requests/{no}/submit` |
| 보낸 추천 견적 조회 | `GET /purchase/quote-handoffs` | `GET /purchase/sites/IC/quote-inbox` |

두 회사 모두 추천 견적을 받아도 **발주는 만들지 않습니다.** 발주는 각 회사 ERP에서 구매 담당자가 확정합니다.

## 재시도 규칙

- 추천 견적 전송은 `approval_key`(가람) / `handoff_key`(도담)로 한 번만 처리됩니다. 같은 키로 같은 내용을 다시 보내면 `200`과 `replay: true`, 다른 내용이면 `409`입니다. 응답을 못 받았을 때는 같은 키로 다시 보내면 됩니다.
- 가람 메일 발송 승인도 `approval_key`와 검토한 `revision`을 같이 보냅니다. 초안이 그 사이 바뀌었으면 `409`입니다.

## 오류 형식

두 회사 공통입니다.

```json
{"error": {"status": 409, "message": "요청 PR-1042/1 잔량(4)보다 많이 발주할 수 없습니다.", "remaining": 4, "requested": 5}}
```

## 인수인계서 첫 공동 작업 기준 (가람 기준으로 재현)

| 기준 | 확인 방법 | 자동 테스트 |
| --- | --- | --- |
| 같은 요청 확인: 요청 키로 열면 밸브 10, 가스켓 20 두 줄 | `GET /purchase/purchase-requests/PR-1042` | `tests/test_garam.py` test_1 |
| 잔량 확인: 추천 견적 2건 전송 직후 발주 0건, V01 밸브 6개 발주 뒤 잔량 4 / 20 | handoff → award → 상세 재조회 | test_3 |
| 권한 확인: 인천 구매 계정은 열림, 다른 사업장·회사는 안 열림 | `C01/PT/lee`, `C02/IC/han`으로 조회 → 404 | test_2 |

## 워크북과 다른 점 (가람)

가람은 워크북과 달리, 벤핏이 자동으로 하는 구간에 ERP 직원 입력이 들어갑니다. 도담은 워크북과 맞습니다. **Ven:Fit 계약은 바꾸지 않고 이 차이만 기록하기로 했습니다** (2026-12-07).

| 워크북 단계 | 가람디스플레이 | 도담푸드 |
| --- | --- | --- |
| RFQ 발송 | ERP 직원이 공급사별 견적요청 문서를 만든 뒤, 벤핏이 회사 메일 서비스로 초안·승인·발송 | ERP에 메일 기능 없음 (벤핏 쪽에서 처리) |
| 견적 접수·등록 | ERP 직원이 회신 견적을 등록해야 견적 ID가 생김 | 벤핏이 견적 내용을 직접 보냄 |
| 15번 추천 견적 전송 | ERP에 등록된 견적 ID를 순위대로 | 견적 내용을 순위대로 |
| 발주 | ERP 구매 담당자가 확정 (회신 견적으로, 또는 단가표로 바로) | ERP 구매 담당자가 발주 등록 |

## 아직 합의가 필요한 것

- 도담의 `quote_inbox`는 K-ERP 참고 모델에 없던 테이블입니다. 실제 K-ERP류 ERP에 견적 수신 기능이 없다면, 벤핏이 추천 견적을 어디로 넘길지(별도 수신함 / 발주 초안의 단가 근거 / 첨부 문서)는 팀에서 정해야 합니다.
- PR 등록(2번 단계)을 누가 승인할지는 수행계획서 v0.9 승인 목록에 없습니다. mock 회사는 요청자 계정으로 등록만 받습니다.
- 위 "워크북과 다른 점"을 그대로 둘지, 가람도 견적 내용을 받게 바꿀지(바꾸면 Ven:Fit 계약이 바뀝니다).
