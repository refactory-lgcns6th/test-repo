-- 도담푸드(가상) 구매 서비스. K-ERP 참고 모델의 청구품의·발주 테이블.
-- site / item / vendor / price / policy 는 기준정보 서비스 소유라 FK 대신 API로 확인한다.
CREATE TABLE approval_request (
  company_code TEXT NOT NULL, site_code TEXT NOT NULL, request_no TEXT NOT NULL,
  requested_by TEXT NOT NULL, requested_on TEXT NOT NULL, need_by TEXT, reason TEXT NOT NULL DEFAULT '',
  approval_state TEXT NOT NULL CHECK (approval_state IN ('draft', 'submitted', 'approved', 'rejected')),
  approved_by TEXT, approved_at TEXT,
  closed_at TEXT, closed_by TEXT, closure_reason TEXT,
  PRIMARY KEY (company_code, site_code, request_no),
  CHECK ((closed_at IS NULL AND closed_by IS NULL AND closure_reason IS NULL)
      OR (closed_at IS NOT NULL AND closed_by IS NOT NULL AND length(trim(closure_reason)) > 0 AND closure_reason IS NOT NULL))
) STRICT;
CREATE TABLE approval_request_line (
  company_code TEXT NOT NULL, site_code TEXT NOT NULL, request_no TEXT NOT NULL, line_no INTEGER NOT NULL CHECK (line_no > 0),
  item_code TEXT NOT NULL, requested_qty_milli INTEGER NOT NULL CHECK (requested_qty_milli > 0),
  PRIMARY KEY (company_code, site_code, request_no, line_no),
  FOREIGN KEY (company_code, site_code, request_no) REFERENCES approval_request(company_code, site_code, request_no)
) STRICT;
CREATE TABLE purchase_order (
  company_code TEXT NOT NULL, site_code TEXT NOT NULL, order_no TEXT NOT NULL, vendor_code TEXT NOT NULL,
  policy_version INTEGER NOT NULL, ordered_on TEXT NOT NULL, ordered_by TEXT NOT NULL,
  order_state TEXT NOT NULL CHECK (order_state IN ('draft', 'issued', 'cancelled')),
  closed_at TEXT, closed_by TEXT, closure_reason TEXT,
  PRIMARY KEY (company_code, site_code, order_no),
  CHECK ((closed_at IS NULL AND closed_by IS NULL AND closure_reason IS NULL)
      OR (closed_at IS NOT NULL AND closed_by IS NOT NULL AND closure_reason IS NOT NULL AND length(trim(closure_reason)) > 0))
) STRICT;
CREATE TABLE purchase_order_line (
  company_code TEXT NOT NULL, site_code TEXT NOT NULL, order_no TEXT NOT NULL, line_no INTEGER NOT NULL CHECK (line_no > 0),
  source_request TEXT NOT NULL, source_request_line INTEGER NOT NULL, ordered_qty_milli INTEGER NOT NULL CHECK (ordered_qty_milli > 0),
  price_basis TEXT NOT NULL CHECK (price_basis IN ('item', 'vendor', 'last_item', 'last_vendor')),
  price_id TEXT, prior_order_site TEXT, prior_order_no TEXT, prior_order_line INTEGER,
  currency TEXT NOT NULL, unit_price_minor INTEGER NOT NULL CHECK (unit_price_minor >= 0),
  PRIMARY KEY (company_code, site_code, order_no, line_no),
  FOREIGN KEY (company_code, site_code, order_no) REFERENCES purchase_order(company_code, site_code, order_no),
  FOREIGN KEY (company_code, site_code, source_request, source_request_line) REFERENCES approval_request_line(company_code, site_code, request_no, line_no),
  FOREIGN KEY (company_code, prior_order_site, prior_order_no, prior_order_line) REFERENCES purchase_order_line(company_code, site_code, order_no, line_no),
  CHECK ((price_basis IN ('item', 'vendor') AND price_id IS NOT NULL AND prior_order_site IS NULL AND prior_order_no IS NULL AND prior_order_line IS NULL)
      OR (price_basis IN ('last_item', 'last_vendor') AND price_id IS NULL AND prior_order_site IS NOT NULL AND prior_order_no IS NOT NULL AND prior_order_line IS NOT NULL))
) STRICT;
-- 확장: 외부(벤핏)가 보낸 추천 견적을 받아 두는 접수함. K-ERP 참고 모델에는 견적 테이블이 없어서 추가했다.
-- 발주는 만들지 않는다. 구매 담당자가 이 접수 내용을 보고 ERP에서 직접 발주한다.
CREATE TABLE quote_inbox (
  company_code TEXT NOT NULL, site_code TEXT NOT NULL, handoff_key TEXT NOT NULL, request_no TEXT NOT NULL,
  sender_emp TEXT NOT NULL, selection_reason TEXT NOT NULL, received_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (company_code, handoff_key),
  FOREIGN KEY (company_code, site_code, request_no) REFERENCES approval_request(company_code, site_code, request_no)
) STRICT;
CREATE TABLE quote_inbox_line (
  company_code TEXT NOT NULL, handoff_key TEXT NOT NULL, rank INTEGER NOT NULL CHECK (rank > 0), request_line INTEGER NOT NULL,
  vendor_code TEXT NOT NULL, vendor_name TEXT NOT NULL DEFAULT '', item_code TEXT NOT NULL, offered_qty_milli INTEGER NOT NULL CHECK (offered_qty_milli > 0),
  unit_price_minor INTEGER NOT NULL CHECK (unit_price_minor >= 0), delivery_on TEXT NOT NULL, source_ref TEXT NOT NULL DEFAULT '',
  PRIMARY KEY (company_code, handoff_key, rank, request_line),
  FOREIGN KEY (company_code, handoff_key) REFERENCES quote_inbox(company_code, handoff_key)
) STRICT;
-- 처리한 이벤트: 같은 이벤트가 다시 와도 한 번만 반영한다 (kit/events.py).
CREATE TABLE processed_event (id TEXT PRIMARY KEY, processed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP) STRICT;
-- 입고 서비스가 알려 온 재고 반영(StockPosted)의 사본. 입고 서비스 DB를 직접 보지 않고 이벤트로 채운다.
CREATE TABLE order_line_receipt (
  company_code TEXT NOT NULL, site_code TEXT NOT NULL, order_no TEXT NOT NULL, order_line INTEGER NOT NULL, receipt_no TEXT NOT NULL,
  qty_milli INTEGER NOT NULL CHECK (qty_milli > 0), posted_at TEXT NOT NULL,
  PRIMARY KEY (company_code, site_code, order_no, order_line, receipt_no),
  FOREIGN KEY (company_code, site_code, order_no, order_line) REFERENCES purchase_order_line(company_code, site_code, order_no, line_no)
) STRICT;
