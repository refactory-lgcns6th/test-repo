# 벤핏 연결 대응표

벤핏 팀이 두 mock 회사에 어댑터를 붙일 때 보는 표입니다. 두 회사 모두 수행계획서 v1.8대로 **SAP S/4HANA 구조를 참고한 간이 ERP**입니다. 두 회사는 일부러 API 모양이 다릅니다. 벤핏 쪽 어댑터가 회사마다 다른 모양을 같은 내부 형식으로 바꾸는 구조를 전제로 합니다.

## 수행계획서 v1.8 기준 (2026-12-19, 이 절이 우선)

### 이 변경의 범위

**ERP를 고치기 위한 변경입니다. Ven:Fit의 책임은 바꾸지 않았습니다.** 이런 ERP와의 연동은 Ven:Fit 어댑터 책임입니다.

ERP는 실제 ERP처럼 자기 업무 문서만 압니다. 추천 순위, 최초·최종 유효 견적, 협상 같은 Ven:Fit의 개념은 ERP에 없습니다. ERP가 하는 일은 조회, PR 등록(요청 키로 중복 방지), 공급사 견적 접수(같은 공급사 재견적은 revision), 품목 행별 업체 선정 결과 기록, 메일 발송·받은 메일 조회, 접수번호 발급입니다. 발주서는 만들지 않습니다.

### 연동 5가지 대응 (§라)

| v1.8 연동 | VDF디스플레이 | 도담푸드 |
| --- | --- | --- |
| ① 품목 기준정보 조회 | `GET /master/items?q=` | `GET /master/sites/IC/items?q=` (품목코드·품목명·규격, 공백으로 나눈 낱말 모두 포함, 2026-12-19 추가) |
| ② PR 등록·조회 | `POST /purchase/purchase-requests` (`external_id`), `GET …?external_id=` | `POST /purchase/sites/IC/approval-requests` (`interface_key`), `GET …?interface_key=` |
| ③ 거래처·실적 조회 | `GET /master/suppliers` (`active`), `GET /purchase/purchase-history` | `GET /master/sites/IC/vendors` (`use_yn`), `GET /purchase/sites/IC/purchase-history` |
| ④ 견적·선정 결과 등록·수신 조회 | 견적 `POST/GET /purchase/quote-handoffs` → `receipt_no` `QH-…`와 문서별 `results[]`, 선정 `POST/GET /purchase/quote-awards` → `receipt_no` `QA-…` | 견적 `POST/GET /purchase/sites/IC/quote-inbox` → `QI…`와 문서별 `results[]`, 선정 `POST/GET /purchase/sites/IC/quote-awards` → `QA…` |
| ⑤ 메일 발송·수신 | 발송: 발송 건에는 `POST /mail/documents {order_id}`(RFQ), 구매요청에는 `POST /mail/documents {request_key, supplier, subject, body}`(일반 업무 메일 GEN) → `approve` → `dispatch`. 수신: `GET /mail/inbox?request_key=&supplier=` | ERP 메일 없음. 수행계획서대로 독립 메일 시스템(시연은 Mailpit) |

둘 다 발주서는 만들지 않습니다. 접수 응답의 `status`는 늘 `received`입니다(받았으면 바로 접수).

### ERP가 견적·선정을 기록하는 방식

| ERP 문서 | VDF | 도담 |
| --- | --- | --- |
| 공급사 견적 접수 | `quote-handoffs` 한 번에 접수번호 하나. 처음인 공급사는 그 공급사 몫의 견적요청서·발송 건과 rev1, 이미 외부 견적이 있는 공급사는 같은 발송 건에 rev2, rev3 … | `quote-inbox` 한 번에 접수번호 하나. 같은 거래처의 재견적은 `revision` 2, 3 … |
| 업체 선정 결과 (품목 행마다) | `quote-awards {offer_id, reason, request_lines}` (최신 revision 견적만, 품목 행 하나에 하나) | `quote-awards {vendor_code, reason, request_lines}` (그 거래처의 마지막 견적 접수번호가 같이 남음) |

