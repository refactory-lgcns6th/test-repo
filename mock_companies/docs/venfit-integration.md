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
| 요청 상태 | `status.code` 10 등록 → 20 1차 승인(팀장) → 30 2차 승인(구매팀). 코드는 그대로이고 이름만 바뀌었습니다(2026-12-07) | `approval_state` draft → submitted → approved / rejected, 종결은 `closed` 따로 |

**외부 API는 아래 대응표의 경로만 엽니다.** 그 밖의 경로(1차·2차 승인, 견적요청서(`/rfqs`)·작성 정책(`/rfq-policy`)·첨부 내려받기(`/attachments`), 회신 견적 등록, 발주 확정·취소, 발주 등록, 입고 등)는 Ven:Fit 외부 API에서 `404`입니다. 그런 업무는 회사 직원이 직원용 진입점(가람 8100, 도담 8200)으로 합니다. 허용 목록은 `garam/gateway/app.py`, `dodam/gateway/app.py`의 `VENFIT_ROUTES`에 있습니다.

가람 메일은 견적요청(RFQ) 메일만 만들 수 있습니다. 발주서 메일은 ERP 구매 담당자가 보내는 것이라 외부 API에서 만들기(`POST /mail/documents`에 `template: "PO"`), 승인, 발송 모두 `403`입니다. 이 경로의 기존 호출(`template` 없이 `order_id`만)은 그대로 RFQ 메일입니다.

## 수행계획서 v1.0 시나리오와 대응

| 벤핏이 하는 일 | 가람디스플레이 | 도담푸드 |
| --- | --- | --- |
| 품목 규격 조회 | `GET /master/items?q=` | `GET /master/sites/IC/items` |
| 담당자 권한 확인 | `GET /master/me` (role) | `GET /master/sites/IC/me` (permissions) |
| 기존 거래처 목록 | `GET /master/suppliers` | `GET /master/sites/IC/vendors` |
| 단가 | `GET /master/prices?item=&on=` (거래처별 유효기간 단가) | `GET /master/sites/IC/prices?item=&on=` (공통·거래처 단가 이력) |
| 구매 이력·직전 단가 | `GET /purchase/purchase-history?item=` | `GET /purchase/sites/IC/purchase-history?item=` |
| **시나리오 02 PR 등록** (FR-02, 쓰기 ①) | `POST /purchase/purchase-requests` 요청자 계정으로. 요청 키 `external_id` | `POST /purchase/sites/IC/approval-requests` 요청자 사번으로 (`submit: true`면 상신까지). 요청 키 `interface_key` |
| 요청 목록·상세, 품목별 잔량 | `GET /purchase/purchase-requests[/{key}]` → `lines[].requested/ordered/remaining` | `GET /purchase/sites/IC/approval-requests[/{no}]` → `lines[].requested/ordered/remaining` |
| 견적요청 메일 | 회사 메일 서비스 사용 가능: `POST /mail/documents` → `GET /mail/documents/{id}` → `approve` → `dispatch` (초안 수정 `PUT`은 직원용에서만) | 회사 ERP에 메일 기능 없음 (벤핏 쪽에서 처리) |
| 추천 견적에 넣을 견적 ID | `GET /purchase/purchase-requests/{key}/offers` (회신 견적 비교, `offer_ids`로 보낼 때만) | (견적 내용 자체를 보내므로 필요 없음) |
| **시나리오 07 견적정보 전송** (FR-15, 쓰기 ②) | `POST /purchase/quote-handoffs`: 견적 내용(`offers`) 또는 ERP에 등록된 견적 ID(`offer_ids`) 중 하나를 순위대로 | `POST /purchase/sites/IC/quote-inbox` (견적 내용 자체를 순위대로) |
| 발주 결과 조회 | `GET /purchase/purchase-requests/{key}`의 `documents[].state == purchase` | `GET /purchase/sites/IC/purchase-orders?request_no=` |
| PR 상신 | (등록 즉시 `10 등록`) | `POST /purchase/sites/IC/approval-requests/{no}/submit` |
| 보낸 추천 견적 조회 | `GET /purchase/quote-handoffs` | `GET /purchase/sites/IC/quote-inbox` |

두 회사 모두 추천 견적을 받아도 **발주는 만들지 않습니다.** 발주는 각 회사 ERP에서 구매 담당자가 확정합니다.

## 2026-12-07에 더한 선택 필드

