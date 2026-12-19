"""Buying documents for 나루결, following the ERPNext v15 Buying module structure.

Material Request -> Request for Quotation -> Supplier Quotation -> Purchase Order.
Each header has docstatus (0 Draft, 1 Submitted, 2 Cancelled) and, where ERPNext has one, a separate progress
status. Material Request approval runs through a configurable workflow. Child rows reference their source row.
"""
import base64
import binascii
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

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
SCHEMA_VERSION = 2
NOW = "strftime('%Y-%m-%d %H:%M:%f','now')"
SERIES = {
    "Material Request": "MAT-MR-", "Request for Quotation": "PUR-RFQ-",
    "Supplier Quotation": "PUR-SQTN-", "Purchase Order": "PUR-ORD-",
}
REQUEST_TYPES = {"Purchase", "Material Transfer", "Material Issue", "Manufacture", "Customer Provided"}


def initialize(path):
    with closing(connect(path)) as db, transaction(db):
        app_id = db.execute("PRAGMA application_id").fetchone()[0]
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if (app_id, version) == (APPLICATION_ID, SCHEMA_VERSION):
            initialize_mail_tables(db)
            return
        if app_id == APPLICATION_ID:
            raise RuntimeError("이전 구조의 ERP_second DB입니다. 새 SQLite 파일로 --setup 해 주세요.")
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
        for row in db.execute("SELECT company_id,name FROM material_request WHERE docstatus=1").fetchall():
            refresh_request_status(db, row["company_id"], row["name"])
        db.execute(f"PRAGMA application_id={APPLICATION_ID}")
        db.execute(f"PRAGMA user_version={SCHEMA_VERSION}")


def initialize_mail_tables(db):
    for ddl in (ROOT / "sql" / "mail.sql").read_text(encoding="utf-8").splitlines():
        db.execute(ddl)


# ---------------------------------------------------------------- shared helpers

def iso_date(data, field):
    value = text(data, field, 10)
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() == value:
            return value
    except ValueError:
        pass
    raise DomainError(f"{field} 날짜는 YYYY-MM-DD 형식이어야 합니다.")


def optional_date(data, field, default):
    return iso_date(data, field) if data.get(field) is not None else default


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


def docstatus_value(data, allowed=(0, 1)):
    value = data.get("docstatus", 0)
    if type(value) is not int or value not in allowed:
        raise DomainError("docstatus 값을 확인하세요.")
    return value


def audit(db, user, entity, key, before, after, reason):
    db.execute("""INSERT INTO audit_event(company_id,plant_code,actor,entity,record_id,
        before_state,after_state,reason) VALUES (?,?,?,?,?,?,?,?)""",
        (*scope(user), entity, key, before, after, reason))


def touch(db, table, company, name):
    db.execute(f"UPDATE {table} SET modified={NOW} WHERE company_id=? AND name=?", (company, name))


def make_name(db, company, doctype):
    prefix = f"{SERIES[doctype]}{date.today().year}-"
    db.execute("INSERT INTO naming_series VALUES (?,?,0) ON CONFLICT DO NOTHING", (company, prefix))
    current = db.execute("""UPDATE naming_series SET current=current+1 WHERE company_id=? AND prefix=?
        RETURNING current""", (company, prefix)).fetchone()[0]
    return f"{prefix}{current:05d}"


def today():
    return date.today().isoformat()


CHILDREN = {
    "request_for_quotation": "request_for_quotation_item",
    "supplier_quotation": "supplier_quotation_item",
    "purchase_order": "purchase_order_item",
}


def request_scope(user, alias="r"):
    return (f"{alias}.company_id=? AND {alias}.plant_code=? AND ({alias}.owner=? OR ? IN ('buyer','approver'))",
            (*scope(user), user["role"]))


def document_scope(user, table, alias="h"):
    """Buyers and approvers see the plant's buying documents; requesters see those built from their requests."""
    company, plant, login = scope(user)
    return (f"""{alias}.company_id=? AND {alias}.plant_code=? AND (? IN ('buyer','approver') OR EXISTS (
        SELECT 1 FROM {CHILDREN[table]} c JOIN material_request m ON (m.company_id,m.name)=(c.company_id,c.material_request)
        WHERE c.company_id={alias}.company_id AND c.parent={alias}.name AND m.owner=?))""",
            (company, plant, user["role"], login))


def get_scoped(db, user, table, name, message="문서를 찾을 수 없습니다."):
    where, params = document_scope(user, table)
    row = db.execute(f"SELECT h.* FROM {table} h WHERE {where} AND h.name=?", (*params, name)).fetchone()
    if row is None:
        raise DomainError(message, 404)
    return row


def require_supplier(db, company, supplier):
    if not db.execute("SELECT 1 FROM supplier WHERE company_id=? AND code=? AND active=1",
                      (company, supplier)).fetchone():
        raise DomainError("등록된 활성 공급사를 선택하세요.")
    return supplier


# ---------------------------------------------------------------- Material Request

def active_workflow(db, company, doctype="Material Request"):
    return db.execute("SELECT * FROM workflow WHERE company_id=? AND document_type=? AND is_active=1",
                      (company, doctype)).fetchone()


def workflow_state(db, company, workflow, state):
    return db.execute("SELECT * FROM workflow_document_state WHERE company_id=? AND parent=? AND state=?",
                      (company, workflow, state)).fetchone()


def get_transitions(db, user, request):
    workflow = active_workflow(db, user["company_id"])
    if workflow is None:
        return []
    if user["role"] == "requester" and request["owner"] != user["login"]:
        return []
    return records(db, """SELECT action,next_state FROM workflow_transition
        WHERE company_id=? AND parent=? AND state=? AND allowed=? ORDER BY idx""",
        (user["company_id"], workflow["name"], request["workflow_state"], user["role"]))