- `request_lines`를 빼면 그 견적이 담은 품목 행 전부를 선정합니다. 선정이 끝난 품목 행의 견적은 그 문서만 거절됩니다(`LINE_AWARDED`).
- 키 규칙: 접수 건은 VDF `approval_key`, 도담 `handoff_key`, 선정은 VDF `approval_key`, 도담 `award_key`. 같은 키·같은 내용은 `200 replay`, 다른 내용은 `409`.
- 계약 경로 선정은 v1.8 범위 밖(계약서 작성 제외)이라 두지 않았습니다.

### 문서 단위 접수와 결과 (FR-17 부분 실패·응답 유실)

S/4HANA가 공급사 견적마다 확인 메시지(외부 ID, ERP 번호, 로그 메시지)를 돌려주는 것처럼, 견적 접수는 **공급사 문서 한 건씩** 접수·거절합니다.

```json
{"receipt_no": "QH-20261219-001", "status": "partially_received",
 "results": [{"seq": 1, "supplier": "V02", "external_ref": "VF-V02", "status": "received", "offer_id": 812, "replay": false, "code": null, "message": null},
             {"seq": 2, "supplier": "V99", "external_ref": "VF-V99", "status": "rejected", "offer_id": null, "code": "INVALID", "message": "…"}],
 "offers": [ … 접수된 문서만 … ]}
```

- 접수 건 `status`: `received`(전부), `partially_received`(일부), `rejected`(전부 거절). 거절이 있어도 접수번호는 나오고, HTTP는 `201`입니다.
- 거절 `code`: `INVALID`·`NOT_FOUND`·`CONFLICT`(ERP 검사 오류), `UNKNOWN_VENDOR`, `UNKNOWN_LINE`, `NOT_THIS_REQUEST`, `NOT_LATEST`, `LINE_AWARDED`, `DUPLICATE_IN_REQUEST`, `EXTERNAL_REF_CONFLICT`. `message`는 사람이 읽는 사유입니다.
- `offers[].external_ref`(보내는 쪽 견적 번호, 선택): 같은 PR·품의에서 이미 접수된 번호·내용이면 다시 만들지 않고 `replay: true`와 처음 ERP 번호를 돌려줍니다. 같은 번호에 다른 내용이면 그 문서만 `EXTERNAL_REF_CONFLICT`. 그래서 응답을 못 받았을 때 거절·미확인 공급사만 새 키로 다시 보내도 접수된 공급사는 그대로입니다.
- 다시 조회: VDF `GET /purchase/quote-handoffs?external_ref=`, 도담 `GET /purchase/sites/IC/quote-inbox?external_ref=` (`approval_key`·`handoff_key`로도 찾음).
- 최초·최종 같은 반영 유형은 ERP 결과에 없습니다. ERP는 접수번호와 revision만 돌려줍니다.

### 바뀐 계약 (2026-12-19)

| 전 | 후 | 이유 |
| --- | --- | --- |
| 견적 전송에 `selection_reason` 필수, 배열 순서·`rank`가 순위 | `selection_reason`·`rank` 없음. 선택 `note`, 응답은 받은 순서 `seq`와 `revision` | 실제 ERP 견적 문서에는 순위·추천 사유가 없음 |
| 선정 결과를 견적 전송에 섞음 | `quote-awards`로 따로, 품목 행마다 | v1.8 FR-15: 견적과 선정 결과를 각각 기록. 업무 세션이 PR 품목 행 단위 |
| 견적 묶음 전체가 성공하거나 `400`·`409` | 공급사 문서 단위로 접수·거절, `results[]`에 `code`·`message`, `external_ref`로 문서 재전송·조회 | v1.8 FR-17 부분 실패·응답 유실 |
| VDF 새 키로 다시 보내면 견적요청서가 하나 더 생김 | 이미 외부 견적이 있는 공급사는 같은 발송 건에 revision, 처음인 공급사는 그 공급사 몫의 견적요청서(그 PR 품목만) | 실제 ERP의 견적 개정과 같게 |
| 도담 품목 검색 없음 | `?q=` | v1.8 ① 품목명·규격으로 찾기 |
| VDF 메일은 견적요청서 발송 건에만 | 구매요청에 붙는 일반 업무 메일(GEN), 받은 메일 조회도 외부 API로 엶 | v1.8 ⑤ 독촉·재문의·협상 메일, 회신 받기 |

