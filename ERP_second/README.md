# 나루결 ERP (ERP_second)

A안의 구매요청, 견적요청, 공급사 견적, 발주를 별도 문서로 저장하는 로컬 데모입니다. `sql/`에 A안 구매·메일 스키마와 기준정보·시연 시드를 포함합니다.

## 초기화, 실행, 테스트

Python 3.11 이상과 SQLite 3.37 이상이 필요합니다. 저장소 루트에서 실행합니다.

```powershell
python -B ERP_second/server.py --setup
python -B ERP_second/server.py
python -B -m unittest discover -s ERP_second/tests -v
```

`run_local.py`도 같은 서버를 시작합니다. 단일 Python 프로세스가 화면, 구매 API, RFQ 메일을 제공하며 `erp-second.sqlite3` 한 파일에 저장합니다. 기본 포트는 `8768`이며, `--db`와 `--port`로 변경할 수 있습니다. 시스템 Python 별칭이 동작하지 않으면 설치된 `python.exe`의 전체 경로를 사용합니다. [API 상태 확인](http://127.0.0.1:8768/api/health)

이전 두 서비스가 실행 중이면 먼저 둘 다 종료합니다. 기본 구매 DB로 시작할 때 같은 폴더의 `erp-second-mail.sqlite3`가 있으면 초안·첨부·발송 큐·처리 이력을 한 번 병합합니다. 별도 경로를 사용하는 경우 `--db <구매 DB> --mail-db <기존 메일 DB>`를 함께 지정합니다. 병합은 하나의 트랜잭션으로 처리하고, 데이터가 충돌하면 기동을 중단합니다. 이전 메일 DB 파일은 보관용으로 그대로 남습니다.

## 화면에서 시연

[ERP_second 열기](http://127.0.0.1:8768/). 계정 전환 뒤에도 같은 구매요청을 계속 열 수 있습니다.

1. **요청자 `kim`**으로 로그인합니다. **새 구매요청**에서 버터플라이 밸브 10개와 가스켓 20개를 추가하고 날짜와 사유를 입력해 등록합니다.
2. **구매 담당자 `park`**로 전환합니다. 방금 등록한 요청을 열고 **검토 완료**를 누릅니다.
3. **승인자 `choi`**로 전환해 같은 문서에서 **구매 승인**을 누릅니다.
4. **`park`**로 전환합니다. V01과 V02를 선택해 RFQ를 생성하고 업체마다 **메일 초안 만들기**를 누릅니다. 수신자, 첨부, 본문을 확인하고 수정한 경우 **초안 저장**을 누릅니다.
5. **발송 승인** 후 **로컬 큐 처리**를 누릅니다. 실패 이력까지 보려면 **실패 시뮬레이션**, **로컬 재시도** 순으로 누릅니다. 서버를 종료했다가 같은 DB로 다시 실행하면 저장된 초안과 처리 이력이 유지됩니다.
6. 두 업체에서 **모의 회신 등록**을 누릅니다. 견적 비교에서 품목별 수량, 단가, 납품일을 확인하고 V01을 1순위, V02를 2순위로 골라 사유와 함께 추천 견적을 전송합니다. 이 시점에는 발주 내역이 비어 있습니다.
7. **발주 내역**에서 V01 견적을 선택하고 밸브 수량에 `6`을 입력해 **발주 확정**을 누릅니다. 원본 구매요청에서 밸브 발주 6개, 밸브 잔량 4개, 가스켓 잔량 20개를 확인합니다. 시드 단가와 세율로 발주 합계는 792,000원입니다.

모의 회신은 RFQ의 품목·수량과 저장된 공급사 기준 단가·납기에서 생성합니다. 발송 큐는 수동으로 처리하는 로컬 시뮬레이션입니다.

기존 ERP 회귀 테스트는 저장소 루트에서 다음과 같이 실행합니다.

```powershell
Push-Location ERP_first
python -B -m unittest discover -s tests -v
Pop-Location
```

## RFQ 메일 API

구매 담당자가 같은 사업장과 본인 작성 범위에서 호출합니다. 메일 목록은 `GET /api/rfqs/{rfq}/mail`에서 확인합니다. 아래 액션은 `POST /api/rfqs/{rfq}/mail/{vendor}/{action}`을 사용합니다.

| 액션 | JSON 본문 |
| --- | --- |
| `draft` | 빈 객체로 초안을 만들거나 다시 엽니다. `revision`, `subject`, `body`로 저장된 초안을 수정합니다. |
| `approve` | `revision`, `approval_key`로 검토한 버전을 발송 큐에 넣습니다. 같은 승인 키로 재요청하면 기존 결과를 반환합니다. |
| `process` | 다음 `attempt` 번호와 `outcome`(`accepted` 또는 `failed`)으로 로컬 시도 이력을 남깁니다. |
| `reply` | 로컬 접수된 메일에서 빈 객체로 모의 회신을 등록합니다. 재요청하면 같은 견적을 반환합니다. |

## 계정과 권한

`POST /api/auth/login`에 `{"account":"C01/IC/kim"}` 형식의 JSON을 보냅니다. 반환되는 `erp_second` 세션 쿠키를 이후 요청에 보냅니다. `GET /api/auth/me`는 현재 계정을 확인하고 `POST /api/auth/logout`은 세션을 종료합니다. POST의 Content-Type은 `application/json`이며, 입력 필드가 없는 경우 `{}`를 보냅니다.

| 계정 | 역할 |
| --- | --- |
| `C01/IC/kim` | 인천 요청자. 본인 요청과 연결 문서 조회 |
| `C01/IC/park` | 인천 구매 담당자. 검토, RFQ, 견적 등록·전송, 발주 |
| `C01/IC/choi` | 인천 구매 승인자. 검토된 요청 승인 |
| `C01/IC/lee`, `C01/CJ/han`, `C02/IC/yoon` | 다른 요청자·사업장·회사 권한 확인용 |

시연 로그인은 비밀번호 없이 계정을 선택하므로 루프백에서만 사용합니다. 서버는 세션에서 회사·사업장·로그인·역할을 확인합니다. 문서 범위 밖 조회는 `404`, 로그인하지 않은 상태는 `401`, 역할에 허용되지 않은 작업은 `403`입니다.

## 구매 흐름

아래 경로에는 `/api`를 붙입니다. 문서 응답의 `name`이 이후 호출의 ID입니다. 날짜는 `YYYY-MM-DD`, 수량은 1/1,000 단위의 정수, 단가는 통화 최소 단위, 세율은 bp입니다. 개(EA) 품목은 정수 수량만 입력하며, 길이(M)처럼 나눌 수 있는 단위는 소수 셋째 자리까지 입력할 수 있습니다.

| 작업 | 경로 | 요청과 확인 |
| --- | --- | --- |
| 기준정보 | `GET /items`, `GET /suppliers` | 회사 품목과 활성 공급사·담당자 목록 |
| 구매요청 | `POST /requests` | `transaction_date`, `schedule_date`, `reason`, `lines`의 `item_code`·`qty_milli`. 초기화로 등록된 `MR-1042`도 사용 가능 |
| 요청·잔량 확인 | `GET /requests`, `GET /requests/{request}` | 요청 상세의 `lines`에 `qty_milli`, `ordered_milli`, `remaining_milli` 포함 |
| 요청 수정·철회 | PATCH /requests/{request}, DELETE /requests/{request} | 작성자 본인의 접수 상태만 가능. 수정은 요청 생성 필드와 상세의 version을 전송. 철회한 요청은 별도 이력에서 조회 |
| 검토와 승인 | `POST /requests/{request}/review`, `POST /requests/{request}/approve` | `park`로 검토하고 `choi`로 별도 승인. 같은 상태를 다시 요청하면 기존 결과 반환 |
| RFQ | `GET`·`POST /requests/{request}/rfqs`, `GET /rfqs/{rfq}` | `suppliers`에 `vendor`·`contact_code` 지정. 원본 요청의 전체 라인이 RFQ에 연결됨 |
| 견적 등록·비교 | `GET`·`POST /rfqs/{rfq}/quotes` | 신뢰할 수 있는 회신 데이터를 구매 담당자가 등록. 조회 결과에서 공급사별 조건과 RFQ·요청 원본 라인 확인 |
| 추천 견적 전송 | `GET`·`POST /requests/{request}/handoffs` | `approval_key`, `selection_reason`, 순위대로 정렬한 `offers`의 견적 ID. 같은 키와 본문을 재전송하면 기존 영수증 반환. 같은 키의 내용 변경은 `409` |
| 발주 | `GET`·`POST /requests/{request}/orders` | `quote`와 `lines`의 `quote_idx`·`qty_milli`. 가격·세율·납기는 견적에서 가져오며, 만료 견적 또는 요청·견적 잔량 초과는 `409` |

대표 시연은 `MR-1042`를 검토·승인한 뒤 아래 RFQ를 생성합니다.

```json
{"suppliers":[{"vendor":"V01","contact_code":"SALES"},{"vendor":"V02","contact_code":"SALES"}]}
```

예를 들어 V01 견적은 다음처럼 등록합니다. 날짜는 시연 시점에 맞게 바꿉니다. V02는 `V02-OFFER` 첨부와 별도 견적번호로 같은 RFQ에 등록합니다. 새 원본은 `attachment_id` 대신 `attachment`에 `filename`, `mime_type`, `content_base64`를 담아 등록할 수 있습니다.

```json
{
  "vendor": "V01", "external_number": "EXT-031", "valid_till": "2026-12-20", "attachment_id": "V01-OFFER",
  "lines": [
    {"rfq_idx": 1, "offered_milli": 10000, "unit_minor": 120000, "tax_bp": 1000, "delivery_on": "2026-12-12"},
    {"rfq_idx": 2, "offered_milli": 20000, "unit_minor": 4000, "tax_bp": 1000, "delivery_on": "2026-12-12"}
  ]
}
```

두 견적을 추천 전송한 뒤 발주 목록이 비어 있는지 확인합니다. 이후 발주 API 본문에 `{"quote":"<V01 견적 ID>","lines":[{"quote_idx":1,"qty_milli":6000}]}`을 보냅니다. 요청 상세의 밸브 잔량 `4000`, 가스켓 잔량 `20000`과 발주 총액 `792000`원을 확인합니다.