def can_edit(db, user, request):
    if request["docstatus"] != 0:
        return False
    workflow = active_workflow(db, user["company_id"])
    state = workflow and workflow_state(db, user["company_id"], workflow["name"], request["workflow_state"])
    allowed = state["allow_edit"] if state else "requester"
    if user["role"] != allowed:
        return False
    return allowed != "requester" or request["owner"] == user["login"]


def list_requests(db, user):
    where, params = request_scope(user)
    return records(db, f"""SELECT r.* FROM material_request r WHERE {where}
        ORDER BY r.transaction_date DESC, r.name""", params)


def get_request(db, user, key):
    where, params = request_scope(user)
    return found(db.execute(f"SELECT r.* FROM material_request r WHERE {where} AND r.name=?",
                            (*params, key)).fetchone())


def request_items(db, company, key):
    return records(db, """SELECT l.*, i.name AS item_name,
        COALESCE(u.ordered_milli,0) AS ordered_milli,
        MAX(l.qty_milli-COALESCE(u.ordered_milli,0),0) AS remaining_milli
        FROM material_request_item l JOIN item i ON (i.company_id,i.code)=(l.company_id,l.item_code)
        LEFT JOIN order_usage u ON (u.company_id,u.material_request,u.material_request_item)=(l.company_id,l.parent,l.idx)
        WHERE l.company_id=? AND l.parent=? ORDER BY l.idx""", (company, key))


def request_version(db, company, key):
    return db.execute("""SELECT COALESCE(MAX(id),0) FROM audit_event
        WHERE company_id=? AND entity='material_request' AND record_id=?""", (company, key)).fetchone()[0]


def request_detail(db, user, key):
    request = dict(get_request(db, user, key))
    request["doctype"] = "Material Request"
    request["items"] = request_items(db, user["company_id"], key)
    request["version"] = request_version(db, request["company_id"], key)
    request["transitions"] = get_transitions(db, user, request)
    request["can_edit"] = can_edit(db, user, request)
    return request


def save_request(db, user, data, key=None):
    transaction_date = iso_date(data, "transaction_date")
    schedule_date = iso_date(data, "schedule_date")
    if schedule_date < transaction_date:
        raise DomainError("필요일은 요청일 이후여야 합니다.")
    request_type = data.get("material_request_type", "Purchase")
    if request_type not in REQUEST_TYPES:
        raise DomainError("material_request_type 값을 확인하세요.")
    company, plant, owner = scope(user)
    reason = text(data, "reason", 1000)
    items = rows(data, "items")
    if key is None:
        require_role(user, "requester")
        workflow = active_workflow(db, company)
        first = workflow and db.execute("""SELECT state FROM workflow_document_state
            WHERE company_id=? AND parent=? ORDER BY idx LIMIT 1""", (company, workflow["name"])).fetchone()
        state = first["state"] if first else "Draft"
        key = make_name(db, company, "Material Request")
        db.execute("""INSERT INTO material_request(company_id,name,plant_code,owner,material_request_type,
            transaction_date,schedule_date,reason,workflow_state) VALUES (?,?,?,?,?,?,?,?,?)""",
            (company, key, plant, owner, request_type, transaction_date, schedule_date, reason, state))
        before = None
    else:
        current = request_detail(db, user, key)
        if not current["can_edit"]:
            raise DomainError("현재 상태에서는 이 계정이 구매요청을 수정할 수 없습니다.", 409)
        if integer(data, "version", 0) != current["version"]:
            raise DomainError("다른 화면에서 요청이 변경됐습니다. 다시 열어 주세요.", 409)
        before = state = current["workflow_state"]
        db.execute(f"""UPDATE material_request SET material_request_type=?,transaction_date=?,schedule_date=?,
            reason=?,modified={NOW} WHERE company_id=? AND name=?""",
            (request_type, transaction_date, schedule_date, reason, company, key))
        db.execute("DELETE FROM material_request_item WHERE company_id=? AND parent=?", (company, key))
    for idx, line in enumerate(items, 1):
        item = text(line, "item_code")
        unit = db.execute("SELECT uom_code FROM item WHERE company_id=? AND code=?", (company, item)).fetchone()
        if not unit:
            raise DomainError("등록된 품목을 선택하세요.")
        quantity = require_quantity_unit(integer(line, "qty_milli"), unit["uom_code"])
        line_date = optional_date(line, "schedule_date", schedule_date)
        if line_date < transaction_date:
            raise DomainError("품목 필요일은 요청일 이후여야 합니다.")
        db.execute("INSERT INTO material_request_item VALUES (?,?,?,?,?,?,?)",
                   (company, key, idx, item, unit["uom_code"], quantity, line_date))
    audit(db, user, "material_request", key, before, state, "edited" if before else "registered")
    return request_detail(db, user, key)


def delete_request(db, user, key):
    current = request_detail(db, user, key)
    if not current["can_edit"]:
        raise DomainError("작성 중이거나 반려된 구매요청만 요청자가 삭제할 수 있습니다.", 409)
    db.execute("DELETE FROM material_request WHERE company_id=? AND name=?", (user["company_id"], key))
    audit(db, user, "material_request", key, current["workflow_state"], "Deleted", "deleted")
    return {"name": key, "deleted": True}


def linked_submitted(db, company, key):
    for table, child in CHILDREN.items():
        row = db.execute(f"""SELECT h.name FROM {child} c JOIN {table} h ON (h.company_id,h.name)=(c.company_id,c.parent)
            WHERE c.company_id=? AND c.material_request=? AND h.docstatus=1 LIMIT 1""", (company, key)).fetchone()
        if row:
            return row["name"]
    return None