스키마가 바뀌어서 이미 만든 DB는 `python -B run.py --reset`으로 다시 만들어야 합니다.

아래 절들은 그 전 기록입니다. 위 절과 다르면 위 절을 따릅니다.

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

VDF 메일은 외부 API에서 견적요청(RFQ) 메일과 구매요청에 붙는 일반 업무 메일(GEN)만 만들 수 있습니다. 발주서 메일은 ERP 구매 담당자가 보내는 것이라 외부 API에서 만들기(`POST /mail/documents`에 `template: "PO"`), 승인, 발송 모두 `403`입니다. 기존 호출(`template` 없이 `order_id`만)은 그대로 RFQ 메일, `order_id` 없이 `request_key`를 주면 GEN입니다.

## 수행계획서 v1.0 시나리오와 대응

| 벤핏이 하는 일 | VDF디스플레이 | 도담푸드 |
| --- | --- | --- |
| 품목 규격·포장 조회 | `GET /master/items?q=` → `pack_uom_code`·`pack_qty_milli` | `GET /master/sites/IC/items` (검색 없음, 어댑터가 거름) → `pack_uom_code`·`pack_qty_milli` |
| 담당자 권한 확인 | `GET /master/me` (role) | `GET /master/sites/IC/me` (permissions) |
| 기존 거래처 목록·거래 가능 상태 | `GET /master/suppliers` → `active` (1/0) | `GET /master/sites/IC/vendors` → `use_yn` (Y/N) |
| 단가 | `GET /master/prices?item=&on=` (거래처별 유효기간 단가) | `GET /master/sites/IC/prices?item=&on=` (공통·거래처 단가 이력) |
| 구매 이력·직전 단가·납기 실적 | `GET /purchase/purchase-history?item=` → `awarded_at`, `qty`, `unit_minor`, `delivery_on`(약속 납기) | `GET /purchase/sites/IC/purchase-history?item=` → `ordered_on`, `ordered`, `unit_price_minor`, `received`·`last_received_at`(입고 반영) |
| **시나리오 02 PR 등록** (FR-02, 쓰기 ①) | `POST /purchase/purchase-requests` 요청자 계정으로. 요청 키 `external_id` | `POST /purchase/sites/IC/approval-requests` 요청자 사번으로 (`submit: true`면 상신까지). 요청 키 `interface_key` |
| 요청 목록·상세, 품목별 잔량 | `GET /purchase/purchase-requests[/{key}]` → `lines[].requested/ordered/remaining`. 요청 키로 찾기 `?external_id=` | `GET /purchase/sites/IC/approval-requests[/{no}]` → `lines[].requested/ordered/remaining`. 연계 키로 찾기 `?interface_key=` |
| 견적요청 메일 | 회사 메일 서비스 사용 가능: `POST /mail/documents` → `GET /mail/documents/{id}` → `approve` → `dispatch` (초안 수정 `PUT`은 직원용에서만) | 회사 ERP에 메일 기능 없음 (벤핏 쪽에서 처리) |
| 추천 견적에 넣을 견적 ID | `GET /purchase/purchase-requests/{key}/offers` (회신 견적 비교, `offer_ids`로 보낼 때만) | (견적 내용 자체를 보내므로 필요 없음) |
| **시나리오 07 견적정보 전송** (FR-15, 쓰기 ②) | `POST /purchase/quote-handoffs`: 견적 내용(`offers`) 또는 ERP에 등록된 견적 ID(`offer_ids`) 중 하나를 순위대로 | `POST /purchase/sites/IC/quote-inbox` (견적 내용 자체를 순위대로) |
| 발주 결과 조회 | `GET /purchase/purchase-requests/{key}`의 `documents[].state == purchase` | `GET /purchase/sites/IC/purchase-orders?request_no=` |
| PR 상신 | (등록 즉시 `10 등록`) | `POST /purchase/sites/IC/approval-requests/{no}/submit` |
| 보낸 추천 견적·ERP 접수번호 조회 | `GET /purchase/quote-handoffs?request_key=` → `receipt_no` | `GET /purchase/sites/IC/quote-inbox?request_no=` → `receipt_no` |

