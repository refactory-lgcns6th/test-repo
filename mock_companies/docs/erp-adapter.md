# ERP 구매 이력 어댑터

벤핏 연동 코드나 시연에서 같은 호출로 여러 ERP의 품목별 구매 이력을 읽습니다. VDF와 도담에는 이미 운영 중인 외부 게이트웨이를 사용합니다. 실제 ERP는 승인된 연결 주소, 인증 헤더와 API 명세, 업무 필드 매핑을 등록합니다.

## VDF와 도담 연결

두 ERP를 실행하고, 벤핏 외부 API 주소에 연결합니다. 인증 헤더는 운영 설정에서 전달합니다.

~~~python
from dataclasses import asdict

from erp_adapter import PurchaseHistoryAdapter, mock_route

vdf = PurchaseHistoryAdapter(vdf_url, mock_route("vdf"), vdf_headers)
dodam = PurchaseHistoryAdapter(dodam_url, mock_route("dodam", "IC"), dodam_headers)

print([asdict(row) for row in vdf.purchase_history("MAT-100142")])
print([asdict(row) for row in dodam.purchase_history("BOX-A4")])
~~~

VDF의 약속 납기와 도담의 마지막 입고 반영 시점은 별도 필드입니다. 원천에서 제공하지 않는 날짜나 통화는 None입니다. 수량은 1/1000 단위 정수이고 단가는 통화 최소 단위 정수입니다.

## 실제 ERP의 읽기 API 연결

1. 고객사가 제공한 OpenAPI JSON 또는 승인된 OData 서비스의 CSDL XML 메타데이터를 확인합니다. openapi_reads(spec, "purchase")는 문서화된 GET 경로와 operationId 후보를 돌려주고, odata_entities(metadata)는 엔티티 집합과 구조 필드를 보여 줍니다.
2. 구매 이력에 사용할 GET operationId 또는 OData 엔티티 집합을 지정합니다. 주문번호, 공급사, 품목, 발주일, 수량, 단가의 원천 필드와 단위를 확인합니다. 구매오더와 입고가 별도 엔티티라면 실제 입고 조회는 별도 계약으로 연결합니다.
3. 아래처럼 매핑을 등록하고 PurchaseHistoryAdapter에 ERP API의 기본 주소와 승인된 인증 헤더를 전달합니다. 샘플 필드 이름은 설명용이므로 대상 ERP의 메타데이터에 있는 정확한 이름으로 바꿉니다.

~~~python
from erp_adapter import PurchaseHistoryAdapter, odata_route, openapi_route

fields = {
    "order_id": "PurchaseOrder", "supplier_id": "Supplier",
    "item_code": "Material", "ordered_at": "OrderDate",
    "quantity_milli": "OrderQuantity", "unit_price_minor": "NetPrice",
    "currency": "Currency",
}

# 예시는 EA 단위 수량과 USD 단가(소수 둘째 자리)를 반환하는 API 계약이다.
route = odata_route(metadata, "PurchaseItems", fields, item_filter="Material",
                    quantity_scale=1000, price_scale=100)
client = PurchaseHistoryAdapter(odata_service_root, route, erp_headers)
lines = client.purchase_history("MAT-001")

# OpenAPI 기반 ERP에는 승인한 GET operationId를 지정한다.
route = openapi_route(spec, "purchaseHistory", fields, item_filter="material",
                      rows_key="rows", quantity_scale=1000, price_scale=100)
~~~

OData 연결은 품목 조건과 필요한 필드만 요청합니다. 동일 엔드포인트에서 페이지를 이어가며 다른 엔드포인트나 필터를 가리키는 다음 페이지는 거절합니다. OpenAPI 연결은 품목 쿼리 파라미터와 한 응답의 배열 또는 지정한 배열 필드를 지원합니다. 위 매핑은 수량 단위와 통화 소수 자릿수가 연결 범위 안에서 동일한 계약을 전제로 합니다. 포장 단위 환산이나 SAP 가격 단위가 필요한 경우 고객 API의 의미를 확인하고 매핑을 확장합니다.

## 검증

~~~text
cd mock_companies
python -B -m unittest tests.test_erp_adapter -v
~~~

VDF·도담의 실제 로컬 게이트웨이와 가상 외부 ERP 명세로 검사합니다. 실제 SAP 접속 및 고객 ERP 쓰기는 별도 범위입니다.
