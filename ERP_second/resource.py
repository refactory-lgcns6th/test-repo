"""Frappe-style REST API (/api/resource and /api/method) over the buying documents.

This is the general integration surface any external system uses, the same way it would talk to ERPNext.
Nothing here is specific to one client.
"""
import json
import re
from urllib.parse import parse_qs

if __package__:
    from . import purchasing as erp
else:
    import purchasing as erp

DOCTYPES = {
    "Material Request": {"table": "material_request", "get": erp.request_detail, "create": erp.save_request,
                         "child": "Material Request Item", "child_table": "material_request_item"},
    "Request for Quotation": {"table": "request_for_quotation", "get": erp.rfq_detail, "create": erp.create_rfq,
                              "update": erp.update_rfq, "child": "Request for Quotation Item",
                              "child_table": "request_for_quotation_item"},
    "Supplier Quotation": {"table": "supplier_quotation", "get": erp.quote_detail, "create": erp.create_quote,
                           "update": erp.update_quote, "child": "Supplier Quotation Item",
                           "child_table": "supplier_quotation_item"},
    "Purchase Order": {"table": "purchase_order", "get": erp.order_detail, "create": erp.create_order,
                       "update": erp.update_order, "child": "Purchase Order Item",
                       "child_table": "purchase_order_item"},
}
MASTERS = {
    "Supplier": ("""SELECT code AS name, name AS supplier_name, active AS enabled FROM supplier WHERE company_id=?""", ),
    "Item": ("""SELECT code AS name, name AS item_name, specification, uom_code AS stock_uom FROM item WHERE company_id=?""", ),
}
OPERATORS = {
    "=": lambda a, b: a == b, "!=": lambda a, b: a != b, ">": lambda a, b: a is not None and a > b,
    "<": lambda a, b: a is not None and a < b, ">=": lambda a, b: a is not None and a >= b,
    "<=": lambda a, b: a is not None and a <= b,
    "like": lambda a, b: a is not None and like(str(a), str(b)),
    "in": lambda a, b: a in b, "not in": lambda a, b: a not in b,
    "is": lambda a, b: (a not in (None, "")) == (b == "set"),
}


def like(value, pattern):
    return re.fullmatch(re.escape(pattern).replace("%", ".*").replace("_", "."), value, re.IGNORECASE) is not None


def json_arg(args, key, default):
    if key not in args:
        return default
    try:
        return json.loads(args[key])
    except ValueError:
        raise erp.DomainError(f"{key} 값은 JSON이어야 합니다.") from None


def query_args(query):
    try:
        parsed = parse_qs(query, keep_blank_values=True, max_num_fields=20, strict_parsing=bool(query))
    except ValueError:
        raise erp.DomainError("조회 조건을 확인해 주세요.") from None
    if any(len(values) != 1 for values in parsed.values()):
        raise erp.DomainError("같은 조회 조건을 두 번 쓸 수 없습니다.")
    return {key: values[0] for key, values in parsed.items()}


def doctype_meta(doctype):
    meta = DOCTYPES.get(doctype)
    if meta is None and doctype not in MASTERS:
        raise erp.DomainError(f"DocType {doctype} 를 찾을 수 없습니다.", 404)
    return meta


def header_rows(db, user, doctype):
    if doctype in MASTERS:
        return erp.records(db, MASTERS[doctype][0], (user["company_id"],))
    if doctype == "Material Request":
        return erp.list_requests(db, user)
    table = DOCTYPES[doctype]["table"]
    where, params = erp.document_scope(user, table)
    return erp.records(db, f"SELECT h.* FROM {table} h WHERE {where}", params)


def normalize_filters(value):
    if isinstance(value, dict):
        value = [[key, *(item if isinstance(item, list) else ["=", item])] for key, item in value.items()]
    if not isinstance(value, list) or not all(isinstance(item, list) and len(item) in (3, 4) for item in value):
        raise erp.DomainError("filters 는 [[필드, 연산자, 값], ...] 또는 {필드: 값} 형식입니다.")
    result = []
    for item in value:
        child, field, operator, operand = item if len(item) == 4 else (None, *item)
        if operator not in OPERATORS:
            raise erp.DomainError(f"지원하지 않는 연산자입니다: {operator}")
        if operator in ("in", "not in") and isinstance(operand, str):
            operand = [part.strip() for part in operand.split(",")]
        result.append((child, field, operator, operand))
    return result