두 회사 모두 추천 견적을 받아도 **발주는 만들지 않습니다.** 발주는 각 회사 ERP에서 구매 담당자가 확정합니다.

## 2026-12-07에 더한 선택 필드

두 회사의 구매요청과 견적요청이 Ven:Fit 가상 고객사의 **구매요청서 양식과 견적요청서(RFQ) 작성 정책**을 따르게 바뀌었습니다. 경로, 기존 필드, 요청 키(`PR-1042`, `QP…`)는 그대로입니다. 아래 필드는 모두 **선택**이라 보내지 않아도 예전처럼 동작합니다.

| 어디 | VDF디스플레이 | 도담푸드 |
| --- | --- | --- |
| PR 등록 요청 | `title`, `doc_type`(ZMNT·ZCON·ZCAP·ZDEV, 없으면 ZMNT), `remark`, `attachments:[{filename, mime_type, content_base64}]`(파일 하나 4MB), `lines[].need_by·equipment·note` | 같은 이름. `doc_type`이 없으면 ZCON |
| 미등록 자재 | `item_code` 대신 `item_name`, `specification`, `uom` | `item_code` 대신 `item_name`, `spec`, `uom_code` |
| PR 응답 | `title`(없으면 `reason`), `doc_type:{code,label}`, `dept`, `purchasing_dept`, `remark`, `lines[].need_by·equipment·note`. 상세는 `rfqs`, `attachments`(내용 없이 목록), `approvals`(1차·2차 승인 이력) | `title`, `doc_type`, `dept`, `purchasing_org`, `remark`, `lines[].uom_code·need_by·equipment·note`. 상세는 `rfqs`, `attachments`, `history`(작성·상신·승인·반려·종결·자재지정) |
| 회신 견적 비교·추천 견적 | `offers[]`에 **그 PR의 품목만** 담습니다. 한 견적요청서가 여러 PR을 묶을 수 있어서입니다. 그 PR 품목이 하나도 없는 견적은 빠집니다. 새 필드는 `request_keys`, `rfq`, `rfq_type`, `currency`, `payment_terms`, `shipping_minor`, `tax_included`, `meets`, `exceptions`, `attrs`, `lines[].is_substitute·offered_product·maker·model_no·moq_milli·note·attrs`, `total.charges_minor`(배송비 + 설치비 같은 유형별 비용) | (해당 없음) |
| 발주 조회 | (그대로) | `lines[].price_basis`에 `quote`(ERP에서 받은 견적 단가)가 더해지고, 그때 `lines[].quote:{response_id, line, rfq_no}`가 붙습니다 |

어댑터가 알아야 할 것:

- **`lines[].item_code`가 `null`일 수 있습니다.** 직원이 미등록 자재로 등록한 PR입니다. 자재코드는 발주할 때 ERP가 정합니다(도담은 그때 품의 품목에도 적고 이력에 `자재지정`을 남깁니다). 도담 추천 견적 접수함의 `item_code`도 같은 이유로 `null`일 수 있습니다.
- VDF `total.gross_minor`는 예전처럼 공급가 + 세액이고 배송비·부대비용은 넣지 않습니다. 따로 `charges_minor`를 보세요.
- 공급사가 세금 포함 단가로 답하면(`tax_included: true`) ERP가 세금 별도 단가로 바꿔 저장합니다. `unit_minor`·`unit_price_minor`는 늘 세금 별도입니다.
- 공급사 응답 항목 중 무엇이 필수인지는 정책에 "유형과 구매 조건에 따라 지정"으로만 있어 **가정으로 정했습니다**(`vdf/purchase/policy.py`, `dodam/purchase/policy.py`, 같은 표):
  - 필수: 단가계약의 수량별 단가·계약 기간·가격 조정 조건·정기 공급 물량, 설비·자산의 성능 충족 여부·보증 기간, 주문제작의 양산 소요 기간·제작 가능 여부
  - 해당 시 필수: 설치비·시운전 비용(RFQ에 설치 요구가 있을 때), 금형비·치공구비·샘플비(그 요구가 있을 때)