def apply_workflow(db, user, key, action):
    request = get_request(db, user, key)
    company = user["company_id"]
    workflow = active_workflow(db, company)
    if workflow is None:
        raise DomainError("활성 워크플로가 없습니다.", 409)
    transition = db.execute("""SELECT * FROM workflow_transition
        WHERE company_id=? AND parent=? AND state=? AND action=?""",
        (company, workflow["name"], request["workflow_state"], action)).fetchone()
    if transition is None:
        raise DomainError(f"현재 상태({request['workflow_state']})에서 할 수 없는 작업입니다.", 409)
    if transition["allowed"] != user["role"] or (
        user["role"] == "requester" and request["owner"] != user["login"]
    ):
        raise DomainError("현재 계정에서 사용할 수 없는 작업입니다.", 403)
    target = workflow_state(db, company, workflow["name"], transition["next_state"])
    before, after = request["docstatus"], target["doc_status"]
    if (before, after) not in {(0, 0), (0, 1), (1, 1), (1, 2)}:
        raise DomainError("문서 상태를 되돌릴 수 없습니다.", 409)
    if after == 2:
        linked = linked_submitted(db, company, key)
        if linked:
            raise DomainError(f"제출된 연결 문서({linked})가 있어 취소할 수 없습니다.", 409)
    status = {0: "Draft", 1: "Pending" if before == 0 else request["status"], 2: "Cancelled"}[after]
    db.execute(f"""UPDATE material_request SET workflow_state=?,docstatus=?,status=?,modified={NOW}
        WHERE company_id=? AND name=?""", (target["state"], after, status, company, key))
    if after == 1:
        refresh_request_status(db, company, key)
    audit(db, user, "material_request", key, request["workflow_state"], target["state"], action)
    return request_detail(db, user, key)


def update_request_status(db, user, key, status):
    """ERPNext material_request.update_status: stop a submitted request or reopen a stopped one."""
    if user["role"] not in ("buyer", "approver"):
        raise DomainError("현재 계정에서 사용할 수 없는 작업입니다.", 403)
    request = get_request(db, user, key)
    if request["docstatus"] != 1:
        raise DomainError("제출된 구매요청만 중지하거나 다시 열 수 있습니다.", 409)
    if status == "Stopped":
        if request["status"] not in ("Pending", "Partially Ordered"):
            raise DomainError("진행 중인 구매요청만 중지할 수 있습니다.", 409)
        db.execute(f"UPDATE material_request SET status='Stopped',modified={NOW} WHERE company_id=? AND name=?",
                   (user["company_id"], key))
    elif status == "Submitted":
        if request["status"] != "Stopped":
            raise DomainError("중지된 구매요청만 다시 열 수 있습니다.", 409)
        db.execute(f"UPDATE material_request SET status='Pending',modified={NOW} WHERE company_id=? AND name=?",
                   (user["company_id"], key))
        refresh_request_status(db, user["company_id"], key)
    else:
        raise DomainError("status는 Stopped 또는 Submitted 입니다.")
    audit(db, user, "material_request", key, request["status"], status, "update_status")
    return request_detail(db, user, key)


def refresh_request_status(db, company, key):
    request = db.execute("SELECT docstatus,status FROM material_request WHERE company_id=? AND name=?",
                         (company, key)).fetchone()
    if request is None or request["docstatus"] != 1:
        return
    totals = db.execute("""SELECT SUM(l.qty_milli), SUM(MIN(l.qty_milli,COALESCE(u.ordered_milli,0)))
        FROM material_request_item l LEFT JOIN order_usage u
        ON (u.company_id,u.material_request,u.material_request_item)=(l.company_id,l.parent,l.idx)
        WHERE l.company_id=? AND l.parent=?""", (company, key)).fetchone()
    per_ordered = round(100 * (totals[1] or 0) / totals[0], 2) if totals[0] else 0
    status = request["status"] if request["status"] == "Stopped" else (
        "Ordered" if per_ordered >= 100 else "Partially Ordered" if per_ordered > 0 else "Pending")
    db.execute("""UPDATE material_request SET per_ordered=?,status=?
        WHERE company_id=? AND name=? AND (per_ordered<>? OR status<>?)""",
        (per_ordered, status, company, key, per_ordered, status))


def require_orderable(request):
    if request["docstatus"] != 1 or request["status"] not in ("Pending", "Partially Ordered"):
        raise DomainError(f"구매 승인되고 진행 중인 구매요청만 사용할 수 있습니다: {request['name']}", 409)


# ---------------------------------------------------------------- Request for Quotation

def get_rfq(db, user, name):
    return get_scoped(db, user, "request_for_quotation", name)


def rfq_detail(db, user, name):
    result = dict(get_rfq(db, user, name))
    company = user["company_id"]
    result["doctype"] = "Request for Quotation"
    result["items"] = records(db, """SELECT f.*, i.name AS item_name FROM request_for_quotation_item f
        JOIN item i ON (i.company_id,i.code)=(f.company_id,f.item_code)
        WHERE f.company_id=? AND f.parent=? ORDER BY f.idx""", (company, name))
    result["suppliers"] = records(db, """SELECT r.*, s.name AS supplier_name, c.email,
        CASE WHEN EXISTS (SELECT 1 FROM supplier_quotation q JOIN supplier_quotation_item l
            ON (l.company_id,l.parent)=(q.company_id,q.name)
            WHERE q.company_id=r.company_id AND q.supplier=r.supplier AND q.docstatus=1
              AND l.request_for_quotation=r.parent) THEN 'Received' ELSE 'Pending' END AS quote_status
        FROM rfq_supplier r JOIN supplier s ON (s.company_id,s.code)=(r.company_id,r.supplier)
        JOIN contact c ON (c.company_id,c.vendor,c.code)=(r.company_id,r.supplier,r.contact)
        WHERE r.company_id=? AND r.parent=? ORDER BY r.idx""", (company, name))
    result["material_requests"] = sorted({line["material_request"] for line in result["items"]})
    return result


