"""Purchasing transactions for the A-schema ERP."""
import base64
import binascii
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path
from uuid import uuid4

if __package__:
    from .service_core import (
        DomainError, connect, found, integer, records, require_role, scope, text, transaction,
    )
else:
    from service_core import (
        DomainError, connect, found, integer, records, require_role, scope, text, transaction,
    )

ROOT = Path(__file__).resolve().parent
DEFAULT_DATABASE = ROOT / "erp-second.sqlite3"
APPLICATION_ID = 0x42465232


def initialize(path):
    with closing(connect(path)) as db, transaction(db):
        app_id = db.execute("PRAGMA application_id").fetchone()[0]
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if (app_id, version) == (APPLICATION_ID, 1):
            initialize_mail_tables(db)
            return
        if app_id or version or db.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone():
            raise RuntimeError("ERP_second 초기화에는 새 SQLite 파일이 필요합니다.")
        for filename in ("common.sql", "A-schema.sql", "common-seed.sql", "A-seed.sql", "sample-seed.sql"):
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
        initialize_mail_tables(db)
        db.execute(f"PRAGMA application_id={APPLICATION_ID}")
        db.execute("PRAGMA user_version=1")


def initialize_mail_tables(db):
    for ddl in (ROOT / "sql" / "mail.sql").read_text(encoding="utf-8").splitlines():
        db.execute(ddl)


def iso_date(data, field):
    value = text(data, field, 10)
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() == value:
            return value
    except ValueError:
        pass
    raise DomainError(f"{field} 날짜는 YYYY-MM-DD 형식이어야 합니다.")


def require_quantity_unit(milli, unit):
    if unit == "EA" and milli % 1000:
        raise DomainError("단위가 개(EA)인 품목은 정수 수량만 입력할 수 있습니다.")
    return milli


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


DOCUMENT_LISTS = {
    "rfqs": """f.name AS name, f.name AS rfq, f.currency,
               (SELECT count(*) FROM rfq_supplier s WHERE s.company_id=f.company_id AND s.rfq=f.name) AS supplier_count
        FROM scoped r JOIN request_for_quotation f ON (f.company_id,f.request_name)=(r.company_id,r.name)""",
    "quotes": """q.name AS name, f.name AS rfq, q.vendor, q.external_number, q.valid_till
        FROM scoped r JOIN request_for_quotation f ON (f.company_id,f.request_name)=(r.company_id,r.name)
        JOIN supplier_quotation q ON (q.company_id,q.rfq)=(f.company_id,f.name)""",
    "orders": """p.name AS name, f.name AS rfq, p.quote, p.vendor, p.status, p.currency,
               (SELECT COALESCE(SUM(l.net_minor+l.tax_minor),0) FROM purchase_order_item l
                WHERE (l.company_id,l.parent)=(p.company_id,p.name)) AS total_minor
        FROM scoped r JOIN request_for_quotation f ON (f.company_id,f.request_name)=(r.company_id,r.name)
        JOIN supplier_quotation q ON (q.company_id,q.rfq)=(f.company_id,f.name)
        JOIN purchase_order p ON (p.company_id,p.quote,p.plant_code)=(q.company_id,q.name,r.plant_code)""",
}


def document_list(db, user, category):
    projection = DOCUMENT_LISTS.get(category)
    if projection is None:
        raise DomainError("문서 유형을 찾을 수 없습니다.", 404)
    return records(db, f"""WITH scoped AS (
        SELECT * FROM material_request WHERE company_id=? AND plant_code=? AND (owner=? OR ? IN ('buyer','approver'))
    ) SELECT r.name AS request_name, r.schedule_date, {projection}
        ORDER BY r.transaction_date DESC, name""", (*scope(user), user["role"]))


def request_lines(db, company, key):
    return records(db, """SELECT l.*, i.name AS item_name,
        COALESCE(u.ordered_milli,0) AS ordered_milli,
        l.qty_milli-COALESCE(u.ordered_milli,0) AS remaining_milli
        FROM material_request_item l JOIN item i ON (i.company_id,i.code)=(l.company_id,l.item_code)
        LEFT JOIN order_usage u ON (u.company_id,u.request_key,u.request_idx)=(l.company_id,l.parent,l.idx)
        WHERE l.company_id=? AND l.parent=? ORDER BY l.idx""", (company, key))