## 2026-12-08에 더한 것: 요청 키, VDF 견적 내용 수신

수행계획서 v1.0의 "요청 키로 중복 방지"(FR-02)와 "견적정보 수신"(FR-15)에 맞췄습니다. 모두 **선택**이라 기존 호출은 그대로 동작합니다. 스키마가 바뀌어서 이미 만든 DB는 `python -B run.py --reset`으로 다시 만들어야 합니다.

| 어디 | VDF디스플레이 | 도담푸드 |
| --- | --- | --- |
| PR 등록 요청 키 | `external_id` (문자열). 회사 안에서 하나 | `interface_key` (문자열). 회사 안에서 하나 |
| 같은 키로 다시 등록 | 새로 만들지 않고 `409`, `error.request_key`에 처음 PR 번호 | 새로 만들지 않고 `409`, `error.site`·`error.request_no`에 처음 품의 |
| 추천 견적 전송 | `offers` 또는 `offer_ids` 중 **하나만** (둘 다 보내거나 둘 다 없으면 `400`) | (그대로) |

VDF `offers[]` 한 건은 회신 견적 등록과 같은 이름을 쓰고, 공급사와 PR 줄 번호를 더합니다. 배열 순서가 순위입니다.

```json
{"request_key": "PR-1042", "approval_key": "vf-77", "selection_reason": "V02 단가 우위",
 "offers": [{"supplier": "V02", "contact": "S1", "external_number": "Q-031", "valid_till": "2026-12-31", "currency": "KRW",
             "lines": [{"request_line": 1, "offered_qty": 10, "unit_minor": 115000, "tax_bp": 1000, "delivery_on": "2026-12-16"}]}]}
```

- ERP는 받은 내용으로 견적요청서(`Ven:Fit 추천 견적 PR-…`, 일반 물품) 하나, 공급사별 발송 건(`sent`), 회신 견적을 만들고 응답은 `offer_ids` 방식과 같은 모양으로 돌려줍니다. 직원은 [견적 비교]에서 그 견적으로 바로 발주합니다. 발주는 여전히 만들지 않습니다.
- `supplier`는 ERP 기준정보에 있는 거래처 코드여야 합니다(없으면 `400`). `contact`가 없으면 `S1`입니다. `request_line`은 그 PR의 줄 번호이고 잔량이 남아 있어야 합니다.
- 같은 `approval_key`로 다시 보낼 때는 내용을 그대로 보내야 합니다. 내용을 바꿨다면 새 `approval_key`로 보냅니다(견적요청서가 하나 더 생깁니다).

## 2026-12-08 오후에 더한 것: 수행계획서 v1.0 §3.4 응답 항목

게이트웨이 경로는 모두 동작했지만(32건 직접 호출), 수행계획서 v1.0 §3.4·FR-15·E.6이 요구하는 응답 항목 중 빠진 것을 채웠습니다. 경로는 그대로이고 모두 **응답에 더한 필드와 선택 필터**라 기존 호출은 그대로 동작합니다. 스키마가 바뀌어서 이미 만든 DB는 `python -B run.py --reset`으로 다시 만들어야 합니다.

| v1.0 요구 | VDF디스플레이 | 도담푸드 |
| --- | --- | --- |
| §3.4 품목 포장 정보 | `pack_uom_code`(단위 코드), `pack_qty_milli`(1 포장에 든 기본 단위 수, 1/1000). 둘 다 `null`이면 낱개. 예: `MAT-100102` 1 BOX = 10 EA | 같은 이름. 예: `FG-50` 1 BX = 50 EA |
| §3.4 거래처 거래 가능 상태 | `active` (있던 필드) | `use_yn` `Y`/`N`. 거래를 멈춘 거래처도 목록에 남습니다(시연 `V470`). 발주를 막지는 않으니 후보에서 거르는 것은 Ven:Fit 몫 |
| §3.4 거래 실적의 납기 | `delivery_on`(약속 납기). 입고 서비스가 없어서 실제 입고일은 없습니다. 시연 데이터에 석 달 치 확정 발주 46건이 있습니다(예: `MAT-100142` V12 6EA, 납기 2026-11-25) | `received`(입고 반영 수량), `last_received_at`(마지막 입고 반영일, 아직 없으면 `null`) |
| FR-15·상태 8 ERP 접수번호 | `receipt_no` `QH-YYYYMMDD-NNN` (회사 안에서 하나) | `receipt_no` `QI` + 날짜 + 순번 (품의번호처럼 사업장마다) |
| E.6 기존 참조값으로 먼저 조회 | `GET /purchase/purchase-requests?external_id=` | `GET /purchase/sites/IC/approval-requests?interface_key=` |

