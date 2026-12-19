# 나루결 ERP 어댑터용 API

Ven:Fit 어댑터가 나루결 ERP에 붙을 때 부르는 API 목록입니다. 2026-12-19 구조 변경 뒤 기준입니다.

> 이 변경은 **ERP를 실제 ERP(ERPNext v15 구매 모듈) 구조로 고치기 위한 것**입니다.
> Ven:Fit 쪽 연동 설계는 바꾸지 않았습니다. 이렇게 생긴 ERP와 연동하는 것은 **Ven:Fit 어댑터의 책임**입니다.
> ERP는 Ven:Fit을 따로 알지 않고, 직원 한 명의 API 키로 들어온 외부 시스템을 그 직원으로 대합니다.

## 접속

| 항목 | 값 |
| --- | --- |
| 기본 주소 | `http://127.0.0.1:8768/api` (`--port`로 바꾼 경우 그 포트) |
| 인증 | `Authorization: token <api_key>:<api_secret>` 헤더 하나 (Frappe와 같음) |
| 시연 키 | `nrg-<로그인>` / `narugyeol-demo-<로그인>` (계정마다 하나씩) |
| 권한 | 키 주인의 역할(requester · buyer · approver)과 회사·사업장 범위 그대로 |
| 응답 모양 | 목록·문서는 `{"data": ...}`, 메서드는 `{"message": ...}` (Frappe와 같음). 실패는 `{"error": "..."}` |
| 오류 코드 | `401` 키 오류 · `403` 역할 부족 · `404` 범위 밖이거나 없음 · `405` GET/POST 혼동 · `409` 상태가 맞지 않음 · `400` 입력 오류 |
| 접속 주소 | 서버는 `127.0.0.1`, `localhost`의 Host 헤더만 받습니다 |

### 어떤 키를 쓰나

| 하는 일 | 키 (시연) | 역할 |
| --- | --- | --- |
| 조회, RFQ 작성, 견적 입력·수정본, 발주 | `nrg-park` | buyer |
| 구매요청 작성·검토 요청 (요청자 이름으로 남기려면) | `nrg-kim` | requester |
| 승인 (어댑터가 하지 않는 것을 권장) | `nrg-choi` | approver |

```powershell
$h = @{ Authorization = "token nrg-park:narugyeol-demo-park" }
Invoke-RestMethod "http://127.0.0.1:8768/api/method/frappe.auth.get_logged_user" -Headers $h   # {"message":"park"}
```

## 상태 값

| 문서 | 필드 | 값 |
| --- | --- | --- |
| 모든 전표 | `docstatus` | `0` 임시저장 · `1` 제출 · `2` 취소 |
| 구매요청 | `workflow_state` | `Draft` → `Pending Review` → `Reviewed` → `Approved`. `Rejected`, `Cancelled` |
| 구매요청 | `status` | `Draft`(docstatus 0) · `Pending` · `Partially Ordered` · `Ordered` · `Stopped` · `Cancelled` |
| 구매요청 | `per_ordered` | 발주된 수량 비율(0~100) |
| 견적요청 공급사 | `suppliers[].quote_status` | `Pending` · `Received`(그 공급사의 제출된 견적이 있음) |
| 공급사 견적 | `amended_from`, `amended_to` | 취소된 원본과 수정본 번호 |
| 발주서 | `status` | `Draft` · `To Receive and Bill` · `On Hold` · `Closed` · `Cancelled` |

**발주에 쓸 수 있는 구매요청**은 `docstatus=1`이고 `status`가 `Pending` 또는 `Partially Ordered`인 것입니다.

## 숫자와 행 번호

- 수량은 1/1,000 단위 정수입니다. `qty_milli: 10000`은 10개입니다. 개(EA) 품목은 1000의 배수만 받습니다.
- 금액은 통화 최소 단위 정수입니다. `unit_minor: 120000`, `currency: "KRW"`는 120,000원입니다. 세율은 bp(`tax_bp: 1000`은 10%)입니다.
- 행은 `idx`로 가리킵니다. 출처 행 참조(`material_request_item`, `request_for_quotation_item`, `supplier_quotation_item`)는 그 문서 행의 `idx`입니다.
- `creation`, `modified`는 UTC입니다.

## 어댑터가 부르는 API

모두 `/api` 뒤 경로입니다. 쿼리의 `fields`, `filters`는 JSON 문자열입니다(URL 인코딩).

### 1. 조회