두 회사의 구매요청과 견적요청이 Ven:Fit 가상 고객사의 **구매요청서 양식과 견적요청서(RFQ) 작성 정책**을 따르게 바뀌었습니다. 경로, 기존 필드, 요청 키(`PR-1042`, `QP…`)는 그대로입니다. 아래 필드는 모두 **선택**이라 보내지 않아도 예전처럼 동작합니다.

| 어디 | 가람디스플레이 | 도담푸드 |
| --- | --- | --- |
| PR 등록 요청 | `title`, `doc_type`(ZMNT·ZCON·ZCAP·ZDEV, 없으면 ZMNT), `remark`, `attachments:[{filename, mime_type, content_base64}]`(파일 하나 4MB), `lines[].need_by·equipment·note` | 같은 이름. `doc_type`이 없으면 ZCON |
| 미등록 자재 | `item_code` 대신 `item_name`, `specification`, `uom` | `item_code` 대신 `item_name`, `spec`, `uom_code` |
| PR 응답 | `title`(없으면 `reason`), `doc_type:{code,label}`, `dept`, `purchasing_dept`, `remark`, `lines[].need_by·equipment·note`. 상세는 `rfqs`, `attachments`(내용 없이 목록), `approvals`(1차·2차 승인 이력) | `title`, `doc_type`, `dept`, `purchasing_org`, `remark`, `lines[].uom_code·need_by·equipment·note`. 상세는 `rfqs`, `attachments`, `history`(작성·상신·승인·반려·종결·자재지정) |
| 회신 견적 비교·추천 견적 | `offers[]`에 **그 PR의 품목만** 담습니다. 한 견적요청서가 여러 PR을 묶을 수 있어서입니다. 그 PR 품목이 하나도 없는 견적은 빠집니다. 새 필드는 `request_keys`, `rfq`, `rfq_type`, `currency`, `payment_terms`, `shipping_minor`, `tax_included`, `meets`, `exceptions`, `attrs`, `lines[].is_substitute·offered_product·maker·model_no·moq_milli·note·attrs`, `total.charges_minor`(배송비 + 설치비 같은 유형별 비용) | (해당 없음) |
| 발주 조회 | (그대로) | `lines[].price_basis`에 `quote`(ERP에서 받은 견적 단가)가 더해지고, 그때 `lines[].quote:{response_id, line, rfq_no}`가 붙습니다 |

어댑터가 알아야 할 것:

- **`lines[].item_code`가 `null`일 수 있습니다.** 직원이 미등록 자재로 등록한 PR입니다. 자재코드는 발주할 때 ERP가 정합니다(도담은 그때 품의 품목에도 적고 이력에 `자재지정`을 남깁니다). 도담 추천 견적 접수함의 `item_code`도 같은 이유로 `null`일 수 있습니다.
- 가람 `total.gross_minor`는 예전처럼 공급가 + 세액이고 배송비·부대비용은 넣지 않습니다. 따로 `charges_minor`를 보세요.
- 공급사가 세금 포함 단가로 답하면(`tax_included: true`) ERP가 세금 별도 단가로 바꿔 저장합니다. `unit_minor`·`unit_price_minor`는 늘 세금 별도입니다.
- 공급사 응답 항목 중 무엇이 필수인지는 정책에 "유형과 구매 조건에 따라 지정"으로만 있어 **가정으로 정했습니다**(`garam/purchase/policy.py`, `dodam/purchase/policy.py`, 같은 표):
  - 필수: 단가계약의 수량별 단가·계약 기간·가격 조정 조건·정기 공급 물량, 설비·자산의 성능 충족 여부·보증 기간, 주문제작의 양산 소요 기간·제작 가능 여부
  - 해당 시 필수: 설치비·시운전 비용(RFQ에 설치 요구가 있을 때), 금형비·치공구비·샘플비(그 요구가 있을 때)

## 2026-12-08에 더한 것: 요청 키, 가람 견적 내용 수신

수행계획서 v1.0의 "요청 키로 중복 방지"(FR-02)와 "견적정보 수신"(FR-15)에 맞췄습니다. 모두 **선택**이라 기존 호출은 그대로 동작합니다. 스키마가 바뀌어서 이미 만든 DB는 `python -B run.py --reset`으로 다시 만들어야 합니다.

