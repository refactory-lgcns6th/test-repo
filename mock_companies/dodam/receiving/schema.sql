-- 도담푸드(가상) 입고 서비스. K-ERP 참고 모델의 입고의뢰·입고·검사·재고 반영.
-- 발주 라인은 구매 서비스 소유라 FK 대신 API로 확인한다. 회사 안의 입고 테이블끼리는 FK를 유지한다.
CREATE TABLE receipt_advice (
  company_code TEXT NOT NULL, site_code TEXT NOT NULL, order_no TEXT NOT NULL, order_line INTEGER NOT NULL, advice_no TEXT NOT NULL,
  advised_qty_milli INTEGER NOT NULL CHECK (advised_qty_milli > 0), advised_on TEXT NOT NULL, advised_by TEXT NOT NULL,
  PRIMARY KEY (company_code, site_code, order_no, order_line, advice_no)
) STRICT;
CREATE TABLE receipt (
  company_code TEXT NOT NULL, site_code TEXT NOT NULL, order_no TEXT NOT NULL, order_line INTEGER NOT NULL, receipt_no TEXT NOT NULL,
  advice_no TEXT, received_qty_milli INTEGER NOT NULL CHECK (received_qty_milli > 0), recorded_at TEXT NOT NULL, recorded_by TEXT NOT NULL,
  policy_version INTEGER NOT NULL, posted_at TEXT,
  PRIMARY KEY (company_code, site_code, order_no, order_line, receipt_no),
  FOREIGN KEY (company_code, site_code, order_no, order_line, advice_no) REFERENCES receipt_advice(company_code, site_code, order_no, order_line, advice_no)
) STRICT;
CREATE TABLE receipt_inspection (
  company_code TEXT NOT NULL, site_code TEXT NOT NULL, order_no TEXT NOT NULL, order_line INTEGER NOT NULL, receipt_no TEXT NOT NULL,
  accepted_qty_milli INTEGER NOT NULL CHECK (accepted_qty_milli >= 0), rejected_qty_milli INTEGER NOT NULL CHECK (rejected_qty_milli >= 0),
  reject_reason TEXT NOT NULL DEFAULT '', inspected_by TEXT NOT NULL, inspected_at TEXT NOT NULL,
  PRIMARY KEY (company_code, site_code, order_no, order_line, receipt_no),
  FOREIGN KEY (company_code, site_code, order_no, order_line, receipt_no) REFERENCES receipt(company_code, site_code, order_no, order_line, receipt_no),
  CHECK (accepted_qty_milli + rejected_qty_milli > 0)
) STRICT;
CREATE TABLE stock_in_event (
  company_code TEXT NOT NULL, site_code TEXT NOT NULL, order_no TEXT NOT NULL, order_line INTEGER NOT NULL, receipt_no TEXT NOT NULL,
  item_code TEXT NOT NULL, qty_milli INTEGER NOT NULL CHECK (qty_milli > 0), posted_at TEXT NOT NULL, posted_by TEXT NOT NULL,
  PRIMARY KEY (company_code, site_code, order_no, order_line, receipt_no),
  FOREIGN KEY (company_code, site_code, order_no, order_line, receipt_no) REFERENCES receipt(company_code, site_code, order_no, order_line, receipt_no)
) STRICT;
-- 이벤트 아웃박스: 상태 변경과 같은 트랜잭션에 쓰고, 릴레이가 회사 Kafka 로 보낸다 (kit/events.py).
CREATE TABLE outbox_event (seq INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE, topic TEXT NOT NULL, key TEXT NOT NULL, body TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, published_at TEXT) STRICT;