def rfqs_for_request(db, user, key):
    get_request(db, user, key)
    where, params = document_scope(user, "request_for_quotation")
    return records(db, f"""SELECT h.* FROM request_for_quotation h WHERE {where} AND EXISTS (
        SELECT 1 FROM request_for_quotation_item c WHERE (c.company_id,c.parent)=(h.company_id,h.name)
        AND c.material_request=?) ORDER BY h.name""", (*params, key))


def write_rfq_children(db, user, name, data):
    company = user["company_id"]
    suppliers = unique([(text(row, "supplier"), text(row, "contact")) for row in rows(data, "suppliers")],
                       "suppliers")
    for idx, (supplier, contact) in enumerate(suppliers.items(), 1):
        if not db.execute("""SELECT 1 FROM supplier s JOIN contact c ON (c.company_id,c.vendor)=(s.company_id,s.code)
            WHERE s.company_id=? AND s.code=? AND s.active=1 AND c.code=?""", (company, supplier, contact)).fetchone():
            raise DomainError("활성 공급사와 담당자를 선택하세요.")
        db.execute("INSERT INTO rfq_supplier VALUES (?,?,?,?,?)", (company, name, idx, supplier, contact))
    sources = unique([((text(row, "material_request"), integer(row, "material_request_item")), row)
                      for row in rows(data, "items")], "items")
    for idx, ((request_name, request_idx), row) in enumerate(sources.items(), 1):
        require_orderable(get_request(db, user, request_name))
        source = next((line for line in request_items(db, company, request_name) if line["idx"] == request_idx), None)
        if source is None:
            raise DomainError("구매요청에 있는 품목 행을 선택하세요.")
        quantity = row.get("qty_milli", source["remaining_milli"] or source["qty_milli"])
        quantity = require_quantity_unit(integer({"qty_milli": quantity}, "qty_milli"), source["uom_code"])
        db.execute("INSERT INTO request_for_quotation_item VALUES (?,?,?,?,?,?,?,?,?)",
                   (company, name, idx, source["item_code"], source["uom_code"], quantity,
                    optional_date(row, "schedule_date", source["schedule_date"]), request_name, request_idx))


def create_rfq(db, user, data):
    require_role(user, "buyer")
    company, plant, owner = scope(user)
    submit = docstatus_value(data)
    message = data.get("message_for_supplier", "")
    if not isinstance(message, str) or len(message) > 2000:
        raise DomainError("message_for_supplier 값을 확인하세요.")
    name = make_name(db, company, "Request for Quotation")
    db.execute("""INSERT INTO request_for_quotation(company_id,name,plant_code,owner,transaction_date,currency,
        message_for_supplier) SELECT id,?,?,?,?,base_currency,? FROM company WHERE id=?""",
        (name, plant, owner, optional_date(data, "transaction_date", today()), message, company))
    write_rfq_children(db, user, name, data)
    audit(db, user, "request_for_quotation", name, None, "Draft", "created")
    if submit:
        set_rfq_docstatus(db, user, name, 1)
    return rfq_detail(db, user, name)


def set_rfq_docstatus(db, user, name, docstatus):
    company = user["company_id"]
    current = get_rfq(db, user, name)
    if (current["docstatus"], docstatus) not in {(0, 1), (1, 2)}:
        raise DomainError("문서 상태를 바꿀 수 없습니다.", 409)
    if docstatus == 1:
        for row in db.execute("""SELECT DISTINCT material_request FROM request_for_quotation_item
            WHERE company_id=? AND parent=?""", (company, name)).fetchall():
            require_orderable(get_request(db, user, row[0]))
    else:
        linked = db.execute("""SELECT q.name FROM supplier_quotation_item l JOIN supplier_quotation q
            ON (q.company_id,q.name)=(l.company_id,l.parent)
            WHERE l.company_id=? AND l.request_for_quotation=? AND q.docstatus=1 LIMIT 1""", (company, name)).fetchone()
        if linked:
            raise DomainError(f"제출된 공급사 견적({linked[0]})이 있어 취소할 수 없습니다.", 409)
    db.execute(f"UPDATE request_for_quotation SET docstatus=?,modified={NOW} WHERE company_id=? AND name=?",
               (docstatus, company, name))
    audit(db, user, "request_for_quotation", name, str(current["docstatus"]), str(docstatus),
          "submit" if docstatus == 1 else "cancel")


def update_rfq(db, user, name, data):
    require_role(user, "buyer")
    current = get_rfq(db, user, name)
    company = user["company_id"]
    fields = {"suppliers", "items", "message_for_supplier", "transaction_date"} & data.keys()
    if fields:
        if current["docstatus"] != 0:
            raise DomainError("제출된 문서는 수정할 수 없습니다. 취소 후 새로 작성하세요.", 409)
        merged = rfq_detail(db, user, name) | data
        message = merged.get("message_for_supplier") or ""
        if not isinstance(message, str) or len(message) > 2000:
            raise DomainError("message_for_supplier 값을 확인하세요.")
        db.execute(f"""UPDATE request_for_quotation SET transaction_date=?,message_for_supplier=?,modified={NOW}
            WHERE company_id=? AND name=?""", (iso_date(merged, "transaction_date"), message, company, name))
        db.execute("DELETE FROM rfq_supplier WHERE company_id=? AND parent=?", (company, name))
        db.execute("DELETE FROM request_for_quotation_item WHERE company_id=? AND parent=?", (company, name))
        write_rfq_children(db, user, name, merged)
    if "docstatus" in data:
        target = docstatus_value(data, (0, 1, 2))
        if target != current["docstatus"]:
            set_rfq_docstatus(db, user, name, target)
    return rfq_detail(db, user, name)


