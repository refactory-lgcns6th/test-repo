# ERP 연동 대응표

VDF디스플레이와 도담푸드는 각자의 승인·견적요청·발주 흐름을 갖는 간이 ERP입니다. 외부 시스템이 고객사별 경로와 문서 형식을 해석하는 일은 어댑터가 담당합니다.

## 접속 정보

아래 예시 값(`C01/IC/park`, `E2001`, `PR-1042` 등)은 **시연 데이터**입니다. 시연 데이터는 `python -B run.py --reset --demo`나 compose의 `MOCK_ERP_DEMO=1`로 넣습니다. 그냥 띄우면 회사와 관리자 계정만 있는 빈 ERP이고, 사용자·품목·거래처는 고객사 관리자가 등록합니다. 계약(주소, 헤더, 요청·응답 모양)은 어느 쪽이든 같습니다. `run.py`, `docker compose`, kind(`deploy/local-up.ps1`) 어느 것으로 띄워도 주소가 같습니다.

| 항목 | VDF디스플레이 | 도담푸드 |
| --- | --- | --- |
| 기본 주소 | `http://127.0.0.1:8101/api` | `http://127.0.0.1:8201/erp` |
| 회사 인증 | `X-Api-Key: vdf-demo-key` | `Authorization: Bearer dodam-demo-token` |
| 사용자 식별 | `X-Erp-User: C01/IC/park` (회사/사업장/로그인) | `X-Emp-No: E2001` (사번), 사업장은 경로 `/sites/IC` |
| 권한 모델 | 역할 3종 (requester · buyer · approver) + 회사·사업장 범위 | 사번 × 사업장 × 메뉴 × 행위 |
| 범위 밖 문서 | `404` (존재 여부도 숨김) | 권한 없으면 `403`, 문서 없으면 `404` |
| 요청 키 | `PR-1042` (숫자 ID에 접두어) | `QP20261201001` (품의번호) |
| 요청 상태 | `status.code` 10 등록 → 20 1차 승인(팀장) → 30 2차 승인(구매팀). 코드는 그대로이고 이름만 바뀌었습니다(2026-12-07) | `approval_state` draft → submitted → approved / rejected, 종결은 `closed` 따로 |

**외부 API는 아래 대응표의 경로만 엽니다.** 그 밖의 경로(1차·2차 승인, 견적요청서(`/rfqs`)·작성 정책(`/rfq-policy`)·첨부 내려받기(`/attachments`), 회신 견적 등록, 발주 확정·취소, 발주 등록, 입고 등)는 Ven:Fit 외부 API에서 `404`입니다. 그런 업무는 회사 직원이 직원용 진입점(VDF 8100, 도담 8200)으로 합니다. 허용 목록은 `vdf/gateway/app.py`, `dodam/gateway/app.py`의 `VENFIT_ROUTES`에 있습니다.

## 게이트웨이에서 사용하는 업무

| 업무 | VDF디스플레이 (`/api` 뒤) | 도담푸드 (`/erp` 뒤) |
| --- | --- | --- |
| 품목 검색 | `GET /master/items?q=` | `GET /master/sites/{site}/items?q=` |
| 거래처·단가 | `GET /master/suppliers`, `GET /master/prices` | `GET /master/sites/{site}/vendors`, `GET /master/sites/{site}/prices` |
| 구매요청 등록·조회 | `POST/GET /purchase/purchase-requests` | `POST/GET /purchase/sites/{site}/approval-requests` |
| 구매 이력 | `GET /purchase/purchase-history` | `GET /purchase/sites/{site}/purchase-history` |
| 직원이 등록한 견적 조회 | `GET /purchase/purchase-requests/{key}/offers` | 직원 화면에서 견적요청서의 공급사 응답 조회 |
| 견적요청 메일 | `POST /mail/documents`에 ERP 발송 건 `order_id` 지정 후 승인·발송 | 메일은 별도 시스템으로 연동 |

구매요청의 외부 참조는 VDF `external_id`, 도담 `interface_key`입니다. 같은 참조를 다시 등록하면 ERP는 `409`와 최초 문서 번호를 반환합니다. 응답을 받지 못했으면 해당 참조로 조회합니다.

## 직원이 처리하는 견적과 발주

- VDF는 기존 견적요청서의 공급사별 발송 건에 회신을 등록합니다. 직원은 구매요청의 견적 비교 화면에서 품목별로 견적을 비교하고 발주를 확정합니다.
- 도담은 기존 견적요청서에 거래처 응답을 등록하고 다음 회차를 관리합니다. 견적 비교에서 선택한 견적의 품목을 발주에 연결합니다.

외부 소싱 시스템의 추천 순위와 승인 상태는 그 시스템이 관리합니다. 실제 ERP에 붙일 때는 해당 제품과 고객사가 지원하는 견적 등록·선정 API에 어댑터를 연결합니다.

## 오류 형식

두 회사 공통입니다.

```json
{"error": {"status": 409, "message": "요청 PR-1042/1 잔량(4)보다 많이 발주할 수 없습니다.", "remaining": 4, "requested": 5}}
```
