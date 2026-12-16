# ERP 어댑터

벤핏이 고객사 ERP에서 **품목별 구매 이력**을 읽어 오는 부분입니다. ERP마다 API와 표 구조가 달라도, 결과는 항상 같은 모양(`PurchaseLine`)으로 돌려줍니다.

![두 길로 들어와 같은 구매 이력으로](../images/erp-adapter/erp-adapter-overview.png)

## 무엇을 돌려주나

`PurchaseLine` 한 줄이 발주 한 건의 한 품목입니다.

| 필드 | 뜻 |
| --- | --- |
| `order_id` | 발주 번호 |
| `supplier_id` | 거래처 코드 |
| `item_code` | 품목 코드 |
| `ordered_at` | 발주일 |
| `quantity_milli` | 수량 × 1000 (정수) |
| `unit_price_minor` | 단가, 통화 최소 단위 (정수) |
| `currency`, `promised_on`, `last_received_at` | 선택. ERP가 주면 채움 |

수량과 단가를 정수로 두는 건 ERP마다 소수 자리가 달라서입니다. 배율은 `Route`의 `quantity_scale`, `price_scale`로 맞춥니다.

## API가 있는 ERP (지금 이 브랜치)

코드는 [`mock_companies/erp_adapter.py`](../../mock_companies/erp_adapter.py) 하나입니다.

1. **문서 읽기.** OpenAPI 문서면 `openapi_reads()`가 GET 경로 후보를, OData면 `odata_entities()`가 엔터티와 속성 목록을 뽑습니다.
2. **경로 고르기.** 사람이 고른 operation이나 엔터티로 `openapi_route()`, `odata_route()`가 `Route`를 만듭니다. 문서에 없는 경로·속성, 지정 안 한 경로 변수는 여기서 막힙니다.
3. **조회.** `PurchaseHistoryAdapter.purchase_history(item)`이 품목 하나의 이력을 받아 `PurchaseLine` 목록으로 바꿉니다. OData는 `@odata.nextLink`를 따라 다음 페이지까지 읽습니다.

시연용 가상 ERP 두 곳(VDF, 도담)은 `mock_route()`에 대응이 들어 있습니다.

```python
from erp_adapter import PurchaseHistoryAdapter, mock_route

vdf = PurchaseHistoryAdapter("http://127.0.0.1:8101/api", mock_route("vdf"),
                             {"X-Api-Key": "vdf-demo-key", "X-Erp-User": "C01/IC/park"})
rows = vdf.purchase_history("MAT-100142")
```

주소와 포트는 띄운 게이트웨이에 맞춰 바꿉니다. 테스트는 `mock_companies`에서 돌립니다.

```bat
python -B -m unittest tests.test_erp_adapter -v
```

## DB만 있는 ERP (시험 단계)

API가 없거나 막혀 있으면 읽기 전용 DB 계정으로 표를 직접 읽어야 합니다. 이때는 컬럼 이름을 믿지 않고 **값**으로 찾습니다. 어느 표가 어느 표를 가리키는지, 어느 컬럼이 수량·단가·금액인지(수량 × 단가 ≈ 금액), 어느 컬럼이 날짜인지를 데이터로 맞춥니다.

데이터만으로 알 수 없는 것이 두 가지 있어서, 설치할 때 확인 화면을 한 번 띄웁니다.

![설치 때 묻는 두 가지](../images/erp-adapter/erp-adapter-questions.png)

- **상태 값.** `'c'`가 완료인지 취소인지는 값만 봐서는 모릅니다. 값마다 해당 주문 번호를 보여 주고 실제 구매로 볼 값을 고르게 합니다.
- **숨은 소수 자리수.** 수량·단가를 정수로 저장하는 ERP는 표본 줄 두 개를 보여 주고 진짜 수량과 단가를 적게 합니다.

확인이 끝나면 SQL 레시피로 저장하고, 같은 종류의 ERP를 쓰는 다음 고객사에서 다시 씁니다.

### 시험 결과

ERP 10종의 구매 표 구조를 공개 문서 기준으로 줄여 만들고, 회차마다 처음 보는 ERP 3종을 새로 더해 시험했습니다. 회차마다 코드를 먼저 고정하고, 새 데이터로 한 번 실행해 한 번 채점했습니다.

![회차별 결과](../images/erp-adapter/erp-adapter-results.png)

| 회차 | 확인 화면 | 알려진 10종 | 처음 보는 3종 만점 |
| --- | --- | --- | --- |
| 5차 | 없음 | 52.6% | 0/3 |
| 6차 | 한 번 | 90.0% | 0/3 |
| 7차 | 한 번 | 100% | 1/3 |
| 8차 | 한 번 | 100% | 2/3 (QAD, Exact Globe) |

8차의 1C는 0점입니다. 이진 값으로 된 상태 값을 SQL 문으로 바꾸는 부분의 버그이고 아직 고치지 않았습니다. 확인 화면 없이 같은 코드를 돌리면 알려진 10종 55.9%, 처음 보는 3종 18.0%였습니다.

### 아직 안 된 것

- 값 기반 발견 코드는 이 브랜치에 아직 없습니다. 위 결과는 저장소 밖 시험용 코드로 낸 것입니다.
- 시험 DB는 모두 공개 자료를 보고 만든 축소판입니다. 실제 고객사 DB에서는 확인하지 않았습니다.
- 확인 화면에는 사람이 아니라 스크립트가 답했습니다.

## 더 보기

- [erp-adapter-methodology.md](../erp-adapter-methodology.md): 12/14에 정리한 연결 방법론과 근거. 확인 화면을 넣기 전 판입니다.
- [design.md](design.md): 12/16 요구사항 기준 설계안. 구매 이력 조회를 구매요청 등록, 계약 조회, 견적·선정 결과 반영, 결과 검증까지 넓힙니다.
