# VDF디스플레이 어댑터용 API

Ven:Fit 어댑터가 VDF디스플레이 ERP에 붙을 때 부르는 API 목록입니다. 2026-12-19 구조 변경 뒤 기준입니다.

> 이 변경은 **ERP를 실제 ERP(Odoo 18 구매 + OCA purchase_request) 구조로 고치기 위한 것**입니다.
> Ven:Fit 쪽 연동 설계는 바꾸지 않았습니다. 이렇게 생긴 ERP와 연동하는 것은 **Ven:Fit 어댑터의 책임**입니다.
> ERP는 Ven:Fit을 따로 알지 않고, 직원 한 명의 API 키로 들어온 외부 시스템을 그 직원으로 대합니다.

## 접속

| 항목 | 값 |
| --- | --- |
| 기본 주소 | `http://127.0.0.1:8101/api` (`run.py`, compose, kind 모두 같음) |
| 인증 | `X-Api-Key: <직원 API 키>` 헤더 하나. `X-Erp-User`는 보내도 무시하고 키 주인으로 들어갑니다 |
| 키 발급 | 직원이 직원용 화면(8100)이나 `POST /master/me/api-keys {name}`으로 만듭니다. 원문은 만들 때 한 번만 보입니다. 지우기 `DELETE /master/me/api-keys/{id}` |
| 시연 키 | `vdf-demo-<로그인>` (시연 데이터에 계정마다 하나씩 있음) |
| 권한 | 키 주인의 역할(requester · buyer · approver)과 회사·사업장 범위 그대로. 경로 허용 목록은 없습니다. `/internal/...`만 막힙니다 |
| 범위 밖 문서 | `404` (존재 여부도 숨김). 역할이 모자라면 `403` |

Odoo 외부 API(XML-RPC `execute_kw`)도 사용자별 API 키로 그 사용자 권한만큼 합니다. 같은 모양입니다.

### 어떤 키를 쓰나

| 하는 일 | 키 (시연) | 역할 |
| --- | --- | --- |
| 기준정보·이력 조회, RFQ 작성, 회신 입력, 비교·선택, 발주 확정 | `vdf-demo-park` (인천), `vdf-demo-P10031` (아산) | buyer |
| 구매요청 등록·승인 요청 (요청자 이름으로 남기려면) | `vdf-demo-kim` (인천), `vdf-demo-M12345` (아산) | requester |
| 승인 (어댑터가 하지 않는 것을 권장) | `vdf-demo-jung`(1단계) · `vdf-demo-choi`(2단계·발주 승인) | approver |

buyer 키로도 구매요청 등록은 됩니다. 이때 요청자는 그 구매 담당자로 기록됩니다.

## 상태 값

| 문서 | 필드 | 값 |
| --- | --- | --- |
| 구매요청 | `state.code` | `draft` 초안 → `to_approve` 승인 대기 → `approved` 승인 완료 → `done` 완료(품목이 모두 발주됨). `rejected` 반려 |
| 구매요청 승인 단계 | `reviews[].status` | `waiting` → `pending`(지금 차례) → `approved` / `rejected`. 1단계 요청 부서 팀장, 2단계 구매팀 |
| RFQ·발주 | `state` | `draft` RFQ → `sent` RFQ 보냄 → `to approve` 금액 기준 승인 대기 → `purchase` 발주 → `done` 잠김. `cancel` 취소 |

`to approve`에는 공백이 있습니다(Odoo와 같음). 쿼리에 쓸 때는 URL 인코딩하세요(`state=to%20approve`).

## 어댑터가 부르는 API

모두 `/api` 뒤 경로입니다. 표의 필수 열만 보내도 됩니다.

### 1. 조회

| 용도 | 경로 | 응답에서 볼 것 |
| --- | --- | --- |
| 연결·키 확인 | `GET /master/me` | `login`, `role`, `plant_code`, `dept_code` |
| 품목 검색 | `GET /master/items?q=` | `code`, `name`, `specification`, `uom_code`, `pack_uom_code`, `pack_qty_milli` |
| 거래처 | `GET /master/suppliers` | `code`, `name`, `active`(1/0), `contacts[]` |
| 단가표 | `GET /master/prices?item=&on=YYYY-MM-DD` | `supplier`, `unit_minor`, `minimum_qty_milli`, `lead_days`, 유효기간 |
| 구매 이력 | `GET /purchase/purchase-history?item=&supplier=` | `supplier`, `qty`, `unit_minor`, `delivery_on`, `confirmed_at` (발주·잠김만) |

### 2. 구매요청

