"""Purchasing transactions for the A-schema ERP."""
import base64
import binascii
import sqlite3
from contextlib import closing, contextmanager
from datetime import date
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
APPLICATION_ID = 0x42465232
MAX_QUANTITY = 1_000_000_000


class DomainError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def connect(path):
    db = sqlite3.connect(path, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


@contextmanager
def transaction(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def initialize(path):
    with closing(connect(path)) as db, transaction(db):
        app_id = db.execute("PRAGMA application_id").fetchone()[0]
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if (app_id, version) == (APPLICATION_ID, 1):
            return
        if app_id or version or db.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone():
            raise RuntimeError("ERP_second 초기화에는 새 SQLite 파일이 필요합니다.")
        for filename in ("common.sql", "A-schema.sql", "common-seed.sql", "A-seed.sql"):
            statement = ""
            for line in (ROOT / "sql" / filename).read_text(encoding="utf-8").splitlines(keepends=True):
                if not statement and (not line.strip() or line.lstrip().startswith("--")):
                    continue
                statement += line
                if sqlite3.complete_statement(statement):
                    db.execute(statement)
                    statement = ""
            if statement.strip():
                raise RuntimeError(f"{filename}: SQL 문장이 끝나지 않았습니다.")
        db.execute("""CREATE TABLE erp_sessions (
            token_hash TEXT PRIMARY KEY, company_id TEXT NOT NULL, plant_code TEXT NOT NULL,
            login TEXT NOT NULL, expires_at INTEGER NOT NULL,
            FOREIGN KEY(company_id,plant_code,login) REFERENCES member(company_id,plant_code,login)
        ) STRICT""")
        db.execute(f"PRAGMA application_id={APPLICATION_ID}")
        db.execute("PRAGMA user_version=1")


def text(data, field, limit=120):
    value = data.get(field)
    if not isinstance(value, str) or not (0 < len(value) <= limit) or not value.strip():
        raise DomainError(f"{field} 값을 확인하세요.")
    if "\x00" in value or any(0xD800 <= ord(char) <= 0xDFFF for char in value):
        raise DomainError(f"{field} 값에 지원하지 않는 문자가 있습니다.")
    return value.strip()


def integer(data, field, minimum=1, maximum=MAX_QUANTITY):
    value = data.get(field)
    if type(value) is not int or not minimum <= value <= maximum:
        raise DomainError(f"{field} 값은 {minimum}~{maximum} 사이의 정수여야 합니다.")
    return value


def iso_date(data, field):
    value = text(data, field, 10)
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() == value:
            return value
    except ValueError:
        pass
    raise DomainError(f"{field} 날짜는 YYYY-MM-DD 형식이어야 합니다.")


def rows(data, field, *, item_type=dict):
    value = data.get(field)
    if not isinstance(value, list) or not 1 <= len(value) <= 100 or any(
        not isinstance(item, item_type) for item in value
    ):
        raise DomainError(f"{field} 목록을 확인하세요.")
    return value


def unique(pairs, field):
    values = dict(pairs)
    if len(values) != len(pairs):
        raise DomainError(f"{field}에 중복 항목이 있습니다.")
    return values


def records(db, sql, parameters=()):
    return [dict(row) for row in db.execute(sql, parameters)]


def found(row):
    if row is None:
        raise DomainError("문서를 찾을 수 없습니다.", 404)
    return row


def require_role(user, role):
    if user["role"] != role:
        raise DomainError("현재 계정에서 사용할 수 없는 작업입니다.", 403)


def scope(user):
    return user["company_id"], user["plant_code"], user["login"]


def audit(db, user, entity, key, before, after, reason):
    db.execute("""INSERT INTO audit_event(company_id,plant_code,actor,entity,record_id,
        before_state,after_state,reason) VALUES (?,?,?,?,?,?,?,?)""",
        (*scope(user), entity, key, before, after, reason))


def list_requests(db, user):
    return records(db, """SELECT * FROM material_request
        WHERE company_id=? AND plant_code=? AND (owner=? OR ? IN ('buyer','approver'))
        ORDER BY transaction_date DESC, name""", (*scope(user), user["role"]))


def get_request(db, user, key):
    return found(db.execute("""SELECT * FROM material_request
        WHERE company_id=? AND plant_code=? AND (owner=? OR ? IN ('buyer','approver')) AND name=?""",
        (*scope(user), user["role"], key)).fetchone())


def request_lines(db, company, key):
    return records(db, """SELECT l.*, i.name AS item_name,
        COALESCE(u.ordered_milli,0) AS ordered_milli,
        l.qty_milli-COALESCE(u.ordered_milli,0) AS remaining_milli
        FROM material_request_item l JOIN item i ON (i.company_id,i.code)=(l.company_id,l.item_code)
        LEFT JOIN order_usage u ON (u.company_id,u.request_key,u.request_idx)=(l.company_id,l.parent,l.idx)
        WHERE l.company_id=? AND l.parent=? ORDER BY l.idx""", (company, key))


def request_detail(db, user, key):
    request = dict(get_request(db, user, key))
    request["lines"] = request_lines(db, user["company_id"], key)
    return request


def create_request(db, user, data):
    require_role(user, "requester")
    transaction_date = iso_date(data, "transaction_date")
    schedule_date = iso_date(data, "schedule_date")
    if schedule_date < transaction_date:
        raise DomainError("필요일은 요청일 이후여야 합니다.")
    company, plant, owner = scope(user)
    key = f"MR-{uuid4().hex}"
    db.execute("INSERT INTO material_request VALUES (?,?,?,?,?,?,?,'submitted')",
               (company, key, plant, owner, transaction_date, schedule_date, text(data, "reason", 1000)))
    for idx, line in enumerate(rows(data, "lines"), 1):
        item = text(line, "item_code")
        unit = db.execute("SELECT uom_code FROM item WHERE company_id=? AND code=?", (company, item)).fetchone()
        if not unit:
            raise DomainError("등록된 품목을 선택하세요.")
        db.execute("INSERT INTO material_request_item VALUES (?,?,?,?,?,?)",
                   (company, key, idx, item, unit["uom_code"], integer(line, "qty_milli")))
    audit(db, user, "material_request", key, None, "submitted", "registered")
    return request_detail(db, user, key)


def transition(db, user, key, action):
    request = get_request(db, user, key)
    role, before, after = {
        "review": ("buyer", "submitted", "reviewed"),
        "approve": ("approver", "reviewed", "approved"),
    }[action]
    require_role(user, role)
    if request["status"] != after:
        if request["status"] != before:
            raise DomainError("현재 구매요청 상태에서 처리할 수 없습니다.", 409)
        db.execute("UPDATE material_request SET status=? WHERE company_id=? AND name=?",
                   (after, user["company_id"], key))
        audit(db, user, "material_request", key, before, after, action)
    return request_detail(db, user, key)


def require_approved(request):
    if request["status"] != "approved":
        raise DomainError("구매 승인 후에 처리할 수 있습니다.", 409)


def list_rfqs(db, user, key):
    get_request(db, user, key)
    return records(db, """SELECT * FROM request_for_quotation
        WHERE company_id=? AND request_name=? ORDER BY name""", (user["company_id"], key))


def create_rfq(db, user, key, data):
    request = get_request(db, user, key)
    require_role(user, "buyer")
    require_approved(request)
    company = user["company_id"]
    suppliers = unique([(text(row, "vendor"), text(row, "contact_code"))
                        for row in rows(data, "suppliers")], "suppliers")
    rfq = f"RFQ-{uuid4().hex}"
    db.execute("""INSERT INTO request_for_quotation
        SELECT id, ?, ?, base_currency FROM company WHERE id=?""", (rfq, key, company))
    for vendor, contact in suppliers.items():
        if not db.execute("""SELECT 1 FROM supplier s JOIN contact c
            ON (c.company_id,c.vendor)=(s.company_id,s.code)
            WHERE s.company_id=? AND s.code=? AND s.active=1 AND c.code=?""",
            (company, vendor, contact)).fetchone():
            raise DomainError("활성 공급사와 담당자를 선택하세요.")
        db.execute("INSERT INTO rfq_supplier VALUES (?,?,?,?)", (company, rfq, vendor, contact))
    db.execute("""INSERT INTO request_for_quotation_item
        SELECT company_id,?,idx,parent,idx,item_code,uom_code FROM material_request_item
        WHERE company_id=? AND parent=?""", (rfq, company, key))
    audit(db, user, "request_for_quotation", rfq, None, "created", key)
    return rfq_detail(db, user, rfq)


def get_rfq(db, user, rfq):
    row = found(db.execute("SELECT * FROM request_for_quotation WHERE company_id=? AND name=?",
                           (user["company_id"], rfq)).fetchone())
    get_request(db, user, row["request_name"])
    return row


def rfq_detail(db, user, rfq):
    result = dict(get_rfq(db, user, rfq))
    params = (user["company_id"], rfq)
    result["lines"] = records(db, """SELECT f.*, r.qty_milli FROM request_for_quotation_item f
        JOIN material_request_item r ON (r.company_id,r.parent,r.idx)=(f.company_id,f.request_name,f.request_idx)
        WHERE f.company_id=? AND f.parent=? ORDER BY f.idx""", params)
    result["suppliers"] = records(db, "SELECT * FROM rfq_supplier WHERE company_id=? AND rfq=? ORDER BY vendor",
                                  params)
    return result


def quote_list(db, user, rfq):
    get_rfq(db, user, rfq)
    company = user["company_id"]
    quotes = records(db, """SELECT * FROM supplier_quotation
        WHERE company_id=? AND rfq=? ORDER BY vendor,name""", (company, rfq))
    for quote in quotes:
        quote["lines"] = records(db, """SELECT l.*, f.item_code, f.uom_code FROM supplier_quotation_item l
            JOIN request_for_quotation_item f ON (f.company_id,f.parent,f.idx)=(l.company_id,l.rfq,l.rfq_idx)
            WHERE l.company_id=? AND l.parent=? ORDER BY l.idx""", (company, quote["name"]))
    return quotes


def quote_attachment(db, company, data):
    if "attachment" not in data:
        key = text(data, "attachment_id")
        if not db.execute("SELECT 1 FROM attachment WHERE company_id=? AND id=?", (company, key)).fetchone():
            raise DomainError("등록된 견적 첨부를 선택하세요.")
        return key
    source = data["attachment"]
    if not isinstance(source, dict) or "attachment_id" in data:
        raise DomainError("견적 첨부를 하나만 지정하세요.")
    filename = text(source, "filename", 200)
    mime = text(source, "mime_type")
    try:
        content = base64.b64decode(text(source, "content_base64", 800000), validate=True)
    except (binascii.Error, ValueError):
        raise DomainError("견적 첨부의 Base64 형식이 올바르지 않습니다.") from None
    key = f"ATT-{uuid4().hex}"
    db.execute("INSERT INTO attachment VALUES (?,?,?,?,?)", (company, key, filename, mime, content))
    return key


def register_quote(db, user, rfq, data):
    header = get_rfq(db, user, rfq)
    require_role(user, "buyer")
    require_approved(get_request(db, user, header["request_name"]))
    company = user["company_id"]
    vendor = text(data, "vendor")
    if not db.execute("SELECT 1 FROM rfq_supplier WHERE company_id=? AND rfq=? AND vendor=?",
                      (company, rfq, vendor)).fetchone():
        raise DomainError("RFQ에 포함된 공급사를 선택하세요.")
    external_number = text(data, "external_number")
    if db.execute("""SELECT 1 FROM supplier_quotation
        WHERE company_id=? AND rfq=? AND vendor=? AND external_number=?""",
        (company, rfq, vendor, external_number)).fetchone():
        raise DomainError("이미 등록된 공급사 견적번호입니다.", 409)
    key = f"SQ-{uuid4().hex}"
    db.execute("INSERT INTO supplier_quotation VALUES (?,?,?,?,?,?,?)",
               (company, key, rfq, vendor, external_number, iso_date(data, "valid_till"),
                quote_attachment(db, company, data)))
    lines = unique([(integer(line, "rfq_idx"), line) for line in rows(data, "lines")], "rfq_idx")
    originals = {line["idx"]: line for line in rfq_detail(db, user, rfq)["lines"]}
    for idx, (rfq_idx, line) in enumerate(lines.items(), 1):
        if rfq_idx not in originals:
            raise DomainError("RFQ에 포함된 라인을 선택하세요.")
        original = originals[rfq_idx]
        db.execute("INSERT INTO supplier_quotation_item VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                   (company, key, idx, rfq, rfq_idx, original["request_name"], original["request_idx"],
                    integer(line, "offered_milli"), integer(line, "unit_minor", 0),
                    integer(line, "tax_bp", 0, 10000), iso_date(line, "delivery_on")))
    audit(db, user, "supplier_quotation", key, None, "registered", rfq)
    return next(quote for quote in quote_list(db, user, rfq) if quote["name"] == key)


def list_handoffs(db, user, key):
    get_request(db, user, key)
    company, plant, _ = scope(user)
    receipts = records(db, """SELECT * FROM quote_handoff
        WHERE company_id=? AND plant_code=? AND request_key=? ORDER BY created_at,approval_key""",
        (company, plant, key))
    for receipt in receipts:
        receipt["offers"] = [row[0] for row in db.execute("""SELECT native_offer_key FROM quote_handoff_offer
            WHERE company_id=? AND approval_key=? ORDER BY rank""", (company, receipt["approval_key"]))]
    return receipts


def handoff(db, user, key, data):
    request = get_request(db, user, key)
    require_role(user, "buyer")
    require_approved(request)
    company, plant, actor = scope(user)
    approval_key = text(data, "approval_key")
    reason = text(data, "selection_reason", 1000)
    offers = [text({"offer": item}, "offer") for item in rows(data, "offers", item_type=str)]
    valid = {row[0] for row in db.execute("""SELECT q.name FROM supplier_quotation q JOIN request_for_quotation f
        ON (f.company_id,f.name)=(q.company_id,q.rfq) WHERE q.company_id=? AND f.request_name=?""", (company, key))}
    if len(offers) != len(set(offers)) or not set(offers) <= valid:
        raise DomainError("요청에 연결된 견적을 중복 없이 순서대로 선택하세요.")
    previous = db.execute("""SELECT plant_code,request_key,actor,selection_reason FROM quote_handoff
        WHERE company_id=? AND approval_key=?""", (company, approval_key)).fetchone()
    if previous:
        saved = [row[0] for row in db.execute("""SELECT native_offer_key FROM quote_handoff_offer
            WHERE company_id=? AND approval_key=? ORDER BY rank""", (company, approval_key))]
        if tuple(previous) != (plant, key, actor, reason) or saved != offers:
            raise DomainError("이미 다른 전송에 사용된 승인 키입니다.", 409)
    else:
        db.execute("""INSERT INTO quote_handoff(company_id,plant_code,approval_key,request_key,actor,selection_reason)
            VALUES (?,?,?,?,?,?)""", (company, plant, approval_key, key, actor, reason))
        db.executemany("INSERT INTO quote_handoff_offer VALUES (?,?,?,?)",
                       [(company, approval_key, offer, rank) for rank, offer in enumerate(offers, 1)])
        audit(db, user, "quote_handoff", approval_key, None, "transferred", reason)
    return next(receipt for receipt in list_handoffs(db, user, key) if receipt["approval_key"] == approval_key)


def list_orders(db, user, key):
    get_request(db, user, key)
    orders = records(db, """SELECT p.* FROM purchase_order p
        JOIN supplier_quotation q ON (q.company_id,q.name)=(p.company_id,p.quote)
        JOIN request_for_quotation f ON (f.company_id,f.name)=(q.company_id,q.rfq)
        WHERE p.company_id=? AND p.plant_code=? AND f.request_name=? ORDER BY p.name""",
        (*scope(user)[:2], key))
    for order in orders:
        order["lines"] = records(db, """SELECT *, net_minor+tax_minor AS gross_minor
            FROM purchase_order_item WHERE company_id=? AND parent=? ORDER BY idx""",
            (user["company_id"], order["name"]))
    return orders


def issue_order(db, user, key, data):
    request = get_request(db, user, key)
    require_role(user, "buyer")
    require_approved(request)
    company, plant, _ = scope(user)
    offer = text(data, "quote")
    quote = db.execute("""SELECT q.*, f.currency, p.ship_to
        FROM supplier_quotation q JOIN request_for_quotation f ON (f.company_id,f.name)=(q.company_id,q.rfq)
        JOIN plant p ON p.company_id=q.company_id AND p.code=?
        WHERE q.company_id=? AND q.name=? AND f.request_name=?""", (plant, company, offer, key)).fetchone()
    if not quote or quote["valid_till"] < date.today().isoformat():
        raise DomainError("요청에 연결된 유효한 견적을 선택하세요.", 409)
    quantities = unique([(integer(line, "quote_idx"), integer(line, "qty_milli"))
                         for line in rows(data, "lines")], "quote_idx")
    remaining = {line["idx"]: line["remaining_milli"] for line in request_lines(db, company, key)}
    offers = {line["idx"]: line for line in db.execute("""SELECT l.*, COALESCE(SUM(p.qty_milli),0) AS used_milli
        FROM supplier_quotation_item l LEFT JOIN (
            purchase_order_item p JOIN purchase_order h ON (h.company_id,h.name)=(p.company_id,p.parent)
                AND h.status='ordered'
        ) ON (p.company_id,p.quote,p.quote_idx)=(l.company_id,l.parent,l.idx)
        WHERE l.company_id=? AND l.parent=? GROUP BY l.idx""", (company, offer))}
    name = f"PO-{uuid4().hex}"
    db.execute("INSERT INTO purchase_order VALUES (?,?,?,?,?,?,?,'ordered')",
               (company, name, offer, quote["vendor"], plant, quote["currency"], quote["ship_to"]))
    for idx, (quote_idx, quantity) in enumerate(quantities.items(), 1):
        line = offers.get(quote_idx)
        if not line:
            raise DomainError("견적에 포함된 라인을 선택하세요.")
        if quantity > min(remaining[line["request_idx"]], line["offered_milli"] - line["used_milli"]):
            raise DomainError("요청 잔량 또는 견적 잔량을 초과했습니다.", 409)
        db.execute("""INSERT INTO purchase_order_item(company_id,parent,idx,quote,quote_idx,request_name,
            request_idx,qty_milli,unit_minor,tax_bp,delivery_on) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (company, name, idx, offer, quote_idx, key, line["request_idx"], quantity,
             line["unit_minor"], line["tax_bp"], line["delivery_on"]))
    audit(db, user, "purchase_order", name, None, "ordered", offer)
    return next(order for order in list_orders(db, user, key) if order["name"] == name)