| 용도 | 경로 | 비고 |
| --- | --- | --- |
| 키 확인 | `GET /method/frappe.auth.get_logged_user` | `{"message":"park"}` |
| 품목 | `GET /resource/Item?fields=["name","item_name","specification","stock_uom"]&limit_page_length=0` | `limit_page_length=0`은 최대 500건 |
| 거래처 | `GET /resource/Supplier?fields=["name","supplier_name","enabled"]` | |
| 발주할 구매요청 | `GET /resource/Material Request?fields=["name","status","schedule_date","modified"]&filters=[["docstatus","=",1],["status","in",["Pending","Partially Ordered"]]]` | |
| 구매요청 상세 | `GET /resource/Material Request/{name}` | `items[]`에 `qty_milli`, `ordered_milli`, `remaining_milli` |
| 바뀐 문서만 | `filters=[["modified",">","2026-12-19 05:00:00"]]` | 문서마다 같은 방법으로 폴링 |
| 요청에 걸린 전표 | `GET /resource/Purchase Order?filters=[["Purchase Order Item","material_request","=","MR-DEMO-006"]]` | 하위 표 필터. RFQ는 `Request for Quotation Item`, 견적은 `Supplier Quotation Item` |

목록 공통 쿼리: `fields`(기본 `["name"]`, 전체는 `["*"]`), `filters`(`[[필드, 연산자, 값]]` 또는 `{필드: 값}`), `or_filters`, `order_by`(기본 `modified desc`), `limit_start`, `limit_page_length`(기본 20, 최대 500). 연산자는 `=`, `!=`, `>`, `<`, `>=`, `<=`, `like`, `in`, `not in`, `is`(`set`/`not set`)입니다.

### 2. 구매요청 (요청자 키)

| 용도 | 경로 | 비고 |
| --- | --- | --- |
| 작성 | `POST /resource/Material Request` `{transaction_date, schedule_date, reason, items:[{item_code, qty_milli}]}` | `Draft`로 만들어집니다. 선택: `material_request_type`(기본 `Purchase`), 품목별 `schedule_date` |
| 수정 | `PUT /resource/Material Request/{name}` `{reason, items, ...}` | 지금 상태에서 그 역할이 고칠 수 있을 때만 |
| 할 수 있는 액션 | `GET /method/frappe.model.workflow.get_transitions?doc={"doctype":"Material Request","name":"..."}` | `[{"action":"Review","next_state":"Reviewed"}, ...]` |
| 상태 옮기기 | `POST /method/frappe.model.workflow.apply_workflow` `{doc:{doctype:"Material Request", name}, action:"Submit for Review"}` | `docstatus`를 직접 바꾸면 `409`. 워크플로로만 제출합니다 |
| 중지·다시 열기 | `POST /method/erpnext.stock.doctype.material_request.material_request.update_status` `{name, status:"Stopped"\|"Submitted"}` | buyer·approver |

### 3. 견적요청 (buyer 키)

| 용도 | 경로 | 비고 |
| --- | --- | --- |
| 초안 받기 | `GET /method/erpnext.stock.doctype.material_request.material_request.make_request_for_quotation?source_name={구매요청}` | 저장하지 않은 RFQ 모양을 돌려줍니다. `suppliers`를 채워 아래로 보냅니다 |
| 만들기 | `POST /resource/Request for Quotation` `{suppliers:[{supplier, contact}], items:[{material_request, material_request_item, qty_milli?}], message_for_supplier?, docstatus?}` | 여러 구매요청의 행을 한 RFQ에 넣을 수 있습니다. `qty_milli`를 빼면 요청 잔량 |
| 제출·취소 | `PUT /resource/Request for Quotation/{name}` `{"docstatus":1}` / `{"docstatus":2}` | 제출된 견적이 붙어 있으면 취소 `409` |
| 상세 | `GET /resource/Request for Quotation/{name}` | `items[]`, `suppliers[].quote_status`, `material_requests[]` |

### 4. 공급사 견적 (buyer 키)

| 용도 | 경로 | 비고 |
| --- | --- | --- |
| 입력 | `POST /resource/Supplier Quotation` `{supplier, external_number, valid_till, attachment_id 또는 attachment, items:[{request_for_quotation, request_for_quotation_item, qty_milli, unit_minor, tax_bp, delivery_on}], docstatus:1}` | 공급사는 그 RFQ의 대상이어야 합니다. `attachment`는 `{filename, mime_type, content_base64}` |
| 비교용 목록 | `GET /resource/Supplier Quotation?fields=["name","supplier","valid_till","docstatus"]&filters=[["docstatus","=",1],["Supplier Quotation Item","request_for_quotation","=","{RFQ}"]]` | 상세에서 `items[]`의 단가·납기 비교 |
| 취소 | `PUT /resource/Supplier Quotation/{name}` `{"docstatus":2}` | 제출된 발주가 붙어 있으면 `409` |
| 수정본(Amend) | 취소한 뒤 `POST /resource/Supplier Quotation` `{..., amended_from:"{원본}"}` | 이름은 `원본-1`, 그다음 `원본-2`. 원본은 취소 상태여야 합니다 |