| 용도 | 경로 | 비고 |
| --- | --- | --- |
| 등록 | `POST /purchase/purchase-requests` `{need_by, reason, lines:[{item_code, qty}], external_id}` | `draft`로 만들어집니다. 선택: `title`, `doc_type`(ZMNT·ZCON·ZCAP·ZDEV), `remark`, `attachments`, 품목별 `need_by`·`equipment`·`note`, 미등록 자재는 `item_name`·`specification`·`uom` |
| 승인 요청 | `POST /purchase/purchase-requests/{key}/request-approval` | `draft` → `to_approve`. 단계 승인 두 개가 생깁니다. 등록과 따로 부릅니다 |
| 재전송 확인 | `GET /purchase/purchase-requests?external_id=` | 같은 `external_id`로 다시 등록하면 `409`와 `error.request_key` |
| 목록·상세 | `GET /purchase/purchase-requests[?state=]`, `GET /purchase/purchase-requests/{key}` | `state`, `reviews[]`, `lines[].requested/ordered/remaining`, 상세는 `documents[]`(이 요청 품목이 든 RFQ·발주) |

### 3. RFQ (공급사별 문서와 대안 묶음)

Odoo처럼 **공급사마다 RFQ가 한 장**이고, 같은 요구로 보낸 RFQ들은 `alternative_group`(첫 장의 이름, 예 `P00073`)으로 묶입니다.

| 용도 | 경로 | 비고 |
| --- | --- | --- |
| 승인된 요청으로 바로 만들기 | `POST /purchase/purchase-requests/{key}/rfqs` `{suppliers:[{supplier:"V01"}, {supplier:"V02"}]}` | 요청 잔량 전 품목, 첫 공급사가 원본이고 나머지는 대안. 응답 `alternative_group`, `documents[]` |
| 직접 만들기 | `POST /purchase/purchase-orders` `{supplier, title, due_at, lines:[{request_key, request_line, qty}], alternatives:[{supplier}]}` | 여러 요청의 품목을 묶을 수 있습니다. 선택: `rfq_type`, 정책 항목 `attrs` 등. 응답 `created_alternatives[]` |
| 대안 더하기 | `POST /purchase/purchase-orders/{id}/alternatives` `{suppliers:[{supplier}]}` | 요구 내용을 복사한 새 RFQ |
| 목록 | `GET /purchase/purchase-orders?request_key=&alternative_group=&state=` | `state`는 쉼표로 여러 개 |
| 상세 | `GET /purchase/purchase-orders/{id}` | `lines[]`(요구 열 + 회신 열), `reply`, `total`, `alternatives[]`, `history[]` |
| 보냄 표시 | `POST /purchase/purchase-orders/{id}/sent` | 메일 서비스로 보내면 자동으로 `sent`가 됩니다 |

### 4. 공급사 회신 → 비교 → 선택

회신은 **그 RFQ의 행에 적습니다**(별도 견적 문서 없음).

| 용도 | 경로 | 비고 |
| --- | --- | --- |
| 회신 적기 | `PUT /purchase/purchase-orders/{id}` `{partner_ref, valid_till, lines:[{line_no, qty, unit_minor, delivery_on}]}` | `lines`에 없는 행은 공급 불가(수량 0, 단가 없음). 다시 보내면 덮어쓰고 변경 기록이 남습니다. 선택: `tax_bp`, `tax_included`, `shipping_minor`, `payment_terms`, `meets`·`exceptions`, 대체품 `is_substitute`·`offered_product`, 정책 응답 `attrs` |
| 비교 | `GET /purchase/purchase-orders/{id}/compare` | 같은 묶음 RFQ들의 행을 구매요청 품목(`request_line`)별로 모아 단가 싼 순서 |
| 품목 선택 | `POST /purchase/purchase-orders/{id}/lines/{line_no}/choose` | 이 행을 고르면 같은 묶음 다른 RFQ의 같은 품목 행은 수량 0 |

### 5. 발주 확정 (Ven:Fit이 할지는 팀이 정할 일)

| 용도 | 경로 | 비고 |
| --- | --- | --- |
| 확정 | `POST /purchase/purchase-orders/{id}/confirm` `{alternatives: "cancel" \| "keep", lines:[{line_no, qty, item_code}]}` | 수량이 있는 행으로 발주. 회신 단가가 없는 행은 단가표 단가. 열린 대안이 있으면 `alternatives` 필수(없으면 `409`와 `error.alternatives`). 미등록 자재 행은 `item_code` 필요 |
| 결과 | 응답 `state` | 세금 포함 합계가 회사 기준(기본 5,000,000원) 이상이면 `to approve`, 아니면 `purchase` |
| 발주 승인 | `POST /purchase/purchase-orders/{id}/approve` | 구매팀 승인자 키만. 어댑터는 보통 부르지 않습니다 |
| 취소 | `POST /purchase/purchase-orders/{id}/cancel` `{reason}` | `done`(잠김)은 먼저 `unlock` |