- 추천 견적 전송이 `201`(또는 재전송 `200`)이면 목록의 **모든 견적이 한 번에** 받아진 것입니다. 일부만 받는 경우는 없어서, v1.0 §4.4 "두 업체 중 한 곳만 수신"은 Ven:Fit 쪽 테스트에서 흉내 내야 합니다.
- 재전송(`replay: true`)에도 처음과 같은 `receipt_no`가 나옵니다.
- 업체별 견적 버전은 VDF `offers[].external_number`, 도담 `offers[].source_ref`에 담으면 됩니다. 같은 키로 버전(내용)이 바뀌면 이미 `409`입니다.
- 관리자는 직원 화면 [기준정보]에서 포장 정보와 사용여부를 등록합니다.

## 재시도 규칙

- PR 등록은 `external_id`(VDF) / `interface_key`(도담)로 한 번만 만들어집니다. 등록 응답을 못 받았으면 먼저 `GET …?external_id=`(VDF) / `GET …?interface_key=`(도담)로 찾고(v1.0 E.6 "기존 참조값으로 먼저 조회"), 빈 목록일 때만 같은 키로 다시 보냅니다. 그 사이 다른 쪽이 먼저 만들었으면 `409`와 `error`에 든 처음 번호로 이어 가면 됩니다. 키 없이 보내면 예전처럼 보낼 때마다 새로 만듭니다.
- 추천 견적 전송은 `approval_key`(VDF) / `handoff_key`(도담)로 한 번만 처리됩니다. 같은 키로 같은 내용을 다시 보내면 `200`과 `replay: true`, 다른 내용(요청·품의, 사업장, 견적 순서·단가·수량 등 본문 어느 것이든)이면 `409`입니다. 응답을 못 받았을 때는 같은 키로 다시 보내면 됩니다.
- VDF 메일 발송 승인도 `approval_key`와 검토한 `revision`을 같이 보냅니다. 초안이 그 사이 바뀌었으면 `409`입니다.

## 실제 ERP 근거

mock 회사의 연계 동작은 실제 ERP가 하는 방식을 따랐습니다(2026-12-08 조사).