| 어디 | 가람디스플레이 | 도담푸드 |
| --- | --- | --- |
| PR 등록 요청 키 | `external_id` (문자열). 회사 안에서 하나 | `interface_key` (문자열). 회사 안에서 하나 |
| 같은 키로 다시 등록 | 새로 만들지 않고 `409`, `error.request_key`에 처음 PR 번호 | 새로 만들지 않고 `409`, `error.site`·`error.request_no`에 처음 품의 |
| 추천 견적 전송 | `offers` 또는 `offer_ids` 중 **하나만** (둘 다 보내거나 둘 다 없으면 `400`) | (그대로) |

가람 `offers[]` 한 건은 회신 견적 등록과 같은 이름을 쓰고, 공급사와 PR 줄 번호를 더합니다. 배열 순서가 순위입니다.

```json
{"request_key": "PR-1042", "approval_key": "vf-77", "selection_reason": "V02 단가 우위",
 "offers": [{"supplier": "V02", "contact": "S1", "external_number": "Q-031", "valid_till": "2026-12-31", "currency": "KRW",
             "lines": [{"request_line": 1, "offered_qty": 10, "unit_minor": 115000, "tax_bp": 1000, "delivery_on": "2026-12-16"}]}]}
```

- ERP는 받은 내용으로 견적요청서(`Ven:Fit 추천 견적 PR-…`, 일반 물품) 하나, 공급사별 발송 건(`sent`), 회신 견적을 만들고 응답은 `offer_ids` 방식과 같은 모양으로 돌려줍니다. 직원은 [견적 비교]에서 그 견적으로 바로 발주합니다. 발주는 여전히 만들지 않습니다.
- `supplier`는 ERP 기준정보에 있는 거래처 코드여야 합니다(없으면 `400`). `contact`가 없으면 `S1`입니다. `request_line`은 그 PR의 줄 번호이고 잔량이 남아 있어야 합니다.
- 같은 `approval_key`로 다시 보낼 때는 내용을 그대로 보내야 합니다. 내용을 바꿨다면 새 `approval_key`로 보냅니다(견적요청서가 하나 더 생깁니다).

## 재시도 규칙

- PR 등록은 `external_id`(가람) / `interface_key`(도담)로 한 번만 만들어집니다. 등록 응답을 못 받았으면 같은 키로 다시 보내고, `409`면 `error`에 든 처음 번호로 이어 가면 됩니다(v1.0 E.6 "기존 참조값으로 먼저 조회"). 키 없이 보내면 예전처럼 보낼 때마다 새로 만듭니다.
- 추천 견적 전송은 `approval_key`(가람) / `handoff_key`(도담)로 한 번만 처리됩니다. 같은 키로 같은 내용을 다시 보내면 `200`과 `replay: true`, 다른 내용(요청·품의, 사업장, 견적 순서·단가·수량 등 본문 어느 것이든)이면 `409`입니다. 응답을 못 받았을 때는 같은 키로 다시 보내면 됩니다.
- 가람 메일 발송 승인도 `approval_key`와 검토한 `revision`을 같이 보냅니다. 초안이 그 사이 바뀌었으면 `409`입니다.

## 실제 ERP 근거

mock 회사의 연계 동작은 실제 ERP가 하는 방식을 따랐습니다(2026-12-08 조사).

| 동작 | 실제 ERP | mock |
| --- | --- | --- |
| 생성 요청 재시도 | SAP SOAP 서비스는 MessageHeader UUID가 같은 요청을 한 번만 처리하고, OData는 OASIS Repeatable Requests(`Repeatability-Request-ID`)를 씁니다. Odoo는 External ID(`ir.model.data`)나 고유 참조 칸으로 먼저 찾고, 국산 ERP는 인터페이스 테이블의 연계 키와 처리 상태로 다시 처리하지 않습니다 | 가람(Odoo형) `external_id`, 도담(K-ERP형) `interface_key`. 고유 제약 + 같은 키면 `409`와 처음 번호 |
| 외부 소싱 결과 받기 | SAP Ariba ↔ S/4HANA는 공급사 견적을 S/4HANA에 Supplier Quotation으로 만들고 낙찰은 발주·계약으로 돌아옵니다. Fairmarkit은 S/4HANA PR을 가져가 RFQ를 돌린 뒤 낙찰 결과를 PR에 다시 씁니다. Odoo는 견적을 RFQ(draft 발주 문서)의 단가로 둡니다 | 가람은 받은 견적 내용을 견적요청서·발송 건·회신 견적으로 기록. 도담은 접수함(그대로) |
| 같은 키·다른 내용 | IETF Idempotency-Key 초안은 `422`, OASIS는 `400`(선택), Stripe는 `idempotency_error`로 거절합니다 | 기존 계약대로 `409` |