def matches(db, user, doctype, row, filters):
    for child, field, operator, operand in filters:
        if child is not None and child != doctype:
            meta = DOCTYPES.get(doctype)
            if meta is None or child != meta["child"]:
                raise erp.DomainError(f"{doctype} 에 없는 하위 표입니다: {child}")
            values = [dict(line).get(field) for line in db.execute(
                f"SELECT * FROM {meta['child_table']} WHERE company_id=? AND parent=?",
                (user["company_id"], row["name"]))]
            if not any(OPERATORS[operator](value, operand) for value in values):
                return False
        else:
            if field not in row:
                raise erp.DomainError(f"{doctype} 에 없는 필드입니다: {field}")
            if not OPERATORS[operator](row[field], operand):
                return False
    return True


def list_documents(db, user, doctype, query):
    doctype_meta(doctype)
    args = query_args(query)
    unknown = args.keys() - {"fields", "filters", "or_filters", "order_by", "limit_start", "limit_page_length",
                             "limit"}
    if unknown:
        raise erp.DomainError(f"지원하지 않는 조회 조건입니다: {', '.join(sorted(unknown))}")
    fields = json_arg(args, "fields", ["name"])
    filters = normalize_filters(json_arg(args, "filters", []))
    or_filters = normalize_filters(json_arg(args, "or_filters", []))
    try:
        start = int(args.get("limit_start", 0))
        length = int(args.get("limit_page_length", args.get("limit", 20)))
    except ValueError:
        raise erp.DomainError("limit_start, limit_page_length 는 정수입니다.") from None
    if start < 0 or length < 0 or length > 500:
        raise erp.DomainError("limit_page_length 는 0~500 입니다. 0 은 500 개를 뜻합니다.")
    rows = [row for row in header_rows(db, user, doctype)
            if matches(db, user, doctype, row, filters)
            and (not or_filters or any(matches(db, user, doctype, row, [one]) for one in or_filters))]
    order = args.get("order_by", "modified desc").split()
    key = order[0] if order else "modified"
    descending = len(order) > 1 and order[1].lower() == "desc"
    if rows and key not in rows[0]:
        key, descending = "name", False
    rows.sort(key=lambda row: (row.get(key) is None, row.get(key)), reverse=descending)
    rows = rows[start:start + (length or 500)]
    if fields != ["*"]:
        if not isinstance(fields, list) or not all(isinstance(field, str) for field in fields):
            raise erp.DomainError("fields 는 문자열 목록입니다.")
        missing = [field for field in fields if rows and field not in rows[0]]
        if missing:
            raise erp.DomainError(f"{doctype} 에 없는 필드입니다: {', '.join(missing)}")
        rows = [{field: row.get(field) for field in fields} for row in rows]
    return {"data": rows}


def decorate(doc):
    meta = DOCTYPES[doc["doctype"]]
    for line in doc.get("items", []):
        line.update(doctype=meta["child"], parenttype=doc["doctype"], parentfield="items")
    for line in doc.get("suppliers", []):
        line.update(doctype="Request for Quotation Supplier", parenttype=doc["doctype"], parentfield="suppliers")
    return doc


def get_document(db, user, doctype, name):
    meta = doctype_meta(doctype)
    if meta is None:
        row = next((row for row in header_rows(db, user, doctype) if row["name"] == name), None)
        return {"data": erp.found(row)}
    return {"data": decorate(meta["get"](db, user, name))}


def insert_document(db, user, doctype, data):
    meta = doctype_meta(doctype)
    if meta is None:
        raise erp.DomainError(f"{doctype} 은(는) 이 API에서 읽기 전용입니다.", 403)
    if data.get("doctype", doctype) != doctype:
        raise erp.DomainError("본문의 doctype 이 주소와 다릅니다.")
    if doctype == "Material Request":
        if data.get("docstatus", 0) != 0:
            raise erp.DomainError("구매요청은 워크플로로 제출합니다. apply_workflow 를 사용하세요.", 409)
        return {"data": decorate(erp.save_request(db, user, data))}
    return {"data": decorate(meta["create"](db, user, data))}


def update_document(db, user, doctype, name, data):
    meta = doctype_meta(doctype)
    if meta is None:
        raise erp.DomainError(f"{doctype} 은(는) 이 API에서 읽기 전용입니다.", 403)
    if doctype == "Material Request":
        if "docstatus" in data or "workflow_state" in data:
            raise erp.DomainError("구매요청 상태는 워크플로로만 바꿉니다. apply_workflow 를 사용하세요.", 409)
        current = erp.request_detail(db, user, name)
        merged = {key: current[key] for key in ("transaction_date", "schedule_date", "reason",
                                                 "material_request_type", "items", "version")} | data
        return {"data": decorate(erp.save_request(db, user, merged, name))}
    return {"data": decorate(meta["update"](db, user, name, data))}