| 동작 | 실제 ERP | mock |
| --- | --- | --- |
| 생성 요청 재시도 | SAP SOAP 서비스는 MessageHeader UUID가 같은 요청을 한 번만 처리하고, OData는 OASIS Repeatable Requests(`Repeatability-Request-ID`)를 씁니다. Odoo는 External ID(`ir.model.data`)나 고유 참조 칸으로 먼저 찾습니다. 국산 ERP의 연계 키 규격은 공개 문서로 확인하지 못해 **가정**입니다 | VDF(Odoo형) `external_id`, 도담(K-ERP형) `interface_key`. 고유 제약 + 같은 키면 `409`와 처음 번호 |
| 외부 소싱 결과 받기 | SAP Ariba ↔ S/4HANA는 공급사 견적을 S/4HANA에 Supplier Quotation으로 만들고 낙찰은 발주·계약으로 돌아옵니다. Fairmarkit은 S/4HANA PR을 가져가 RFQ를 돌린 뒤 낙찰 결과를 PR에 다시 씁니다. Odoo는 견적을 RFQ(draft 발주 문서)의 단가로 둡니다 | VDF는 받은 견적 내용을 견적요청서·발송 건·회신 견적으로 기록. 도담은 접수함(그대로) |
| 같은 키·다른 내용 | IETF Idempotency-Key 초안은 `422`, OASIS는 `400`(선택), Stripe는 `idempotency_error`로 거절합니다 | 기존 계약대로 `409` |
| 포장 정보 | SAP 자재 마스터는 기본 단위 밖의 대체 단위를 분자·분모로 둡니다(MARM, 예: 1 BAG = 200 PC, 발주 단위도 대체 단위의 하나). Odoo는 제품마다 포장(이름·든 수량)을 두고 발주 줄에서 고릅니다. 국산 ERP는 공개 문서로 확인하지 못해 포장단위·입수량으로 **가정**했습니다 | 두 회사 모두 포장 단위 하나와 든 수량 |
| 거래 가능 상태 | Odoo는 거래처를 보관(`active` 거짓)해 목록·검색에서 빼고, 지난 발주는 남깁니다. 국산 ERP의 사용여부(Y/N)는 공개 문서로 확인하지 못한 **가정**입니다 | VDF `active`, 도담 `use_yn` |
| 납기 실적 | SAP 발주 이력(EKBE)은 입고 전기일(BUDAT)을 남기고, 표준 납기 준수 평가는 입고 전기일을 발주 납기와 비교합니다 | VDF는 약속 납기만, 도담은 입고 반영 수량·마지막 입고 반영일 |
| 접수번호 | Ariba 공급사 견적은 임시 번호로 시작해 S/4HANA로 넘어오면 S/4HANA 공급사 견적 번호로 바뀝니다. 받은 쪽 ERP가 자기 번호를 매깁니다 | VDF `QH-…`, 도담 `QI…` |