### 5. 발주 (buyer 키)

| 용도 | 경로 | 비고 |
| --- | --- | --- |
| 초안 받기 | `GET /method/erpnext.buying.doctype.supplier_quotation.supplier_quotation.make_purchase_order?source_name={견적}` | 견적 잔량과 요청 잔량 중 작은 값으로 채운 발주 모양 |
| 확정 | `POST /resource/Purchase Order` `{supplier?, items:[{supplier_quotation, supplier_quotation_item, qty_milli}], docstatus:1}` | 단가·세율·납기는 견적에서 가져옵니다. 한 발주서에는 같은 공급사 견적만. 잔량 초과·만료 견적은 `409` |
| 취소 | `PUT /resource/Purchase Order/{name}` `{"docstatus":2}` | 구매요청 잔량과 `status`가 되돌아갑니다 |
| 보류·종료·재개 | `POST /method/erpnext.buying.doctype.purchase_order.purchase_order.update_status` `{name, status:"On Hold"\|"Closed"\|"To Receive and Bill"}` | |

## 시연 흐름 예시

```http
POST /api/method/frappe.model.workflow.apply_workflow        (nrg-park)
{"doc":{"doctype":"Material Request","name":"MR-1042"},"action":"Review"}

POST /api/method/frappe.model.workflow.apply_workflow        (nrg-choi)
{"doc":{"doctype":"Material Request","name":"MR-1042"},"action":"Approve"}

POST /api/resource/Request for Quotation                     (nrg-park)
{"docstatus":1,"suppliers":[{"supplier":"V01","contact":"SALES"},{"supplier":"V02","contact":"SALES"}],
 "items":[{"material_request":"MR-1042","material_request_item":1},{"material_request":"MR-1042","material_request_item":2}]}

POST /api/resource/Supplier Quotation
{"docstatus":1,"supplier":"V01","external_number":"EXT-031","valid_till":"2026-12-31","attachment_id":"V01-OFFER",
 "items":[{"request_for_quotation":"<RFQ>","request_for_quotation_item":1,"qty_milli":10000,"unit_minor":120000,"tax_bp":1000,"delivery_on":"2026-12-24"},
          {"request_for_quotation":"<RFQ>","request_for_quotation_item":2,"qty_milli":20000,"unit_minor":4000,"tax_bp":1000,"delivery_on":"2026-12-24"}]}

POST /api/resource/Purchase Order
{"docstatus":1,"items":[{"supplier_quotation":"<견적>","supplier_quotation_item":1,"qty_milli":6000}]}
```

발주 뒤 `GET /api/resource/Material Request/MR-1042`에서 밸브 `remaining_milli` 4000, 가스켓 20000, `status` `Partially Ordered`를 확인합니다. 발주 합계는 792,000원입니다.

## 이전 Ven:Fit 전용 조회 API와 달라진 점

이전에는 ERP 안에 `GET /api/venfit/v1/purchase-requests`(Bearer 토큰, 읽기 전용)와 추천 견적 전송(`quote_handoff`)이 있었습니다. 실제 ERP에는 특정 고객사 전용 경로가 없으므로 둘 다 뺐습니다. 어댑터에서 옮길 곳은 아래와 같습니다.

| 이전 | 지금 |
| --- | --- |
| `Authorization: Bearer <VENFIT_ERP_TOKEN>` | `Authorization: token <api_key>:<api_secret>` (직원별) |
| 목록 `requests[]`, `nextOffset` | `GET /resource/Material Request` + `limit_start`/`limit_page_length` |
| 상세의 `lines[]`, `rfqs[]`, `orders[]` 한 번에 | 구매요청 상세 + 하위 표 필터로 RFQ·견적·발주 목록 |
| `status`: submitted / reviewed / approved / cancelled | `workflow_state` + `docstatus` + `status` |
| `requestLineId`, `quoteLineId` | `material_request_item`, `supplier_quotation_item` (행 `idx`) |
| 추천 견적 전송(`handoffs[]`) | 없음. 선택 결과는 Ven:Fit이 보관하고, ERP에는 발주서로 반영 |
| `externalKey` | 어댑터가 `설치 ID/회사/사업장/name`으로 만듭니다 |