출처: [OASIS Repeatable Requests 1.0](https://docs.oasis-open.org/odata/repeatable-requests/v1.0/repeatable-requests-v1.0.html), [IETF Idempotency-Key 초안](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/), [SAP Help: 멱등 서비스](https://help.sap.com/saphelp_tm93/helpdata/en/ed/8ccb8d3c62430681a66dbc6511a15a/content.htm), [SAP Learning: Ariba 견적·낙찰 연동](https://learning.sap.com/courses/sap-ariba-integration-features-and-functions/analyzing-request-for-quotation-rfq-and-quote-message-configurations), [Fairmarkit S/4HANA PR 연동](https://docs.fairmarkit.com/buyers/integrations/sap-s-4hana-integration/purchase-requisition-sync), [Odoo 18 RFQ](https://www.odoo.com/documentation/18.0/ko/applications/inventory_and_mrp/purchase/manage_deals/rfq.html), [Stripe Idempotent requests](https://docs.stripe.com/api/idempotent_requests), Pat Helland, "Idempotence Is Not a Medical Condition", ACM Queue 10(4), 2012.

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

가람은 워크북과 달리, 벤핏이 자동으로 하는 구간에 ERP 직원 입력이 들어갑니다. 도담은 워크북과 맞습니다. **Ven:Fit 계약은 바꾸지 않고 이 차이만 기록하기로 했습니다** (2026-12-07). 2026-12-08부터 가람도 견적 내용을 받을 수 있게 **선택 방식을 더했습니다**(기존 `offer_ids` 방식은 그대로).

| 워크북 단계 | 가람디스플레이 | 도담푸드 |
| --- | --- | --- |
| RFQ 발송 | ERP 직원이 견적요청서(여러 품목, 유형별 항목)를 만들고 공급사를 더하면 공급사별 발송 건이 생깁니다. 벤핏이 회사 메일 서비스로 초안·승인·발송합니다. 메일 본문은 견적요청서이고 PR 번호는 넣지 않습니다 | ERP 직원이 견적요청서를 만들어 직접 보내고 공급사별 [발송 처리]로 기록합니다. ERP에 메일 기능은 없습니다 (벤핏 쪽에서 처리) |
| 견적 접수·등록 | 벤핏이 견적 내용(`offers`)을 보내면 ERP가 회신 견적으로 등록함(2026-12-08). 직원이 등록한 회신 견적의 ID를 보내는 방식도 그대로 | 벤핏이 견적 내용을 직접 보냄. 담당자가 직접 받은 견적은 ERP [견적접수비교]에 따로 등록 |
| 시나리오 07 견적정보 전송 | 견적 내용 또는 ERP에 등록된 견적 ID를 순위대로 | 견적 내용을 순위대로 |
| 발주 | ERP 구매 담당자가 확정 (회신 견적으로, 또는 단가표로 바로) | ERP 구매 담당자가 발주 등록 (단가표, 또는 ERP에 등록한 견적 `quote`) |

## 아직 합의가 필요한 것

- 도담의 `quote_inbox`는 K-ERP 참고 모델에 없던 테이블입니다. 실제 K-ERP류 ERP에 견적 수신 기능이 없다면, 벤핏이 추천 견적을 어디로 넘길지(별도 수신함 / 발주 초안의 단가 근거 / 첨부 문서)는 팀에서 정해야 합니다.
- 응답 항목 필수 규칙(위 "2026-12-07에 더한 선택 필드")은 가정입니다. 실제 고객사 정책이 다르면 두 회사의 `policy.py` 표만 바꾸면 됩니다.
- 2026-12-08에 더한 `external_id`·`interface_key`와 가람 `offers`는 Ven:Fit 계약에 더하는 선택 필드입니다. 수행계획서 v1.0 §5.4대로 계약 변경 Issue로 Ven:Fit 팀과 맞춰야 합니다.
- PR 승인 결재는 수행계획서 v1.0 §2.1에서 벤핏 범위 밖으로 정해졌습니다(닫음). mock 회사는 요청자 계정으로 등록만 받습니다.