출처: [OASIS Repeatable Requests 1.0](https://docs.oasis-open.org/odata/repeatable-requests/v1.0/repeatable-requests-v1.0.html), [IETF Idempotency-Key 초안](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/), [SAP Help: 멱등 서비스](https://help.sap.com/saphelp_tm93/helpdata/en/ed/8ccb8d3c62430681a66dbc6511a15a/content.htm), [SAP Learning: Ariba 견적·낙찰 연동](https://learning.sap.com/courses/sap-ariba-integration-features-and-functions/analyzing-request-for-quotation-rfq-and-quote-message-configurations), [Fairmarkit S/4HANA PR 연동](https://docs.fairmarkit.com/buyers/integrations/sap-s-4hana-integration/purchase-requisition-sync), [Odoo 18 RFQ](https://www.odoo.com/documentation/18.0/ko/applications/inventory_and_mrp/purchase/manage_deals/rfq.html), [Stripe Idempotent requests](https://docs.stripe.com/api/idempotent_requests), [SAP 대체 단위 분자·분모](https://blogs.sap.com/2014/01/30/quick-tip-on-how-to-keep-numerator-denominator-straight-in-your-head/), [Odoo 17 포장](https://www.odoo.com/documentation/17.0/applications/inventory_and_mrp/inventory/product_management/product_tracking/packaging.html), [Odoo 연락처 보관](https://www.odoo.com/documentation/saas-19.2/applications/essentials/contacts.html), [SAP Help: 거래처 납기 준수](https://help.sap.com/saphelp_dm40/helpdata/en/d0/4ec637ba355372e10000009b38f8cf/content.htm), [SAP EKBE 필드](https://leanx.eu/sap/table/ekbe/), [SAP Learning: Ariba 견적 임시 번호](https://learning.sap.com/courses/introducing-sap-ariba-direct-materials-sourcing-for-auto-and-industrial-manufacturing-in-sap-s-4hana/configuring-an-interim-number-range-in-sap-ariba-supplier-quotation-management), Pat Helland, "Idempotence Is Not a Medical Condition", ACM Queue 10(4), 2012.

## 오류 형식

두 회사 공통입니다.

```json
{"error": {"status": 409, "message": "요청 PR-1042/1 잔량(4)보다 많이 발주할 수 없습니다.", "remaining": 4, "requested": 5}}
```

## 인수인계서 첫 공동 작업 기준 (VDF 기준으로 재현)

| 기준 | 확인 방법 | 자동 테스트 |
| --- | --- | --- |
| 같은 요청 확인: 요청 키로 열면 도가니 10, 가스켓 20 두 줄 | `GET /purchase/purchase-requests/PR-1042` | `tests/test_vdf.py` test_1 |
| 잔량 확인: 추천 견적 2건 전송 직후 발주 0건, V01 도가니 6개 발주 뒤 잔량 4 / 20 | handoff → award → 상세 재조회 | test_3 |
| 권한 확인: 인천 구매 계정은 열림, 다른 사업장·회사는 안 열림 | `C01/PT/lee`, `C02/IC/han`으로 조회 → 404 | test_2 |

## 워크북과 다른 점 (VDF)

VDF는 워크북과 달리, 벤핏이 자동으로 하는 구간에 ERP 직원 입력이 들어갑니다. 도담은 워크북과 맞습니다. **Ven:Fit 계약은 바꾸지 않고 이 차이만 기록하기로 했습니다** (2026-12-07). 2026-12-08부터 VDF도 견적 내용을 받을 수 있게 **선택 방식을 더했습니다**(기존 `offer_ids` 방식은 그대로).

| 워크북 단계 | VDF디스플레이 | 도담푸드 |
| --- | --- | --- |
| RFQ 발송 | ERP 직원이 견적요청서(여러 품목, 유형별 항목)를 만들고 공급사를 더하면 공급사별 발송 건이 생깁니다. 벤핏이 회사 메일 서비스로 초안·승인·발송합니다. 메일 본문은 견적요청서이고 PR 번호는 넣지 않습니다 | ERP 직원이 견적요청서를 만들어 직접 보내고 공급사별 [발송 처리]로 기록합니다. ERP에 메일 기능은 없습니다 (벤핏 쪽에서 처리) |
| 견적 접수·등록 | 벤핏이 견적 내용(`offers`)을 보내면 ERP가 회신 견적으로 등록함(2026-12-08). 직원이 등록한 회신 견적의 ID를 보내는 방식도 그대로 | 벤핏이 견적 내용을 직접 보냄. 담당자가 직접 받은 견적은 ERP [견적접수비교]에 따로 등록 |
| 시나리오 07 견적정보 전송 | 견적 내용 또는 ERP에 등록된 견적 ID를 순위대로 | 견적 내용을 순위대로 |
| 발주 | ERP 구매 담당자가 확정 (회신 견적으로, 또는 단가표로 바로) | ERP 구매 담당자가 발주 등록 (단가표, 또는 ERP에 등록한 견적 `quote`) |

## 아직 합의가 필요한 것

- (닫음, 2026-12-19) 도담도 수행계획서 v1.8대로 S/4HANA 참고라 견적 접수(`quote-inbox`)와 업체 선정(`quote-awards`)을 ERP 문서로 둡니다.
- 사용자 기반 ERP 호출의 ERP용 토큰(v1.8 OIDC SSO)은 mock에서 회사 키 + 사용자 헤더로 흉내 냅니다. 토큰 교환을 넣을지는 어댑터 작업 때 정합니다.
- 응답 항목 필수 규칙(위 "2026-12-07에 더한 선택 필드")은 가정입니다. 실제 고객사 정책이 다르면 두 회사의 `policy.py` 표만 바꾸면 됩니다.
- 2026-12-08에 더한 `external_id`·`interface_key`와 VDF `offers`, 그리고 같은 날 오후에 더한 `pack_uom_code`·`pack_qty_milli`, 도담 `use_yn`·`received`·`last_received_at`, `receipt_no`, `?external_id=`·`?interface_key=` 필터는 Ven:Fit 계약에 더하는 항목입니다. 수행계획서 v1.0 §5.4대로 계약 변경 Issue로 Ven:Fit 팀과 맞춰야 합니다.
- 도담(K-ERP형)의 포장단위·입수량과 사용여부(Y/N)는 국산 ERP 공개 문서로 확인하지 못한 가정입니다. 실제 고객사 ERP의 이름이 다르면 어댑터 대응만 바뀝니다.
- PR 승인 결재는 수행계획서 v1.0 §2.1에서 벤핏 범위 밖으로 정해졌습니다(닫음). mock 회사는 요청자 계정으로 등록만 받습니다.