def request_version(db, company, key):
    return db.execute("""SELECT COALESCE(MAX(id),0) FROM audit_event
        WHERE company_id=? AND entity='material_request' AND record_id=?""", (company, key)).fetchone()[0]


def request_detail(db, user, key):
    request = dict(get_request(db, user, key))
    request["lines"] = request_lines(db, user["company_id"], key)
    request["version"] = request_version(db, request["company_id"], key)
    return request


def save_request(db, user, data, key=None):
    require_role(user, "requester")
    transaction_date = iso_date(data, "transaction_date")
    schedule_date = iso_date(data, "schedule_date")
    if schedule_date < transaction_date:
        raise DomainError("필요일은 요청일 이후여야 합니다.")
    company, plant, owner = scope(user)
    reason = text(data, "reason", 1000)
    before = None
    if key is None:
        key = f"MR-{uuid4().hex}"
        db.execute("INSERT INTO material_request VALUES (?,?,?,?,?,?,?,'submitted')",
                   (company, key, plant, owner, transaction_date, schedule_date, reason))
    else:
        current = request_detail(db, user, key)
        if current["status"] != "submitted":
            raise DomainError("접수 상태의 구매요청만 수정할 수 있습니다.", 409)
        if integer(data, "version", 0) != current["version"]:
            raise DomainError("다른 화면에서 요청이 변경됐습니다. 다시 열어 주세요.", 409)
        before = current["status"]
        db.execute("""UPDATE material_request SET transaction_date=?,schedule_date=?,reason=?
            WHERE company_id=? AND name=?""", (transaction_date, schedule_date, reason, company, key))
        db.execute("DELETE FROM material_request_item WHERE company_id=? AND parent=?", (company, key))
    for idx, line in enumerate(rows(data, "lines"), 1):
        item = text(line, "item_code")
        unit = db.execute("SELECT uom_code FROM item WHERE company_id=? AND code=?", (company, item)).fetchone()
        if not unit:
            raise DomainError("등록된 품목을 선택하세요.")
        quantity = require_quantity_unit(integer(line, "qty_milli"), unit["uom_code"])
        db.execute("INSERT INTO material_request_item VALUES (?,?,?,?,?,?)",
                   (company, key, idx, item, unit["uom_code"], quantity))
    audit(db, user, "material_request", key, before, "submitted", "edited" if before else "registered")
    return request_detail(db, user, key)


def transition(db, user, key, action):
    request = get_request(db, user, key)
    role, before, after = {
        "review": ("buyer", "submitted", "reviewed"),
        "approve": ("approver", "reviewed", "approved"),
        "cancel": ("requester", "submitted", "cancelled"),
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
        offered = require_quantity_unit(integer(line, "offered_milli"), original["uom_code"])
        db.execute("INSERT INTO supplier_quotation_item VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                   (company, key, idx, rfq, rfq_idx, original["request_name"], original["request_idx"],
                    offered, integer(line, "unit_minor", 0),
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
    orders = records(db, """SELECT p.*, f.name AS rfq FROM purchase_order p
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
    originals = {line["idx"]: line for line in request_lines(db, company, key)}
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
        original = originals[line["request_idx"]]
        require_quantity_unit(quantity, original["uom_code"])
        if quantity > min(original["remaining_milli"], line["offered_milli"] - line["used_milli"]):
            raise DomainError("요청 잔량 또는 견적 잔량을 초과했습니다.", 409)
        db.execute("""INSERT INTO purchase_order_item(company_id,parent,idx,quote,quote_idx,request_name,
            request_idx,qty_milli,unit_minor,tax_bp,delivery_on) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (company, name, idx, offer, quote_idx, key, line["request_idx"], quantity,
             line["unit_minor"], line["tax_bp"], line["delivery_on"]))
    audit(db, user, "purchase_order", name, None, "ordered", offer)
    return next(order for order in list_orders(db, user, key) if order["name"] == name)
