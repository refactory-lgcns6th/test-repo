# 나루결 ERP (ERP_second)

나루결은 **ERPNext v15 구매(Buying) 모듈**을 원형으로 삼은 모놀리스 구매 ERP입니다. 시연용이지만 문서 구조, 상태, 승인 방식, 외부 연동 API를 ERPNext와 같은 모양으로 맞췄습니다.

> 이 구조 변경은 ERP를 실제 ERP처럼 고치기 위한 것입니다. Ven:Fit 쪽 연동 규격에는 변경이 없습니다. 이런 ERP와 연동하는 일은 Ven:Fit 어댑터의 책임입니다. 어댑터가 쓸 API는 [어댑터 연동 API](docs/adapter-api.md)에 정리했습니다.

팀원용 실행과 화면 사용 순서는 [나루결 ERP 사용 매뉴얼](MANUAL.md)을 참고합니다.

## 원형: ERPNext 구매 모듈

| ERPNext | 나루결 | 메모 |
| --- | --- | --- |
| Material Request | 구매요청 `material_request` | `material_request_type`(Purchase 등), 승인은 Workflow |
| Request for Quotation | 견적요청 `request_for_quotation` | 한 RFQ에 여러 구매요청 행을 묶을 수 있음 |
| Supplier Quotation | 공급사 견적 `supplier_quotation` | 제출 후 수정은 Cancel → Amend(`amended_from`) |
| Purchase Order | 발주서 `purchase_order` | 진행 상태 To Receive and Bill / On Hold / Closed |
| Workflow | `workflow`, `workflow_document_state`, `workflow_transition` | 상태·전이·역할을 표로 설정 |
| Naming Series | `naming_series` | `MAT-MR-2026-00001`, `PUR-RFQ-…`, `PUR-SQTN-…`, `PUR-ORD-…` |
| REST API | `/api/resource/{DocType}`, `/api/method/{경로}` | `Authorization: token api_key:api_secret` |

ERPNext와 같은 세 가지 원칙을 따릅니다.

1. **문서 상태와 진행 상태를 나눕니다.** 모든 전표는 `docstatus`(0 임시저장, 1 제출, 2 취소)를 갖습니다. 구매요청은 따로 `status`(Pending, Partially Ordered, Ordered, Stopped)와 `per_ordered`를 갖고, 발주서는 `status`(To Receive and Bill, On Hold, Closed)를 갖습니다.
2. **출처는 행에서 가리킵니다.** RFQ 행은 `material_request`·`material_request_item`, 공급사 견적 행은 여기에 `request_for_quotation`·`request_for_quotation_item`, 발주 행은 `supplier_quotation`·`supplier_quotation_item`을 갖습니다. 그래서 한 견적요청에 여러 구매요청을, 한 발주서에 여러 견적을 담을 수 있습니다.
3. **제출된 전표는 고치지 않습니다.** 취소(`docstatus` 2)하고 수정본을 새로 만듭니다. 공급사 견적 `SQ-DEMO-062`의 수정본은 `SQ-DEMO-062-1`입니다.

차이도 있습니다. 시연을 단순하게 하려고 입고(Purchase Receipt)와 매입 송장(Purchase Invoice)은 없습니다. 수량은 1/1,000 단위 정수(`qty_milli`), 금액은 통화 최소 단위 정수(`unit_minor`), 세율은 bp(`tax_bp`)로 저장합니다. 행 번호는 ERPNext의 행 해시 대신 `idx`를 씁니다.

## 구매요청 승인 Workflow

| 상태 | docstatus | 수정할 수 있는 역할 |
| --- | --- | --- |
| Draft | 0 | 요청자(본인) |
| Pending Review | 0 | 구매 담당자 |
| Reviewed | 0 | 승인자 |
| Rejected | 0 | 요청자(본인) |
| Approved | 1 | 승인자 |
| Cancelled | 2 | 승인자 |