### 6. 메일 (선택)

| 용도 | 경로 |
| --- | --- |
| RFQ 메일 초안·승인·발송 | `POST /mail/documents {order_id}` → `POST /mail/documents/{id}/approve {approval_key, revision}` → `POST .../dispatch {outcome}` |
| 발주서 메일 | `template: "PO"` (상태 `purchase`·`done`만) |

## 권장 흐름

```
1. POST /purchase/purchase-requests            (requester 키, external_id 포함)  → draft
2. POST /purchase/purchase-requests/{key}/request-approval                    → to_approve
   … 직원이 ERP에서 1단계·2단계 승인 …  GET 으로 state == approved 확인
3. POST /purchase/purchase-requests/{key}/rfqs  (buyer 키, Ven:Fit이 고른 공급사들)
4. 공급사 회신이 오면  PUT /purchase/purchase-orders/{id}   (공급사마다)
5. GET  /purchase/purchase-orders/{id}/compare
6. Ven:Fit 추천에 따라  POST .../lines/{n}/choose   (품목별)
7. 발주 확정은 직원이 ERP에서 하거나, 팀이 정하면 POST .../confirm
8. GET /purchase/purchase-requests/{key}   → documents[].state, lines[].remaining 으로 결과 확인
```

## 예전 경로와 바뀐 것 (어댑터 수정 목록)

| 예전 | 지금 |
| --- | --- |
| `X-Api-Key: vdf-demo-key` + `X-Erp-User` | 직원별 `X-Api-Key` 하나 |
| 경로 허용 목록(`VENFIT_ROUTES`) | 없음. 키 주인 역할로 판단 |
| `status.code` `10`·`20`·`30` | `state.code` `draft`·`to_approve`·`approved`·`done`·`rejected` |
| 등록하면 바로 `10 등록` | 등록은 `draft`, 이어서 `request-approval` |
| `approvals[]` | `reviews[]` |
| `POST .../review`, `.../approve` (구매요청) | `POST .../validate`, `.../reject`, `.../reset` |
| `POST /purchase/rfqs`, `/rfqs/{id}/suppliers`, `GET /rfqs` | `POST /purchase/purchase-orders`, `.../alternatives`, `GET /purchase/purchase-orders?alternative_group=` |
| 상세의 `rfqs[]` | 상세의 `documents[]`(`alternative_group` 포함) |
| `POST /purchase-orders/{id}/offers`, `GET /purchase-requests/{key}/offers` | `PUT /purchase-orders/{id}`, `GET /purchase-orders/{id}/compare` |
| `POST /purchase/quote-handoffs` (추천 견적 수신) | 없음. 회신 적기 + `choose`로 같은 결과를 ERP 문서에 남깁니다 |
| `POST /purchase-orders/{id}/award {offer_id}` | `POST /purchase-orders/{id}/confirm` |
| 이력 `awarded_at` | `confirmed_at` |
| 문서 이름 `RFQ-20261207-001-V14` | `P00001`, 묶음은 `alternative_group` |

지금 `venfit_mockup/server/vdf.ts`에서 고칠 곳: 키 헤더(직원별 키, `X-Erp-User` 빼기), `ErpPr.status` → `state`, `handoff`(삭제된 경로) 대체, 이력 `awarded_at` → `confirmed_at`.

## 실제 Odoo로 옮길 때

| 여기 | Odoo 18 (XML-RPC `execute_kw`) |
| --- | --- |
| 구매요청 | `purchase.request` (OCA), 승인은 `purchase_request_tier_validation`의 `tier.review` |
| RFQ·발주 | `purchase.order` (`state` 값 같음), 행은 `purchase.order.line` |
| 대안 묶음 | `purchase.order.group` (`alternative_po_ids`) |
| 바로 만들기 | OCA `purchase.request.line.make.purchase.order` 마법사 |
| 회신 적기 | `purchase.order.line` `write` (`product_qty`, `price_unit`, `date_planned`) |
| 품목 선택 | `purchase.order.line` `action_choose` |
| 확정 | `purchase.order` `button_confirm`, 승인 `button_approve`, 잠금 `button_done` |

## 오류 형식

`{"error": {"message": "..."}}`에 경우에 따라 `request_key`, `alternatives`, `missing`, `remaining` 같은 필드가 더 붙습니다. `400` 입력 오류, `401` 키 없음·틀림, `403` 역할 부족, `404` 없음·범위 밖, `409` 상태나 잔량이 맞지 않음, `413` 첨부 4MB 초과.