def delete_draft(db, user, table, name):
    require_role(user, "buyer")
    current = get_scoped(db, user, table, name)
    if current["docstatus"] != 0:
        raise DomainError("임시저장(Draft) 문서만 삭제할 수 있습니다.", 409)
    db.execute(f"DELETE FROM {table} WHERE company_id=? AND name=?", (user["company_id"], name))
    audit(db, user, table, name, "Draft", "Deleted", "deleted")
    return {"name": name, "deleted": True}


def create_rfq_for_request(db, user, key, data):
    """Desk shortcut, like ERPNext's make_request_for_quotation: every open row of one request, then submit."""
    company = user["company_id"]
    request = get_request(db, user, key)
    require_role(user, "buyer")
    require_orderable(request)
    items = [{"material_request": key, "material_request_item": line["idx"], "qty_milli": line["remaining_milli"]}
             for line in request_items(db, company, key) if line["remaining_milli"] > 0]
    return create_rfq(db, user, {"suppliers": data.get("suppliers"), "items": items, "docstatus": 1,
                                 "message_for_supplier": data.get("message_for_supplier", "")})


# ---------------------------------------------------------------- Supplier Quotation

def get_quote(db, user, name):
    return get_scoped(db, user, "supplier_quotation", name)


def quote_items(db, company, name):
    return records(db, """SELECT l.*, i.name AS item_name, COALESCE(u.ordered_milli,0) AS ordered_milli
        FROM supplier_quotation_item l JOIN item i ON (i.company_id,i.code)=(l.company_id,l.item_code)
        LEFT JOIN quotation_usage u ON (u.company_id,u.supplier_quotation,u.supplier_quotation_item)=(l.company_id,l.parent,l.idx)
        WHERE l.company_id=? AND l.parent=? ORDER BY l.idx""", (company, name))


def quote_detail(db, user, name):
    result = dict(get_quote(db, user, name))
    result["doctype"] = "Supplier Quotation"
    result["items"] = quote_items(db, user["company_id"], name)
    result["amended_to"] = (db.execute("SELECT name FROM supplier_quotation WHERE company_id=? AND amended_from=?",
                                       (user["company_id"], name)).fetchone() or [None])[0]
    return result


def quotes_for_rfq(db, user, rfq):
    get_rfq(db, user, rfq)
    where, params = document_scope(user, "supplier_quotation")
    names = [row[0] for row in db.execute(f"""SELECT h.name FROM supplier_quotation h WHERE {where} AND EXISTS (
        SELECT 1 FROM supplier_quotation_item c WHERE (c.company_id,c.parent)=(h.company_id,h.name)
        AND c.request_for_quotation=?) ORDER BY h.supplier,h.name""", (*params, rfq))]
    return [quote_detail(db, user, name) for name in names]


def quote_attachment(db, company, data):
    if "attachment" not in data:
        key = text(data, "attachment_id")
        if not db.execute("SELECT 1 FROM attachment WHERE company_id=? AND id=?", (company, key)).fetchone():
            raise DomainError("등록된 견적 첨부를 선택하세요.")
        return key
    source = data["attachment"]
    if not isinstance(source, dict) or data.get("attachment_id"):
        raise DomainError("견적 첨부를 하나만 지정하세요.")
    filename = text(source, "filename", 200)
    mime = text(source, "mime_type")
    try:
        content = base64.b64decode(text(source, "content_base64", 800000), validate=True)
    except (binascii.Error, ValueError):
        raise DomainError("견적 첨부의 Base64 형식이 올바르지 않습니다.") from None
    key = f"ATT-{db.execute('SELECT lower(hex(randomblob(16)))').fetchone()[0]}"
    db.execute("INSERT INTO attachment VALUES (?,?,?,?,?)", (company, key, filename, mime, content))
    return key


def amendment_name(db, company, original):
    root, depth = original, 1
    current = db.execute("SELECT amended_from FROM supplier_quotation WHERE company_id=? AND name=?",
                         (company, original)).fetchone()
    while current and current["amended_from"]:
        root, depth = current["amended_from"], depth + 1
        current = db.execute("SELECT amended_from FROM supplier_quotation WHERE company_id=? AND name=?",
                             (company, root)).fetchone()
    return f"{root}-{depth}"


def write_quote_items(db, user, name, supplier, data):
    company = user["company_id"]
    sources = unique([((text(row, "request_for_quotation"), integer(row, "request_for_quotation_item")), row)
                      for row in rows(data, "items")], "items")
    for idx, ((rfq, rfq_idx), row) in enumerate(sources.items(), 1):
        header = get_rfq(db, user, rfq)
        if header["docstatus"] != 1:
            raise DomainError(f"제출된 견적요청만 사용할 수 있습니다: {rfq}", 409)
        if not db.execute("SELECT 1 FROM rfq_supplier WHERE company_id=? AND parent=? AND supplier=?",
                          (company, rfq, supplier)).fetchone():
            raise DomainError("견적요청에 포함된 공급사를 선택하세요.")
        source = db.execute("""SELECT * FROM request_for_quotation_item WHERE company_id=? AND parent=? AND idx=?""",
                            (company, rfq, rfq_idx)).fetchone()
        if source is None:
            raise DomainError("견적요청에 있는 품목 행을 선택하세요.")
        quantity = require_quantity_unit(integer(row, "qty_milli"), source["uom_code"])
        db.execute("INSERT INTO supplier_quotation_item VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (company, name, idx, source["item_code"], source["uom_code"], quantity,
                    integer(row, "unit_minor", 0), integer(row, "tax_bp", 0, 10000), iso_date(row, "delivery_on"),
                    rfq, rfq_idx, source["material_request"], source["material_request_item"]))