| 현재 상태 | 액션 | 다음 상태 | 할 수 있는 역할 |
| --- | --- | --- | --- |
| Draft | Submit for Review | Pending Review | 요청자 |
| Pending Review | Review | Reviewed | 구매 담당자 |
| Pending Review | Reject | Rejected | 구매 담당자 |
| Reviewed | Approve | Approved | 승인자 |
| Reviewed | Reject | Rejected | 승인자 |
| Rejected | Revise | Draft | 요청자 |
| Approved | Cancel | Cancelled | 승인자 (제출된 연결 문서가 없을 때) |

상태와 전이는 `sql/A-seed.sql`의 표에서 바꿀 수 있습니다. 승인된 요청은 구매 담당자나 승인자가 **중지(Stopped)** 하고 **다시 열(Submitted)** 수 있습니다. 중지된 요청으로는 RFQ와 발주를 만들 수 없습니다.

## 초기화, 실행, 테스트

Python 3.11 이상과 SQLite 3.37 이상이 필요합니다. 저장소 루트에서 실행합니다.

```powershell
python -B ERP_second/server.py --setup
python -B ERP_second/server.py
python -B -m unittest discover -s ERP_second/tests -v
```

단일 Python 프로세스가 화면, 구매 API, RFQ 메일을 제공하며 `erp-second.sqlite3` 한 파일에 저장합니다. 기본 포트는 `8768`이며 `--db`, `--port`로 바꿀 수 있습니다. [API 상태 확인](http://127.0.0.1:8768/api/health)

이전 구조로 만든 DB는 열지 않습니다. 구조가 바뀌었으므로 새 파일로 `--setup` 하거나 `--db`에 새 경로를 지정합니다. 기본 구매 DB로 시작할 때 같은 폴더의 `erp-second-mail.sqlite3`가 있으면 메일 초안·발송 이력을 한 번 병합합니다. 경로가 다르면 `--db <구매 DB> --mail-db <기존 메일 DB>`를 지정합니다.

## 시연 데이터

새 DB에는 표본 전표가 종류별로 20건(`SAMPLE`) 있고, 상태별 예제 `MR-DEMO-001`~`008`과 대표 요청 `MR-1042`가 있습니다.

| 예제 | 보여 주는 것 |
| --- | --- |
| `MR-1042` | Pending Review. 검토 → 승인 → RFQ → 견적 → 발주의 대표 흐름 |
| `MR-DEMO-005`, `MR-DEMO-007` | Rejected, Draft |
| `MR-DEMO-006` | 부분 발주(20%). `RFQ-DEMO-006`의 견적 3건 중 `SQ-DEMO-062`는 취소되고 `SQ-DEMO-062-1`로 수정됨 |
| `RFQ-DEMO-004` | 구매요청 `MR-DEMO-004`, `MR-DEMO-008`을 한 견적요청에 묶음 |
| `PO-DEMO-006` | To Receive and Bill 상태의 발주서 |

기존 기록을 두고 따로 시연하려면 새 파일을 지정합니다.

```powershell
python -B ERP_second/server.py --db ERP_second/erp-demo.sqlite3 --port 8770
```

## 계정과 인증

| 계정 | 역할 | API 키 / 시크릿 |
| --- | --- | --- |
| `C01/IC/kim` | 인천 요청자 | `nrg-kim` / `narugyeol-demo-kim` |
| `C01/IC/park` | 인천 구매 담당자 | `nrg-park` / `narugyeol-demo-park` |
| `C01/IC/choi` | 인천 승인자 | `nrg-choi` / `narugyeol-demo-choi` |
| `C01/IC/lee`, `C01/CJ/han`, `C02/IC/yoon` | 다른 요청자·사업장·회사 범위 확인용 | `nrg-<로그인>` / `narugyeol-demo-<로그인>` |

- **화면**은 `POST /api/auth/login {"account":"C01/IC/kim"}`로 받은 세션 쿠키를 씁니다. 비밀번호 없는 시연 로그인이라 루프백에서만 엽니다.
- **외부 연동**은 Frappe와 같은 `Authorization: token <api_key>:<api_secret>` 헤더를 씁니다. 직원마다 키가 있고, 그 직원의 회사·사업장·역할 범위로만 동작합니다. DB에는 시크릿의 SHA-256만 저장합니다. 위 키는 로컬 시연용입니다.
- 범위 밖 문서는 `404`, 인증 실패는 `401`, 역할에 없는 작업은 `403`, 상태가 맞지 않는 작업은 `409`입니다.

## 외부 연동 API (Frappe 형식)

ERPNext에 붙는 시스템이 쓰는 경로와 같은 모양입니다. 특정 시스템 전용 경로는 없습니다. 자세한 예시와 필드는 [어댑터 연동 API](docs/adapter-api.md)에 있습니다.

| 작업 | 경로 |
| --- | --- |
| 목록 | `GET /api/resource/{DocType}?fields=[...]&filters=[...]&order_by=&limit_start=&limit_page_length=` |
| 상세 | `GET /api/resource/{DocType}/{name}` (하위 표 `items`, `suppliers` 포함) |
| 생성 | `POST /api/resource/{DocType}` (`docstatus: 1`을 주면 생성과 제출을 한 번에) |
| 수정·제출·취소 | `PUT /api/resource/{DocType}/{name}` (`{"docstatus":1}` 제출, `{"docstatus":2}` 취소) |
| 임시저장 삭제 | `DELETE /api/resource/{DocType}/{name}` |
| 워크플로 | `GET /api/method/frappe.model.workflow.get_transitions`, `POST /api/method/frappe.model.workflow.apply_workflow` |
| 매핑 | `erpnext.stock.doctype.material_request.material_request.make_request_for_quotation`, `erpnext.buying.doctype.supplier_quotation.supplier_quotation.make_purchase_order` |
| 상태 | `erpnext.stock.doctype.material_request.material_request.update_status`, `erpnext.buying.doctype.purchase_order.purchase_order.update_status` |

DocType은 `Material Request`, `Request for Quotation`, `Supplier Quotation`, `Purchase Order`와 읽기 전용 `Supplier`, `Item`입니다.

## 화면용 API

화면(`public/app.js`)은 세션 쿠키로 아래 경로를 부릅니다. 외부 연동은 위 Frappe 형식 API를 씁니다.

| 작업 | 경로 |
| --- | --- |
| 기준정보 | `GET /api/items`, `GET /api/suppliers` |
| 구매요청 | `GET`·`POST /api/requests`, `GET`·`PATCH`·`DELETE /api/requests/{name}` |
| 워크플로·중지 | `POST /api/requests/{name}/workflow {action}`, `POST /api/requests/{name}/status {status}` |
| 견적요청 | `GET`·`POST /api/requests/{name}/rfqs`, `GET /api/rfqs/{rfq}` |
| 공급사 견적 | `GET`·`POST /api/rfqs/{rfq}/quotes`, `GET /api/quotes/{name}`, `POST /api/quotes/{name}/cancel`, `POST /api/quotes/{name}/amend` |
| 발주 | `GET /api/requests/{name}/orders`, `POST /api/orders`, `GET /api/orders/{name}`, `POST /api/orders/{name}/cancel` |
| 전표 목록 | `GET /api/documents/rfqs`, `/quotes`, `/orders` |

## RFQ 메일

구매 담당자가 제출된 RFQ에서 공급사별 메일을 처리합니다. 메일 목록은 `GET /api/rfqs/{rfq}/mail`, 액션은 `POST /api/rfqs/{rfq}/mail/{supplier}/{action}`입니다.

| 액션 | JSON 본문 |
| --- | --- |
| `draft` | 빈 객체로 초안을 만들거나 다시 엽니다. `revision`, `subject`, `body`로 수정합니다. |
| `approve` | `revision`, `approval_key`로 검토한 버전을 발송 큐에 넣습니다. |
| `process` | 다음 `attempt` 번호와 `outcome`(`accepted` 또는 `failed`)으로 로컬 시도 이력을 남깁니다. |
| `reply` | 로컬 접수된 메일에서 모의 회신을 받아 제출된 공급사 견적(`MOCK-` 번호)으로 등록합니다. |