def delete_document(db, user, doctype, name):
    meta = doctype_meta(doctype)
    if meta is None:
        raise erp.DomainError(f"{doctype} 은(는) 이 API에서 읽기 전용입니다.", 403)
    if doctype == "Material Request":
        erp.delete_request(db, user, name)
    else:
        erp.delete_draft(db, user, meta["table"], name)
    return {"message": "ok"}


def mapped_rfq(db, user, source_name):
    request = erp.get_request(db, user, source_name)
    erp.require_orderable(request)
    items = [{"item_code": line["item_code"], "uom_code": line["uom_code"], "qty_milli": line["remaining_milli"],
              "schedule_date": line["schedule_date"], "material_request": source_name,
              "material_request_item": line["idx"]}
             for line in erp.request_items(db, user["company_id"], source_name) if line["remaining_milli"] > 0]
    return {"doctype": "Request for Quotation", "docstatus": 0, "transaction_date": erp.today(),
            "suppliers": [], "items": items}


def mapped_order(db, user, source_name):
    quote = erp.quote_detail(db, user, source_name)
    if quote["docstatus"] != 1:
        raise erp.DomainError("제출된 공급사 견적에서만 발주서를 만들 수 있습니다.", 409)
    company = user["company_id"]
    items = []
    for line in quote["items"]:
        request = next(row for row in erp.request_items(db, company, line["material_request"])
                       if row["idx"] == line["material_request_item"])
        quantity = min(line["qty_milli"] - line["ordered_milli"], request["remaining_milli"])
        if quantity > 0:
            items.append({"item_code": line["item_code"], "uom_code": line["uom_code"], "qty_milli": quantity,
                          "unit_minor": line["unit_minor"], "tax_bp": line["tax_bp"],
                          "schedule_date": line["delivery_on"], "supplier_quotation": source_name,
                          "supplier_quotation_item": line["idx"], "material_request": line["material_request"],
                          "material_request_item": line["material_request_item"]})
    return {"doctype": "Purchase Order", "docstatus": 0, "supplier": quote["supplier"],
            "transaction_date": erp.today(), "items": items}


def doc_reference(data):
    doc = data.get("doc")
    if isinstance(doc, str):
        try:
            doc = json.loads(doc)
        except ValueError:
            doc = None
    if not isinstance(doc, dict):
        raise erp.DomainError("doc 는 {doctype, name} 객체입니다.")
    return erp.text(doc, "doctype"), erp.text(doc, "name")


def call_method(db, user, method, data, *, write):
    """Whitelisted methods with the same names and arguments as Frappe/ERPNext."""
    if method == "frappe.auth.get_logged_user":
        return {"message": user["login"]}
    if method == "frappe.model.workflow.get_transitions":
        doctype, name = doc_reference(data)
        if doctype != "Material Request":
            return {"message": []}
        return {"message": erp.get_transitions(db, user, erp.get_request(db, user, name))}
    if method == "erpnext.stock.doctype.material_request.material_request.make_request_for_quotation":
        return {"message": mapped_rfq(db, user, erp.text(data, "source_name"))}
    if method == "erpnext.buying.doctype.supplier_quotation.supplier_quotation.make_purchase_order":
        return {"message": mapped_order(db, user, erp.text(data, "source_name"))}
    if not write:
        if method in WRITE_METHODS:
            raise erp.DomainError("이 메서드는 POST 로 호출합니다.", 405)
        raise erp.DomainError(f"메서드를 찾을 수 없습니다: {method}", 404)
    if method == "frappe.model.workflow.apply_workflow":
        doctype, name = doc_reference(data)
        if doctype != "Material Request":
            raise erp.DomainError(f"{doctype} 에는 활성 워크플로가 없습니다.", 409)
        return {"message": decorate(erp.apply_workflow(db, user, name, erp.text(data, "action")))}
    if method == "erpnext.stock.doctype.material_request.material_request.update_status":
        return {"message": decorate(erp.update_request_status(db, user, erp.text(data, "name"),
                                                              erp.text(data, "status")))}
    if method == "erpnext.buying.doctype.purchase_order.purchase_order.update_status":
        return {"message": decorate(erp.update_order_status(db, user, erp.text(data, "name"),
                                                            erp.text(data, "status")))}
    raise erp.DomainError(f"메서드를 찾을 수 없습니다: {method}", 404)


WRITE_METHODS = {
    "frappe.model.workflow.apply_workflow",
    "erpnext.stock.doctype.material_request.material_request.update_status",
    "erpnext.buying.doctype.purchase_order.purchase_order.update_status",
}