def create_quote(db, user, data):
    require_role(user, "buyer")
    company, plant, owner = scope(user)
    submit = docstatus_value(data)
    supplier = require_supplier(db, company, text(data, "supplier"))
    external_number = text(data, "external_number")
    transaction_date = optional_date(data, "transaction_date", today())
    valid_till = iso_date(data, "valid_till")
    amended_from = data.get("amended_from")
    if amended_from is not None:
        original = get_quote(db, user, text(data, "amended_from"))
        if original["docstatus"] != 2:
            raise DomainError("취소된 공급사 견적만 수정본(Amend)을 만들 수 있습니다.", 409)
        if original["supplier"] != supplier:
            raise DomainError("수정본은 원래 견적과 같은 공급사여야 합니다.")
        if db.execute("SELECT 1 FROM supplier_quotation WHERE company_id=? AND amended_from=?",
                      (company, amended_from)).fetchone():
            raise DomainError("이미 수정본이 있는 견적입니다.", 409)
        name = amendment_name(db, company, amended_from)
    else:
        name = make_name(db, company, "Supplier Quotation")
    if db.execute("""SELECT 1 FROM supplier_quotation
        WHERE company_id=? AND supplier=? AND external_number=? AND docstatus<2""",
        (company, supplier, external_number)).fetchone():
        raise DomainError("이미 등록된 공급사 견적번호입니다.", 409)
    db.execute("""INSERT INTO supplier_quotation(company_id,name,plant_code,owner,supplier,transaction_date,
        valid_till,currency,external_number,attachment_id,amended_from)
        SELECT id,?,?,?,?,?,?,base_currency,?,?,? FROM company WHERE id=?""",
        (name, plant, owner, supplier, transaction_date, valid_till, external_number,
         quote_attachment(db, company, data), amended_from, company))
    write_quote_items(db, user, name, supplier, data)
    audit(db, user, "supplier_quotation", name, None, "Draft", f"amended from {amended_from}" if amended_from else "created")
    if submit:
        set_quote_docstatus(db, user, name, 1)
    return quote_detail(db, user, name)


def set_quote_docstatus(db, user, name, docstatus):
    company = user["company_id"]
    current = get_quote(db, user, name)
    if (current["docstatus"], docstatus) not in {(0, 1), (1, 2)}:
        raise DomainError("문서 상태를 바꿀 수 없습니다.", 409)
    if docstatus == 1:
        if current["valid_till"] < current["transaction_date"]:
            raise DomainError("유효기한은 견적일 이후여야 합니다.")
    else:
        linked = db.execute("""SELECT p.name FROM purchase_order_item l JOIN purchase_order p
            ON (p.company_id,p.name)=(l.company_id,l.parent)
            WHERE l.company_id=? AND l.supplier_quotation=? AND p.docstatus=1 LIMIT 1""", (company, name)).fetchone()
        if linked:
            raise DomainError(f"제출된 발주서({linked[0]})가 있어 취소할 수 없습니다.", 409)
    db.execute(f"UPDATE supplier_quotation SET docstatus=?,modified={NOW} WHERE company_id=? AND name=?",
               (docstatus, company, name))
    audit(db, user, "supplier_quotation", name, str(current["docstatus"]), str(docstatus),
          "submit" if docstatus == 1 else "cancel")


def update_quote(db, user, name, data):
    require_role(user, "buyer")
    current = get_quote(db, user, name)
    company = user["company_id"]
    fields = {"items", "external_number", "valid_till", "transaction_date"} & data.keys()
    if fields:
        if current["docstatus"] != 0:
            raise DomainError("제출된 문서는 수정할 수 없습니다. 취소 후 수정본(Amend)을 만드세요.", 409)
        merged = quote_detail(db, user, name) | data
        db.execute(f"""UPDATE supplier_quotation SET external_number=?,valid_till=?,transaction_date=?,modified={NOW}
            WHERE company_id=? AND name=?""", (text(merged, "external_number"), iso_date(merged, "valid_till"),
                                              iso_date(merged, "transaction_date"), company, name))
        db.execute("DELETE FROM supplier_quotation_item WHERE company_id=? AND parent=?", (company, name))
        write_quote_items(db, user, name, current["supplier"], merged)
    if "docstatus" in data:
        target = docstatus_value(data, (0, 1, 2))
        if target != current["docstatus"]:
            set_quote_docstatus(db, user, name, target)
    return quote_detail(db, user, name)


def register_quote(db, user, rfq, data):
    """Desk shortcut: key one supplier's reply to one RFQ and submit it."""
    items = [{**row, "request_for_quotation": rfq} if isinstance(row, dict) else row for row in rows(data, "items")]
    return create_quote(db, user, {**data, "items": items, "docstatus": 1})


def amend_quote(db, user, name, data):
    """Desk shortcut for Cancel -> Amend: cancel the submitted quotation (if needed) and submit its amendment."""
    original = get_quote(db, user, name)
    if original["docstatus"] == 1:
        set_quote_docstatus(db, user, name, 2)
    rfqs = db.execute("SELECT DISTINCT request_for_quotation FROM supplier_quotation_item WHERE company_id=? AND parent=?",
                      (user["company_id"], name)).fetchall()
    rfq = rfqs[0][0] if len(rfqs) == 1 else None
    items = [{**row, "request_for_quotation": row.get("request_for_quotation", rfq)} if isinstance(row, dict) else row
             for row in rows(data, "items")]
    return create_quote(db, user, {"attachment_id": original["attachment_id"], **data, "items": items,
                                   "supplier": original["supplier"], "amended_from": name, "docstatus": 1})


# ---------------------------------------------------------------- Purchase Order

def get_order(db, user, name):
    return get_scoped(db, user, "purchase_order", name)


def order_detail(db, user, name):
    result = dict(get_order(db, user, name))
    result["doctype"] = "Purchase Order"
    result["items"] = records(db, """SELECT l.*, l.net_minor+l.tax_minor AS gross_minor, i.name AS item_name
        FROM purchase_order_item l JOIN item i ON (i.company_id,i.code)=(l.company_id,l.item_code)
        WHERE l.company_id=? AND l.parent=? ORDER BY l.idx""", (user["company_id"], name))
    result["total_minor"] = sum(line["gross_minor"] for line in result["items"])
    result["supplier_quotations"] = sorted({line["supplier_quotation"] for line in result["items"]})
    result["material_requests"] = sorted({line["material_request"] for line in result["items"]})
    result["request_for_quotations"] = [row[0] for row in db.execute("""SELECT DISTINCT q.request_for_quotation
        FROM purchase_order_item l JOIN supplier_quotation_item q
        ON (q.company_id,q.parent,q.idx)=(l.company_id,l.supplier_quotation,l.supplier_quotation_item)
        WHERE l.company_id=? AND l.parent=? ORDER BY 1""", (user["company_id"], name))]
    return result


def orders_for_request(db, user, key):
    get_request(db, user, key)
    where, params = document_scope(user, "purchase_order")
    names = [row[0] for row in db.execute(f"""SELECT h.name FROM purchase_order h WHERE {where} AND EXISTS (
        SELECT 1 FROM purchase_order_item c WHERE (c.company_id,c.parent)=(h.company_id,h.name)
        AND c.material_request=?) ORDER BY h.name""", (*params, key))]
    return [order_detail(db, user, name) for name in names]


def write_order_items(db, user, name, supplier, data):
    company = user["company_id"]
    sources = unique([((text(row, "supplier_quotation"), integer(row, "supplier_quotation_item")), row)
                      for row in rows(data, "items")], "items")
    for idx, ((quote, quote_idx), row) in enumerate(sources.items(), 1):
        header = get_quote(db, user, quote)
        if header["docstatus"] != 1:
            raise DomainError(f"제출된 공급사 견적만 발주할 수 있습니다: {quote}", 409)
        if header["supplier"] != supplier:
            raise DomainError("한 발주서에는 같은 공급사의 견적만 넣을 수 있습니다.")
        source = db.execute("SELECT * FROM supplier_quotation_item WHERE company_id=? AND parent=? AND idx=?",
                            (company, quote, quote_idx)).fetchone()
        if source is None:
            raise DomainError("견적에 있는 품목 행을 선택하세요.")
        quantity = require_quantity_unit(integer(row, "qty_milli"), source["uom_code"])
        db.execute("""INSERT INTO purchase_order_item(company_id,parent,idx,item_code,uom_code,qty_milli,unit_minor,
            tax_bp,schedule_date,supplier_quotation,supplier_quotation_item,material_request,material_request_item)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (company, name, idx, source["item_code"], source["uom_code"], quantity, source["unit_minor"],
             source["tax_bp"], optional_date(row, "schedule_date", source["delivery_on"]), quote, quote_idx,
             source["material_request"], source["material_request_item"]))


def create_order(db, user, data):
    require_role(user, "buyer")
    company, plant, owner = scope(user)
    submit = docstatus_value(data)
    items = rows(data, "items")
    supplier = data.get("supplier")
    if supplier is None:
        supplier = get_quote(db, user, text(items[0], "supplier_quotation"))["supplier"]
    supplier = require_supplier(db, company, text({"supplier": supplier}, "supplier"))
    name = make_name(db, company, "Purchase Order")
    db.execute("""INSERT INTO purchase_order(company_id,name,plant_code,owner,supplier,transaction_date,currency,ship_to)
        SELECT c.id,?,?,?,?,?,c.base_currency,p.ship_to FROM company c JOIN plant p ON p.company_id=c.id AND p.code=?
        WHERE c.id=?""", (name, plant, owner, supplier, optional_date(data, "transaction_date", today()), plant, company))
    write_order_items(db, user, name, supplier, data)
    audit(db, user, "purchase_order", name, None, "Draft", "created")
    if submit:
        set_order_docstatus(db, user, name, 1)
    return order_detail(db, user, name)


def validate_order_quantities(db, user, name):
    company = user["company_id"]
    lines = records(db, "SELECT * FROM purchase_order_item WHERE company_id=? AND parent=?", (company, name))
    by_request, by_quote = {}, {}
    for line in lines:
        key = (line["material_request"], line["material_request_item"])
        by_request[key] = by_request.get(key, 0) + line["qty_milli"]
        key = (line["supplier_quotation"], line["supplier_quotation_item"])
        by_quote[key] = by_quote.get(key, 0) + line["qty_milli"]
    for (request_name, request_idx), quantity in by_request.items():
        require_orderable(get_request(db, user, request_name))
        source = next(line for line in request_items(db, company, request_name) if line["idx"] == request_idx)
        if quantity > source["remaining_milli"]:
            raise DomainError(f"구매요청 잔량을 초과했습니다: {request_name} / {request_idx}", 409)
    for (quote, quote_idx), quantity in by_quote.items():
        header = get_quote(db, user, quote)
        if header["docstatus"] != 1 or header["valid_till"] < today():
            raise DomainError(f"유효한 제출 견적만 발주할 수 있습니다: {quote}", 409)
        source = next(line for line in quote_items(db, company, quote) if line["idx"] == quote_idx)
        if quantity > source["qty_milli"] - source["ordered_milli"]:
            raise DomainError(f"견적 잔량을 초과했습니다: {quote} / {quote_idx}", 409)
    return {line["material_request"] for line in lines}


def set_order_docstatus(db, user, name, docstatus):
    company = user["company_id"]
    current = get_order(db, user, name)
    if (current["docstatus"], docstatus) not in {(0, 1), (1, 2)}:
        raise DomainError("문서 상태를 바꿀 수 없습니다.", 409)
    requests = (validate_order_quantities(db, user, name) if docstatus == 1 else
                {row[0] for row in db.execute("SELECT material_request FROM purchase_order_item WHERE company_id=? AND parent=?",
                                              (company, name))})
    status = "To Receive and Bill" if docstatus == 1 else "Cancelled"
    db.execute(f"UPDATE purchase_order SET docstatus=?,status=?,modified={NOW} WHERE company_id=? AND name=?",
               (docstatus, status, company, name))
    for request_name in requests:
        refresh_request_status(db, company, request_name)
        touch(db, "material_request", company, request_name)
    audit(db, user, "purchase_order", name, current["status"], status, "submit" if docstatus == 1 else "cancel")


def update_order(db, user, name, data):
    require_role(user, "buyer")
    current = get_order(db, user, name)
    company = user["company_id"]
    if {"items", "transaction_date"} & data.keys():
        if current["docstatus"] != 0:
            raise DomainError("제출된 문서는 수정할 수 없습니다. 취소 후 새로 작성하세요.", 409)
        merged = order_detail(db, user, name) | data
        db.execute(f"UPDATE purchase_order SET transaction_date=?,modified={NOW} WHERE company_id=? AND name=?",
                   (iso_date(merged, "transaction_date"), company, name))
        db.execute("DELETE FROM purchase_order_item WHERE company_id=? AND parent=?", (company, name))
        write_order_items(db, user, name, current["supplier"], merged)
    if "docstatus" in data:
        target = docstatus_value(data, (0, 1, 2))
        if target != current["docstatus"]:
            set_order_docstatus(db, user, name, target)
    return order_detail(db, user, name)


def update_order_status(db, user, name, status):
    """ERPNext purchase_order.update_status: hold, close or resume a submitted order."""
    require_role(user, "buyer")
    current = get_order(db, user, name)
    allowed = {"On Hold": {"To Receive and Bill"}, "Closed": {"To Receive and Bill", "On Hold"},
               "To Receive and Bill": {"On Hold", "Closed"}}
    if current["docstatus"] != 1 or current["status"] not in allowed.get(status, set()):
        raise DomainError("현재 발주 상태에서 바꿀 수 없는 상태입니다.", 409)
    db.execute(f"UPDATE purchase_order SET status=?,modified={NOW} WHERE company_id=? AND name=?",
               (status, user["company_id"], name))
    audit(db, user, "purchase_order", name, current["status"], status, "update_status")
    return order_detail(db, user, name)


def issue_order(db, user, data):
    """Desk shortcut: order chosen rows of one supplier quotation and submit, like make_purchase_order + submit."""
    quote = text(data, "supplier_quotation")
    items = [{**row, "supplier_quotation": quote} if isinstance(row, dict) else row for row in rows(data, "items")]
    return create_order(db, user, {"items": items, "docstatus": 1})


# ---------------------------------------------------------------- desk lists

DOCUMENT_LISTS = {
    "rfqs": ("request_for_quotation", """h.name, h.name AS rfq, h.currency, h.docstatus, h.transaction_date,
        (SELECT count(*) FROM rfq_supplier s WHERE s.company_id=h.company_id AND s.parent=h.name) AS supplier_count,
        (SELECT MIN(c.material_request) FROM request_for_quotation_item c WHERE (c.company_id,c.parent)=(h.company_id,h.name)) AS request_name"""),
    "quotes": ("supplier_quotation", """h.name, h.supplier, h.external_number, h.valid_till, h.docstatus,
        h.amended_from, h.transaction_date,
        (SELECT MIN(c.request_for_quotation) FROM supplier_quotation_item c WHERE (c.company_id,c.parent)=(h.company_id,h.name)) AS rfq,
        (SELECT MIN(c.material_request) FROM supplier_quotation_item c WHERE (c.company_id,c.parent)=(h.company_id,h.name)) AS request_name"""),
    "orders": ("purchase_order", """h.name, h.supplier, h.status, h.docstatus, h.currency, h.transaction_date,
        (SELECT COALESCE(SUM(l.net_minor+l.tax_minor),0) FROM purchase_order_item l WHERE (l.company_id,l.parent)=(h.company_id,h.name)) AS total_minor,
        (SELECT MIN(c.supplier_quotation) FROM purchase_order_item c WHERE (c.company_id,c.parent)=(h.company_id,h.name)) AS quote,
        (SELECT MIN(q.request_for_quotation) FROM purchase_order_item c JOIN supplier_quotation_item q
            ON (q.company_id,q.parent,q.idx)=(c.company_id,c.supplier_quotation,c.supplier_quotation_item)
            WHERE (c.company_id,c.parent)=(h.company_id,h.name)) AS rfq,
        (SELECT MIN(c.material_request) FROM purchase_order_item c WHERE (c.company_id,c.parent)=(h.company_id,h.name)) AS request_name"""),
}


def document_list(db, user, category):
    if category not in DOCUMENT_LISTS:
        raise DomainError("문서 유형을 찾을 수 없습니다.", 404)
    table, projection = DOCUMENT_LISTS[category]
    where, params = document_scope(user, table)
    visible = {row["name"] for row in list_requests(db, user)}
    result = records(db, f"""SELECT {projection},
        (SELECT group_concat(DISTINCT c.material_request) FROM {CHILDREN[table]} c
         WHERE (c.company_id,c.parent)=(h.company_id,h.name)) AS material_requests
        FROM {table} h WHERE {where} ORDER BY h.transaction_date DESC, h.name DESC""", params)
    for row in result:
        names = sorted((row["material_requests"] or "").split(","))
        row["material_requests"] = names
        row["request_name"] = next((name for name in names if name in visible), names[0] if names else None)
    return result
