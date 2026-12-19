"""VDF디스플레이 구매 서비스. 원형은 Odoo 18 구매 앱과 OCA purchase_request·purchase_request_tier_validation(18.0).

구매요청(OCA purchase.request: draft → to_approve → approved) → 단계 승인 두 개(tier.review: 요청 부서 팀장 → 구매팀)
→ RFQ = 공급사별 purchase.order(draft → sent). 같은 요구로 여러 공급사에 보낸 RFQ 는 대안(alternative_group)으로 묶는다.
→ 공급사 회신은 그 RFQ 의 행에 단가·납기로 적는다(별도 견적 문서 없음) → 대안 비교(Compare Product Lines)와 품목별 Choose
→ 발주 확정(Confirm Order): 금액이 회사 기준 이상이면 to approve 로 가서 구매팀 승인자가 승인하고, 나머지 대안은 취소하거나 남긴다
→ 발주(purchase) → 잠금(done).
구매요청과 RFQ 는 품목 단위로 연결된다: 구매요청 하나를 여러 RFQ 로 나누거나, 여러 구매요청의 품목을 RFQ 하나로 묶을 수 있다.
외부 시스템은 직원 한 명의 API 키로 들어와 그 직원의 역할만큼만 한다(gateway). 이 서비스는 어떤 외부 시스템도 따로 알지 않는다.
"""
import base64
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode

from vdf.common import SEED_ENV, URLS, User, db_env, master, require_role, resolve_user
from vdf.purchase import policy
from kit.events import consume, emit, start_relay
from kit.web import App, HttpError, Store, call, need, one, qty, rows

store = Store(db_env("purchase"), Path(__file__).parent, "vdf-purchase.sqlite3", SEED_ENV)
app = App("vdf-purchase")
app.on_startup(store.init)
app.on_startup(lambda: start_relay(store))

PR_STATE = {"draft": "초안", "to_approve": "승인 대기", "approved": "승인 완료", "rejected": "반려", "done": "완료"}
PO_STATE = {"draft": "RFQ", "sent": "RFQ 보냄", "to approve": "승인 대기", "purchase": "발주", "done": "잠김", "cancel": "취소"}
OPEN_RFQ = ("draft", "sent")
ORDERED = ("to approve", "purchase", "done")  # 구매요청 잔량에서 빼는 상태: 승인 대기도 같이 막아 이중 발주를 막는다
TIERS = [(1, "요청 부서 팀장 승인", "dept_code"), (2, "구매팀 승인", "purchasing_dept")]
MAX_FILE = 4 * 1024 * 1024


# ---------- 공통 ----------
def pr_id(key: str) -> int:
    raw = str(key).upper().removeprefix("PR-")
    if not raw.isdigit():
        raise HttpError(404, "요청을 찾을 수 없습니다.")
    return int(raw)


def pr_key(i: int) -> str:
    return f"PR-{i}"


def to_milli(d: dict, qty_key: str, milli_key: str, default=None):
    """사람이 읽는 수량(qty_key) 또는 1/1000 정수(milli_key)를 1/1000 정수로."""
    if d.get(milli_key) is not None:
        return int(d[milli_key])
    if d.get(qty_key) in (None, ""):
        return default
    return int(round(float(d[qty_key]) * 1000))


def audit(c, user: User, entity: str, record: str, before, after, reason: str):
    c.execute("INSERT INTO audit_event(company_id,plant_code,actor,entity,record_id,before_state,after_state,reason) VALUES (?,?,?,?,?,?,?,?)",
              (user.company, user.plant, user.login, entity, record, before, after, reason))


def history_of(c, company: str, entity: str, record: str) -> list[dict]:
    return rows(c.execute("SELECT actor, before_state, after_state, reason, happened_at FROM audit_event WHERE company_id=? AND entity=? AND record_id=? ORDER BY id",
                          (company, entity, record)))


def load_pr(c, user: User, key: str) -> dict:
    """회사·사업장이 같아야 연다. 범위 밖이면 존재 여부도 알려 주지 않고 404. 요청자는 자기 요청만."""
    pr = one(c.execute("SELECT * FROM purchase_request WHERE id=? AND company_id=? AND plant_code=?",
                       (pr_id(key), user.company, user.plant)))
    if not pr or (user.role == "requester" and pr["requested_by"] != user.login):
        raise HttpError(404, "요청을 찾을 수 없습니다.")
    return pr


def load_order(c, user: User, order_id) -> dict:
    o = one(c.execute("SELECT * FROM purchase_order WHERE id=? AND company_id=? AND plant_code=?",
                      (int(order_id) if str(order_id).isdigit() else -1, user.company, user.plant)))
    if not o:
        raise HttpError(404, "문서를 찾을 수 없습니다.")
    return o


def item_info(company: str, code: str) -> dict:
    status, it = master(f"/internal/items/{company}/{code}")
    if status != 200:
        raise HttpError(400, f"등록되지 않은 품목입니다: {code}")
    return it


def plant_info(user: User) -> dict:
    st, plant = master(f"/internal/plants/{user.company}/{user.plant}")
    return plant if st == 200 else {}


def attrs_of(c, company: str, order_id: int, kind: str) -> dict:
    """유형별 항목을 {line_no: {항목: 값}} 으로. line_no 0 = 머리."""
    out: dict = {}
    for r in c.execute("SELECT line_no, field, value FROM order_attr WHERE company_id=? AND order_id=? AND kind=?", (company, order_id, kind)):
        out.setdefault(r["line_no"], {})[r["field"]] = r["value"]
    return out


def put_attrs(c, company: str, order_id: int, line_no: int, kind: str, values: dict):
    c.executemany("INSERT INTO order_attr(company_id,order_id,line_no,kind,field,value) VALUES (?,?,?,?,?,?)",
                  [(company, order_id, line_no, kind, k, v) for k, v in values.items()])


def add_files(c, user: User, owner: str, owner_id: int, files, line_no: int = 0):
    """첨부를 base64 JSON 으로 받는다. 파일 하나 4MB 까지."""
    for f in files or []:
        filename, mime, content = need(f, "filename", "mime_type", "content_base64")
        try:
            blob = base64.b64decode(content, validate=True)
        except ValueError:
            raise HttpError(400, f"첨부 {filename}: content_base64 가 올바르지 않습니다.")
        if len(blob) > MAX_FILE:
            raise HttpError(413, f"첨부 {filename}: 파일 하나에 4MB까지 올릴 수 있습니다.")
        c.execute("INSERT INTO attachment(company_id,plant_code,owner,owner_id,line_no,filename,mime_type,content,uploaded_by) VALUES (?,?,?,?,?,?,?,?,?)",
                  (user.company, user.plant, owner, owner_id, line_no, filename, mime, blob, user.login))


def files_of(c, company: str, owner: str, owner_id: int) -> list[dict]:
    return rows(c.execute("SELECT id, line_no, filename, mime_type, bytes, uploaded_by, uploaded_at FROM attachment "
                          "WHERE company_id=? AND owner=? AND owner_id=? ORDER BY line_no, id", (company, owner, owner_id)))


def pr_lines(c, company: str, rid: int, exclude_order: int | None = None) -> list[dict]:
    lines = rows(c.execute(
        "SELECT line_no, product_code, item_name, specification, uom_code, qty_milli AS requested_milli, need_by, equipment, note "
        "FROM purchase_request_line WHERE company_id=? AND request_id=? ORDER BY line_no", (company, rid)))
    for ln in lines:
        sql = ("SELECT COALESCE(SUM(l.qty_milli),0) FROM purchase_order_line l JOIN purchase_order h ON h.company_id=l.company_id AND h.id=l.order_id "
               f"WHERE h.state IN ({','.join('?' * len(ORDERED))}) AND l.company_id=? AND l.request_id=? AND l.request_idx=?")
        args = [*ORDERED, company, rid, ln["line_no"]]
        if exclude_order is not None:
            sql += " AND l.order_id<>?"; args.append(exclude_order)
        ln["ordered_milli"] = c.execute(sql, args).fetchone()[0]
        ln["remaining_milli"] = ln["requested_milli"] - ln["ordered_milli"]
    return lines


def reviews_of(c, company: str, rid: int) -> list[dict]:
    return rows(c.execute("SELECT sequence, name, reviewer_dept, status, done_by, done_at, comment FROM tier_review WHERE company_id=? AND request_id=? ORDER BY sequence",
                          (company, rid)))


def code_label(c, menu: str, code: str) -> str:
    r = c.execute("SELECT label_ko FROM code_detail WHERE menu_cd=? AND base_cd=?", (menu, code)).fetchone()
    return r[0] if r else code


def refresh_done(c, company: str, rid: int):
    """승인 완료된 요청의 품목이 모두 발주되면 done(OCA purchase_request 의 done 과 같은 자리), 잔량이 다시 생기면 approved."""
    pr = one(c.execute("SELECT state FROM purchase_request WHERE company_id=? AND id=?", (company, rid)))
    if pr["state"] not in ("approved", "done"):
        return
    left = any(ln["remaining_milli"] > 0 for ln in pr_lines(c, company, rid))
    c.execute("UPDATE purchase_request SET state=? WHERE company_id=? AND id=?", ("approved" if left else "done", company, rid))


def pr_view(c, user: User, pr: dict, detail: bool) -> dict:
    key = pr_key(pr["id"])
    out = {
        "request_key": key, "company": pr["company_id"], "plant": pr["plant_code"],
        "requested_by": pr["requested_by"], "requested_on": pr["requested_on"], "need_by": pr["need_by"],
        "reason": pr["reason"], "state": {"code": pr["state"], "label": PR_STATE[pr["state"]]},
        "title": pr["title"] or pr["reason"], "doc_type": {"code": pr["doc_type"], "label": code_label(c, "PRT", pr["doc_type"])},
        "dept": pr["dept_code"], "purchasing_dept": pr["purchasing_dept"], "remark": pr["remark"], "external_id": pr["external_id"],
        "reviews": reviews_of(c, pr["company_id"], pr["id"]),
    }
    out["lines"] = []
    for ln in pr_lines(c, pr["company_id"], pr["id"]):
        row = {"line_no": ln["line_no"], "item_code": ln["product_code"], "uom": ln["uom_code"],
               "requested": qty(ln["requested_milli"]), "ordered": qty(ln["ordered_milli"]),
               "remaining": qty(ln["remaining_milli"]), "requested_milli": ln["requested_milli"],
               "ordered_milli": ln["ordered_milli"], "remaining_milli": ln["remaining_milli"],
               "need_by": ln["need_by"] or pr["need_by"], "equipment": ln["equipment"], "note": ln["note"]}
        if ln["product_code"] is None:  # 미등록 자재: 요청서에 적힌 품목명·규격
            row.update(item_name=ln["item_name"], specification=ln["specification"], uom_label=ln["uom_code"])
        elif detail:
            it = item_info(pr["company_id"], ln["product_code"])
            row.update(item_name=it["name"], specification=it["specification"], uom_label=it["uom_label"])
        out["lines"].append(row)
    if detail:
        out["documents"] = rows(c.execute(
            "SELECT DISTINCT h.id AS order_id, h.name, h.partner_id AS supplier, h.alternative_group, h.state, h.title FROM purchase_order h "
            "JOIN purchase_order_line l ON l.company_id=h.company_id AND l.order_id=h.id WHERE h.company_id=? AND l.request_id=? ORDER BY h.id",
            (pr["company_id"], pr["id"])))
        out["attachments"] = files_of(c, pr["company_id"], "purchase_request", pr["id"])
        out["history"] = history_of(c, pr["company_id"], "purchase_request", key)
    return out


# ---------- 구매요청 ----------
@app.route("POST", "/purchase-requests")
def create_pr(req):
    """구매요청을 초안(draft)으로 만든다(OCA purchase.request create). 승인을 받으려면 /request-approval 을 부른다.
    필수: need_by, reason, lines[item_code, qty]. 제목·문서유형·비고·첨부와 품목별 납기·설비·비고는 선택이다.
    자재코드가 없는 미등록 자재는 item_name, specification, uom 을 적는다.
    external_id(선택)는 보낸 쪽 시스템의 참조다(Odoo External ID 와 같은 자리). 같은 참조가 또 오면 만들지 않고 409 와 처음 request_key 를 준다."""
    user = resolve_user(req)
    require_role(user, "requester", "buyer")
    data = req.json
    need_by, reason, lines = need(data, "need_by", "reason", "lines")
    ext = str(data["external_id"]) if data.get("external_id") else None
    requested_on = data.get("requested_on") or date.today().isoformat()
    if not isinstance(lines, list) or not lines:
        raise HttpError(400, "lines 는 품목이 하나 이상 든 배열이어야 합니다.")
    checked = []
    for i, ln in enumerate(lines, 1):
        code, milli = ln.get("item_code"), to_milli(ln, "qty", "qty_milli", 0)
        if milli <= 0:
            raise HttpError(400, f"{i}번 라인의 수량(qty 또는 qty_milli)이 필요합니다.")
        if code:
            uom, name, spec = item_info(user.company, code)["uom_code"], "", ""
        elif ln.get("item_name") and ln.get("specification") and ln.get("uom"):
            uom, name, spec = ln["uom"], ln["item_name"], ln["specification"]
        else:
            raise HttpError(400, f"{i}번 라인: item_code 를 적거나, 미등록 자재면 item_name·specification·uom 을 적어 주세요.")
        checked.append({"line_no": int(ln.get("line_no") or i), "product_code": code or None, "item_name": name, "specification": spec, "uom_code": uom,
                        "qty_milli": milli, "need_by": ln.get("need_by"), "equipment": ln.get("equipment", ""), "note": ln.get("note", "")})
    plant = plant_info(user)
    with store.write() as c:
        if ext and (dup := c.execute("SELECT id FROM purchase_request WHERE company_id=? AND external_id=?", (user.company, ext)).fetchone()):
            raise HttpError(409, "같은 external_id 로 등록된 구매요청이 있습니다.", request_key=pr_key(dup[0]))
        doc_type = data.get("doc_type") or "ZMNT"
        if not c.execute("SELECT 1 FROM code_detail WHERE menu_cd='PRT' AND base_cd=?", (doc_type,)).fetchone():
            raise HttpError(400, f"문서유형은 ZMNT, ZCON, ZCAP, ZDEV 중 하나입니다: {doc_type}")
        if need_by < requested_on:
            raise HttpError(400, "필요 납기는 요청일보다 앞설 수 없습니다.")
        cur = c.execute("INSERT INTO purchase_request(company_id,plant_code,requested_by,requested_on,need_by,reason,title,dept_code,purchasing_dept,remark,doc_type,state,external_id) "
                        "VALUES (?,?,?,?,?,?,?,?,?,?,?,'draft',?)",
                        (user.company, user.plant, user.login, requested_on, need_by, reason, data.get("title") or reason, user.dept,
                         plant.get("purchasing_dept", "PUR"), data.get("remark", ""), doc_type, ext))
        rid = cur.lastrowid
        c.executemany("INSERT INTO purchase_request_line(company_id,request_id,line_no,product_code,item_name,specification,uom_code,qty_milli,need_by,equipment,note) "
                      "VALUES (:company,:rid,:line_no,:product_code,:item_name,:specification,:uom_code,:qty_milli,:need_by,:equipment,:note)",
                      [{"company": user.company, "rid": rid, **x} for x in checked])
        add_files(c, user, "purchase_request", rid, data.get("attachments"))
        audit(c, user, "purchase_request", pr_key(rid), None, "draft", data.get("source", "구매요청 작성"))
        return 201, pr_view(c, user, load_pr(c, user, pr_key(rid)), detail=False)


@app.route("GET", "/purchase-requests")
def list_pr(req):
    user = resolve_user(req)
    sql = "SELECT * FROM purchase_request WHERE company_id=? AND plant_code=?"
    args: list = [user.company, user.plant]
    if user.role == "requester":
        sql += " AND requested_by=?"; args.append(user.login)
    if req.query.get("state"):
        states = req.query["state"].split(",")
        sql += f" AND state IN ({','.join('?' * len(states))})"; args += states
    if req.query.get("external_id"):  # 등록 응답을 못 받았을 때 보낸 쪽 참조로 먼저 찾는다
        sql += " AND external_id=?"; args.append(req.query["external_id"])
    with store.read() as c:
        return [pr_view(c, user, pr, detail=False) for pr in rows(c.execute(sql + " ORDER BY id DESC", args))]


@app.route("GET", "/purchase-requests/{key}")
def get_pr(req):
    user = resolve_user(req)
    with store.read() as c:
        return pr_view(c, user, load_pr(c, user, req.params["key"]), detail=True)


@app.route("POST", "/purchase-requests/{key}/request-approval")
def request_approval(req):
    """승인 요청(OCA button_to_approve + tier validation 요청): draft → to_approve, 단계 승인 두 개를 만든다."""
    user = resolve_user(req)
    require_role(user, "requester", "buyer")
    with store.write() as c:
        pr = load_pr(c, user, req.params["key"])
        if pr["state"] != "draft":
            raise HttpError(409, f"초안 상태에서만 승인을 요청할 수 있습니다. (현재: {PR_STATE[pr['state']]})")
        c.execute("DELETE FROM tier_review WHERE company_id=? AND request_id=?", (user.company, pr["id"]))
        c.executemany("INSERT INTO tier_review(company_id,request_id,sequence,name,reviewer_dept,status) VALUES (?,?,?,?,?,?)",
                      [(user.company, pr["id"], seq, name, pr[col], "pending" if seq == 1 else "waiting") for seq, name, col in TIERS])
        c.execute("UPDATE purchase_request SET state='to_approve' WHERE id=?", (pr["id"],))
        audit(c, user, "purchase_request", pr_key(pr["id"]), "draft", "to_approve", "승인 요청")
        return pr_view(c, user, load_pr(c, user, req.params["key"]), detail=True)


def _pending_review(c, user: User, pr: dict) -> dict:
    require_role(user, "approver")
    if pr["state"] != "to_approve":
        raise HttpError(409, f"승인 대기 상태에서만 승인·반려할 수 있습니다. (현재: {PR_STATE[pr['state']]})")
    rv = one(c.execute("SELECT * FROM tier_review WHERE company_id=? AND request_id=? AND status='pending' ORDER BY sequence LIMIT 1", (user.company, pr["id"])))
    if user.dept != rv["reviewer_dept"]:
        raise HttpError(403, f"지금 단계({rv['name']})는 {rv['reviewer_dept']} 부서 승인자만 할 수 있습니다. (내 부서: {user.dept})")
    return rv


@app.route("POST", "/purchase-requests/{key}/validate")
def validate_tier(req):
    """지금 단계 승인(OCA validate_tier). 마지막 단계까지 승인되면 구매요청이 approved 가 된다."""
    user = resolve_user(req)
    with store.write() as c:
        pr = load_pr(c, user, req.params["key"])
        rv = _pending_review(c, user, pr)
        comment = req.json.get("comment") or rv["name"]
        c.execute("UPDATE tier_review SET status='approved', done_by=?, done_at=CURRENT_TIMESTAMP, comment=? WHERE company_id=? AND request_id=? AND sequence=?",
                  (user.login, comment, user.company, pr["id"], rv["sequence"]))
        nxt = c.execute("SELECT sequence FROM tier_review WHERE company_id=? AND request_id=? AND status='waiting' ORDER BY sequence LIMIT 1", (user.company, pr["id"])).fetchone()
        if nxt:
            c.execute("UPDATE tier_review SET status='pending' WHERE company_id=? AND request_id=? AND sequence=?", (user.company, pr["id"], nxt[0]))
            audit(c, user, "purchase_request", pr_key(pr["id"]), "to_approve", "to_approve", f"{rv['name']}: {comment}")
        else:
            c.execute("UPDATE purchase_request SET state='approved' WHERE id=?", (pr["id"],))
            audit(c, user, "purchase_request", pr_key(pr["id"]), "to_approve", "approved", f"{rv['name']}: {comment}")
        return pr_view(c, user, load_pr(c, user, req.params["key"]), detail=True)


@app.route("POST", "/purchase-requests/{key}/reject")
def reject_tier(req):
    """지금 단계 반려(OCA reject_tier): 구매요청이 rejected 가 된다. 고쳐서 다시 올리려면 /reset."""
    user = resolve_user(req)
    with store.write() as c:
        pr = load_pr(c, user, req.params["key"])
        rv = _pending_review(c, user, pr)
        comment = req.json.get("comment") or "반려"
        c.execute("UPDATE tier_review SET status='rejected', done_by=?, done_at=CURRENT_TIMESTAMP, comment=? WHERE company_id=? AND request_id=? AND sequence=?",
                  (user.login, comment, user.company, pr["id"], rv["sequence"]))
        c.execute("UPDATE purchase_request SET state='rejected' WHERE id=?", (pr["id"],))
        audit(c, user, "purchase_request", pr_key(pr["id"]), "to_approve", "rejected", f"{rv['name']} 반려: {comment}")
        return pr_view(c, user, load_pr(c, user, req.params["key"]), detail=True)


@app.route("POST", "/purchase-requests/{key}/reset")
def reset_pr(req):
    """반려된 요청을 초안으로 되돌린다(OCA button_draft)."""
    user = resolve_user(req)
    require_role(user, "requester", "buyer")
    with store.write() as c:
        pr = load_pr(c, user, req.params["key"])
        if pr["state"] != "rejected":
            raise HttpError(409, "반려된 요청만 초안으로 되돌릴 수 있습니다.")
        c.execute("UPDATE purchase_request SET state='draft' WHERE id=?", (pr["id"],))
        audit(c, user, "purchase_request", pr_key(pr["id"]), "rejected", "draft", "초안으로 되돌림")
        return pr_view(c, user, load_pr(c, user, req.params["key"]), detail=True)


# ---------- RFQ (공급사별 purchase.order) ----------
@app.route("GET", "/rfq-policy")
def rfq_policy(req):
    """화면용: RFQ 유형·유형별 항목 표와 PR 문서유형."""
    resolve_user(req)
    with store.read() as c:
        return {**policy.as_json(), "pr_types": dict(c.execute("SELECT base_cd, label_ko FROM code_detail WHERE menu_cd='PRT' ORDER BY rowid").fetchall())}


HEAD = ("rfq_type", "title", "urgent", "contact", "due_at", "payment_terms", "valid_days", "delivery_terms", "partial_ok", "remark", "currency", "requested_on", "buyer")
REQ_COLS = ("request_id", "request_idx", "product_code", "item_name", "category", "specification", "maker", "model_no", "uom_code", "requested_milli",
            "need_by", "ship_to", "substitute_ok", "quality", "note")


def check_contact(user: User, vendor: str, contact: str):
    st, ct = master(f"/internal/contacts/{user.company}/{vendor}/{contact}")
    if st != 200 or not ct.get("active"):
        raise HttpError(400, f"사용할 수 없는 거래처입니다: {vendor}/{contact}")


def insert_order(c, user: User, head: dict, vendor: str, contact: str, group: str | None, ship_to: str) -> int:
    """RFQ 한 장(draft)을 만든다. 이름은 Odoo 처럼 P00042, 대안 묶음이 없으면 자기 이름이 묶음 이름이 된다."""
    oid = c.execute("SELECT COALESCE(MAX(id),0)+1 FROM purchase_order").fetchone()[0]
    name = f"P{oid:05d}"
    cols = ("id", "company_id", "name", "alternative_group", "partner_id", "contact_code", "plant_code", "ship_to", "state", *HEAD)
    c.execute(f"INSERT INTO purchase_order({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
              (oid, user.company, name, group or name, vendor, contact, user.plant, ship_to, "draft", *(head[k] for k in HEAD)))
    return oid


def make_rfq(c, user: User, data: dict, vendor: str, contact: str, group: str | None = None) -> int:
    """정책 §6~§7대로 RFQ 를 만든다. lines 는 승인된(approved) 구매요청 품목을 가리킨다: {request_key, request_line, qty?, …덮어쓸 항목}."""
    rtype = data.get("rfq_type") or "STANDARD"
    title, due_at, lines = need(data, "title", "due_at", "lines")
    try:
        datetime.fromisoformat(due_at)
    except ValueError:
        raise HttpError(400, "due_at 은 YYYY-MM-DD 또는 YYYY-MM-DD HH:MM 형식입니다.")
    if not lines:
        raise HttpError(400, "RFQ 에 넣을 품목(lines)이 없습니다.")
    head_attrs = policy.check(rtype, policy.REQUIRE, "header", data.get("attrs"), data.get("applies", ()))
    check_contact(user, vendor, contact)
    plant = plant_info(user)
    head = {"rfq_type": rtype, "title": title, "urgent": int(bool(data.get("urgent"))), "contact": data.get("contact_name") or user.name or user.login,
            "due_at": due_at, "payment_terms": data.get("payment_terms", ""), "valid_days": int(data["valid_days"]) if data.get("valid_days") else None,
            "delivery_terms": data.get("delivery_terms", ""), "partial_ok": int(data.get("partial_ok", True)), "remark": data.get("remark", ""),
            "currency": data.get("currency") or "KRW", "requested_on": date.today().isoformat(), "buyer": user.login}
    oid = insert_order(c, user, head, vendor, contact, group, plant.get("ship_to", ""))
    put_attrs(c, user.company, oid, 0, "require", head_attrs)
    for i, ln in enumerate(lines, 1):
        pr = load_pr(c, user, ln.get("request_key", ""))
        if pr["state"] != "approved":
            raise HttpError(409, f"{pr_key(pr['id'])}: 승인 완료된 요청만 RFQ 로 보낼 수 있습니다. (현재: {PR_STATE[pr['state']]})")
        src = next((x for x in pr_lines(c, user.company, pr["id"]) if x["line_no"] == int(ln.get("request_line", 0))), None)
        if not src:
            raise HttpError(400, f"{pr_key(pr['id'])}에 {ln.get('request_line')}번 품목이 없습니다.")
        milli = to_milli(ln, "qty", "qty_milli", src["remaining_milli"])
        if not 0 < milli <= src["remaining_milli"]:
            raise HttpError(409, f"{pr_key(pr['id'])}/{src['line_no']} 잔량({qty(src['remaining_milli'])})까지만 견적요청할 수 있습니다.")
        it = item_info(user.company, src["product_code"]) if src["product_code"] else {"name": src["item_name"], "specification": src["specification"]}
        no = int(ln.get("line_no") or i * 10)
        c.execute(f"INSERT INTO purchase_order_line(company_id,order_id,line_no,{','.join(REQ_COLS)},qty_milli) VALUES (?,?,?,{','.join('?' * len(REQ_COLS))},?)",
                  (user.company, oid, no, pr["id"], src["line_no"], src["product_code"], ln.get("item_name") or it["name"], ln.get("category", ""),
                   ln.get("specification") or it["specification"], ln.get("maker", ""), ln.get("model_no", ""), src["uom_code"], milli,
                   ln.get("need_by") or src["need_by"] or pr["need_by"], ln.get("ship_to") or plant.get("ship_to", ""),
                   int(ln.get("substitute_ok", True)), ln.get("quality", ""), ln.get("note", ""), milli))
        put_attrs(c, user.company, oid, no, "require", policy.check(rtype, policy.REQUIRE, "line", ln.get("attrs"), ln.get("applies", ())))
        add_files(c, user, "purchase_order", oid, ln.get("attachments"), line_no=no)
    add_files(c, user, "purchase_order", oid, data.get("attachments"))
    audit(c, user, "purchase_order", str(oid), None, "draft", f"RFQ 작성 ({policy.TYPES[rtype]}, {vendor})")
    return oid


def copy_alternative(c, user: User, src: dict, vendor: str, contact: str, copy_products: bool = True) -> int:
    """대안 RFQ(Odoo Create Alternative): 요구 머리·품목·첨부를 복사해 다른 공급사 RFQ 를 같은 묶음에 만든다. 회신 내용은 복사하지 않는다."""
    check_contact(user, vendor, contact)
    oid = insert_order(c, user, {**{k: src[k] for k in HEAD}, "requested_on": date.today().isoformat(), "buyer": user.login},
                       vendor, contact, src["alternative_group"], src["ship_to"])
    c.execute("INSERT INTO order_attr(company_id,order_id,line_no,kind,field,value) SELECT company_id, ?, line_no, kind, field, value FROM order_attr "
              "WHERE company_id=? AND order_id=? AND kind='require'" + ("" if copy_products else " AND line_no=0"), (oid, user.company, src["id"]))
    if copy_products:
        c.execute(f"INSERT INTO purchase_order_line(company_id,order_id,line_no,{','.join(REQ_COLS)},qty_milli) "
                  f"SELECT company_id, ?, line_no, {','.join(REQ_COLS)}, requested_milli FROM purchase_order_line WHERE company_id=? AND order_id=?",
                  (oid, user.company, src["id"]))
    c.execute("INSERT INTO attachment(company_id,plant_code,owner,owner_id,line_no,filename,mime_type,content,uploaded_by,uploaded_at) "
              "SELECT company_id, plant_code, owner, ?, line_no, filename, mime_type, content, uploaded_by, uploaded_at FROM attachment "
              "WHERE company_id=? AND owner='purchase_order' AND owner_id=?", (oid, user.company, src["id"]))
    audit(c, user, "purchase_order", str(oid), None, "draft", f"{src['name']}의 대안 RFQ 작성 ({vendor})")
    return oid


@app.route("POST", "/purchase-orders")
def create_rfq(req):
    """RFQ 작성. supplier(·contact)에게 보낼 RFQ 한 장을 만들고, alternatives 에 적은 공급사마다 대안 RFQ 를 같은 묶음으로 만든다."""
    user = resolve_user(req)
    require_role(user, "buyer")
    data = req.json
    (supplier,) = need(data, "supplier")
    with store.write() as c:
        oid = make_rfq(c, user, data, supplier, data.get("contact", "S1"))
        src = load_order(c, user, oid)
        alts = [copy_alternative(c, user, src, a["supplier"], a.get("contact", "S1")) for a in data.get("alternatives", [])]
        return 201, {**order_view(c, load_order(c, user, oid)), "created_alternatives": [order_view(c, load_order(c, user, a)) for a in alts]}


@app.route("POST", "/purchase-orders/{order_id}/alternatives")
def create_alternatives(req):
    """대안 RFQ 만들기(Odoo Alternatives 탭 > Create Alternative)."""
    user = resolve_user(req)
    require_role(user, "buyer")
    (suppliers,) = need(req.json, "suppliers")
    with store.write() as c:
        src = load_order(c, user, req.params["order_id"])
        if src["state"] not in OPEN_RFQ:
            raise HttpError(409, "RFQ(draft·sent) 상태에서만 대안을 만들 수 있습니다.")
        made = [copy_alternative(c, user, src, s["supplier"], s.get("contact", "S1"), req.json.get("copy_products", True)) for s in suppliers]
        return 201, {"alternative_group": src["alternative_group"], "documents": [order_view(c, load_order(c, user, m)) for m in made]}


@app.route("POST", "/purchase-requests/{key}/rfqs")
def create_rfqs(req):
    """지름길(OCA 구매요청 행의 Create RFQ): 승인된 요청의 잔량 품목으로 일반 물품 RFQ 를 만들고, 둘째 공급사부터는 대안 RFQ 로 묶는다(제출 기한 3일 뒤 18:00)."""
    user = resolve_user(req)
    require_role(user, "buyer")
    data = req.json
    (suppliers,) = need(data, "suppliers")
    if not suppliers:
        raise HttpError(400, "공급사를 하나 이상 적어 주세요.")
    with store.write() as c:
        pr = load_pr(c, user, req.params["key"])
        if pr["state"] != "approved":
            raise HttpError(409, f"승인 완료된 요청만 RFQ 로 보낼 수 있습니다. (현재: {PR_STATE[pr['state']]})")
        lines = [{"request_key": pr_key(pr["id"]), "request_line": ln["line_no"], "line_no": ln["line_no"]}
                 for ln in pr_lines(c, user.company, pr["id"]) if ln["remaining_milli"] > 0 and (not data.get("line_nos") or ln["line_no"] in data["line_nos"])]
        if not lines:
            raise HttpError(409, "RFQ로 보낼 잔량이 없습니다.")
        first, rest = suppliers[0], suppliers[1:]
        oid = make_rfq(c, user, {"rfq_type": "STANDARD", "title": pr["title"] or pr["reason"], "due_at": f"{date.today() + timedelta(days=3)} 18:00",
                                 "lines": lines}, first["supplier"], first.get("contact", "S1"))
        src = load_order(c, user, oid)
        docs = [oid] + [copy_alternative(c, user, src, s["supplier"], s.get("contact", "S1")) for s in rest]
        return 201, {"request_key": pr_key(pr["id"]), "alternative_group": src["alternative_group"],
                     "documents": [order_view(c, load_order(c, user, d)) for d in docs]}


def order_lines(c, o: dict) -> list[dict]:
    lines = rows(c.execute("SELECT * FROM purchase_order_line WHERE company_id=? AND order_id=? ORDER BY line_no", (o["company_id"], o["id"])))
    respond = attrs_of(c, o["company_id"], o["id"], "respond")
    require = attrs_of(c, o["company_id"], o["id"], "require")
    out = []
    for ln in lines:
        out.append({"line_no": ln["line_no"], "request_line": f"{pr_key(ln['request_id'])}/{ln['request_idx']}", "item_code": ln["product_code"],
                    "item_name": ln["item_name"], "category": ln["category"], "specification": ln["specification"], "maker": ln["maker"], "model_no": ln["model_no"],
                    "uom_code": ln["uom_code"], "requested": qty(ln["requested_milli"]), "requested_milli": ln["requested_milli"],
                    "need_by": ln["need_by"], "ship_to": ln["ship_to"], "substitute_ok": bool(ln["substitute_ok"]), "quality": ln["quality"], "note": ln["note"],
                    "qty": qty(ln["qty_milli"]), "qty_milli": ln["qty_milli"], "quoted": ln["unit_minor"] is not None,
                    "unit_minor": ln["unit_minor"], "tax_bp": ln["tax_bp"], "delivery_on": ln["delivery_on"], "net_minor": ln["net_minor"], "tax_minor": ln["tax_minor"],
                    "is_substitute": bool(ln["is_substitute"]), "offered_product": ln["offered_product"], "offer_maker": ln["offer_maker"],
                    "offer_model_no": ln["offer_model_no"], "moq": qty(ln["moq_milli"]) if ln["moq_milli"] else None, "offer_note": ln["offer_note"],
                    "attrs": require.get(ln["line_no"], {}), "response_attrs": respond.get(ln["line_no"], {})})
    return out


def order_view(c, o: dict) -> dict:
    lines = order_lines(c, o)
    keys = sorted({ln["request_line"].split("/")[0] for ln in lines}, key=lambda k: int(k[3:]))
    net = sum(ln["net_minor"] or 0 for ln in lines)
    tax = sum(ln["tax_minor"] or 0 for ln in lines)
    charges = o["shipping_minor"] + sum(v for ln in lines if ln["qty_milli"] for k, v in ln["response_attrs"].items() if k.endswith("_minor"))
    alts = rows(c.execute("SELECT id AS order_id, name, partner_id AS supplier, state FROM purchase_order WHERE company_id=? AND alternative_group=? AND id<>? ORDER BY id",
                          (o["company_id"], o["alternative_group"], o["id"])))
    respond = attrs_of(c, o["company_id"], o["id"], "respond")
    return {"order_id": o["id"], "name": o["name"], "supplier": o["partner_id"], "contact": o["contact_code"], "plant": o["plant_code"],
            "state": o["state"], "state_label": PO_STATE[o["state"]], "alternative_group": o["alternative_group"], "alternatives": alts,
            "request_key": keys[0] if keys else None, "request_keys": keys,
            "buyer": o["buyer"], "requested_on": o["requested_on"], "rfq_type": o["rfq_type"], "type_label": policy.TYPES[o["rfq_type"]],
            "unit_label": policy.UNIT_LABEL.get(o["rfq_type"], "견적 단가"), "title": o["title"], "urgent": bool(o["urgent"]), "contact_name": o["contact"],
            "due_at": o["due_at"], "currency": o["currency"], "payment_terms": o["payment_terms"], "valid_days": o["valid_days"],
            "delivery_terms": o["delivery_terms"], "partial_ok": bool(o["partial_ok"]), "remark": o["remark"], "ship_to": o["ship_to"],
            "attrs": attrs_of(c, o["company_id"], o["id"], "require").get(0, {}),
            "reply": {"partner_ref": o["partner_ref"], "valid_till": o["quote_valid_till"], "payment_terms": o["quote_payment_terms"],
                      "shipping_minor": o["shipping_minor"], "tax_included": bool(o["tax_included"]), "meets": bool(o["meets"]),
                      "exceptions": o["exceptions"], "replied_at": o["replied_at"], "attrs": respond.get(0, {})} if o["replied_at"] else None,
            "confirmed_at": o["confirmed_at"], "approved_by": o["approved_by"], "lines": lines,
            "attachments": files_of(c, o["company_id"], "purchase_order", o["id"]),
            "total": {"net_minor": net, "tax_minor": tax, "gross_minor": net + tax, "charges_minor": charges}}


@app.route("GET", "/purchase-orders")
def list_orders(req):
    """RFQ·발주 목록. state=draft,sent 처럼 쉼표로 여러 상태를 고른다. request_key 를 주면 그 구매요청 품목이 든 문서만."""
    user = resolve_user(req)
    sql, args = "SELECT * FROM purchase_order h WHERE company_id=? AND plant_code=?", [user.company, user.plant]
    if req.query.get("state"):
        states = req.query["state"].split(",")
        sql += f" AND state IN ({','.join('?' * len(states))})"; args += states
    if req.query.get("request_key"):
        sql += " AND EXISTS(SELECT 1 FROM purchase_order_line l WHERE l.company_id=h.company_id AND l.order_id=h.id AND l.request_id=?)"
        args.append(pr_id(req.query["request_key"]))
    if req.query.get("alternative_group"):
        sql += " AND alternative_group=?"; args.append(req.query["alternative_group"])
    with store.read() as c:
        return [order_view(c, o) for o in rows(c.execute(sql + " ORDER BY id DESC", args))]


@app.route("GET", "/purchase-orders/{order_id}")
def get_order(req):
    user = resolve_user(req)
    with store.read() as c:
        o = load_order(c, user, req.params["order_id"])
        return {**order_view(c, o), "history": history_of(c, user.company, "purchase_order", str(o["id"]))}


def _sent(c, user, order_id, reason):
    o = load_order(c, user, order_id)
    if o["state"] == "draft":
        c.execute("UPDATE purchase_order SET state='sent' WHERE id=?", (o["id"],))
        audit(c, user, "purchase_order", str(o["id"]), "draft", "sent", reason)
    return order_view(c, load_order(c, user, order_id))


@app.route("POST", "/purchase-orders/{order_id}/sent")
def mark_sent(req):
    """RFQ 보냄 표시(Odoo Mark as Sent). 메일로 보내면 메일 서비스 이벤트로 자동 표시된다."""
    user = resolve_user(req)
    require_role(user, "buyer")
    with store.write() as c:
        return _sent(c, user, req.params["order_id"], "RFQ 보냄 표시")


def on_mail_dispatched(c, event):
    """메일 서비스가 RFQ 메일 첫 발송에 성공했다 → 문서를 draft → sent 로."""
    d = event["data"]
    _sent(c, User(d["company"], d["plant"], d["login"], "", ""), str(d["order_id"]), f"RFQ 메일 {d['message_id']} 발송")


app.on_startup(lambda: consume(store, "vdf-purchase", ["vdf.mail.events"], {"MailDispatched": on_mail_dispatched}))


def show(key: str, v) -> str:
    kind = next((f[3] for f in policy.REQUIRE + policy.RESPOND if f[0] == key), "text")
    return {"qty": lambda: str(qty(v)), "money": lambda: f"{v:,}원", "days": lambda: f"{v}일", "bool": lambda: "예" if v else "아니오"}.get(kind, lambda: str(v))()


def rfq_text(c, o: dict) -> str:
    """공급사에게 보내는 견적요청 본문(정책 §6~§9). 구매요청 번호 같은 내부 연결은 넣지 않는다."""
    attrs = attrs_of(c, o["company_id"], o["id"], "require")
    st, plant = master(f"/internal/plants/{o['company_id']}/{o['plant_code']}")
    t, yn = o["rfq_type"], (lambda b: "허용" if b else "불가")
    out = (["[긴급]"] if o["urgent"] else []) + [
        f"견적요청서 {o['name']} ({policy.TYPES[t]})", f"제목: {o['title']}",
        f"구매기업: {plant.get('company_name', '')} / 구매 담당자: {o['contact']}",
        f"요청일: {o['requested_on']} / 견적 제출 기한: {o['due_at']}",
        f"통화: {o['currency']}" + (f" / 지급 조건: {o['payment_terms']}" if o["payment_terms"] else "")]
    out += [f"요구 견적 유효기간: 견적 제출일로부터 {o['valid_days']}일 이상"] if o["valid_days"] else []
    out += [f"납품 조건: {o['delivery_terms']}"] if o["delivery_terms"] else []
    out += [f"부분 견적: {yn(o['partial_ok'])}"] + [f"{policy.LABELS[k]}: {show(k, v)}" for k, v in attrs.get(0, {}).items()]
    out += ["", "[구매 요청 품목]"]
    for ln in rows(c.execute("SELECT * FROM purchase_order_line WHERE company_id=? AND order_id=? ORDER BY line_no", (o["company_id"], o["id"]))):
        out.append(" / ".join([f"{ln['line_no']}. {ln['item_name']}", ln["specification"], *([f"모델 {ln['model_no']}"] if ln["model_no"] else []),
                               *([f"제조사 {ln['maker']}"] if ln["maker"] else []), f"{qty(ln['requested_milli'])} {ln['uom_code']}",
                               f"요구 납기 {ln['need_by']}", f"납품 장소 {ln['ship_to']}", f"대체품 {yn(ln['substitute_ok'])}"]))
        extra = ([f"품질 요구사항 {ln['quality']}"] if ln["quality"] else []) + ([f"비고 {ln['note']}"] if ln["note"] else []) \
            + [f"{policy.LABELS[k]} {show(k, v)}" for k, v in attrs.get(ln["line_no"], {}).items()]
        if extra:
            out.append("    " + " / ".join(extra))
    i = list(policy.TYPES).index(t)
    more = [label + {"R": "*", "C": " (해당 시)"}.get(lv[i], "") for _, label, _, _, lv, _ in policy.RESPOND if lv[i] != "-"]
    out += ["", "[회신 항목] 품목마다 적어 주세요. 공급하지 않는 품목은 비워 두시면 됩니다.", ", ".join(policy.COMMON_RESPONSE)]
    out += [f"{policy.TYPES[t]} 추가 항목(* 꼭 적어 주세요): " + ", ".join(more)] if more else []
    if o["remark"]:
        out += ["", "[기타 견적 조건]"] + [f"- {x.strip()}" for x in o["remark"].splitlines() if x.strip()]
    if files := files_of(c, o["company_id"], "purchase_order", o["id"]):
        out += ["", "[첨부]"] + [f"- {f['filename']} ({f['bytes'] / 1048576:.1f} MB)" if f["bytes"] >= 1048576 else f"- {f['filename']} ({f['bytes'] / 1024:.1f} KB)" for f in files]
    return "\n".join(out + ["", "본 견적요청은 발주를 보장하지 않습니다."])


@app.route("GET", "/internal/purchase-orders/{order_id}")
def internal_order(req):
    """메일 서비스용. rfq_text = 공급사에게 보낼 견적요청 본문."""
    user = resolve_user(req)
    with store.read() as c:
        o = load_order(c, user, req.params["order_id"])
        return {**order_view(c, o), "rfq_text": rfq_text(c, o)}


@app.route("GET", "/attachments/{att_id}")
def get_attachment(req):
    """첨부 내려받기. 소유 문서(구매요청·RFQ)를 열 수 있는 사람만."""
    user = resolve_user(req)
    with store.read() as c:
        a = one(c.execute("SELECT * FROM attachment WHERE id=? AND company_id=?", (int(req.params["att_id"]) if req.params["att_id"].isdigit() else -1, user.company)))
        if not a:
            raise HttpError(404, "첨부를 찾을 수 없습니다.")
        load_pr(c, user, pr_key(a["owner_id"])) if a["owner"] == "purchase_request" else load_order(c, user, a["owner_id"])
    return {"id": a["id"], "filename": a["filename"], "mime_type": a["mime_type"], "bytes": a["bytes"],
            "content_base64": base64.b64encode(a["content"]).decode()}


# ---------- 공급사 회신: RFQ 행에 적는다 ----------
EMPTY_REPLY = {"qty_milli": 0, "unit_minor": None, "tax_bp": None, "delivery_on": None, "is_substitute": 0, "offered_product": "",
               "offer_maker": "", "offer_model_no": "", "moq_milli": None, "offer_note": "", "attrs": {}}


@app.route("PUT", "/purchase-orders/{order_id}")
def record_reply(req):
    """공급사 회신을 이 RFQ 에 적는다(Odoo 에서 RFQ 행의 수량·단가·납기를 고치는 것과 같다). 정책 §8 응답 항목도 같이 받는다.
    lines 에 없는 품목은 공급 불가로 보고 수량 0·단가 없음으로 둔다. 다시 받으면 덮어쓰고, 바뀐 내용은 변경 기록에 남는다."""
    user = resolve_user(req)
    require_role(user, "buyer")
    data = req.json
    (lines,) = need(data, "lines")
    if not data.get("meets", True) and not str(data.get("exceptions", "")).strip():
        raise HttpError(400, "요구조건을 충족하지 않으면 예외 및 변경사항을 적어 주세요.")
    ref = data.get("partner_ref") or data.get("external_number")
    with store.write() as c:
        o = load_order(c, user, req.params["order_id"])
        if o["state"] not in OPEN_RFQ:
            raise HttpError(409, f"{PO_STATE[o['state']]} 상태 문서에는 회신을 적을 수 없습니다.")
        asked = {ln["line_no"]: ln for ln in rows(c.execute("SELECT * FROM purchase_order_line WHERE company_id=? AND order_id=?", (user.company, o["id"])))}
        req_attrs = attrs_of(c, user.company, o["id"], "require")
        head = policy.check(o["rfq_type"], policy.RESPOND, "header", data.get("attrs"), basis=req_attrs.get(0, {}))
        got = {}
        for ln in lines:
            n = int(ln.get("line_no") or ln.get("order_line") or 0)
            if n not in asked:
                raise HttpError(400, f"{n}번 품목은 이 RFQ 에 없습니다.")
            if ln.get("is_substitute") and not asked[n]["substitute_ok"]:
                raise HttpError(409, f"{n}번 품목은 대체품을 받지 않습니다.")
            unit, tax = int(need(ln, "unit_minor")[0]), int(ln.get("tax_bp", 1000))
            got[n] = {"qty_milli": to_milli(ln, "qty", "qty_milli", to_milli(ln, "offered_qty", "offered_milli", asked[n]["requested_milli"])),
                      "unit_minor": policy.excl_tax(unit, tax) if data.get("tax_included") else unit, "tax_bp": tax, "delivery_on": need(ln, "delivery_on")[0],
                      "is_substitute": int(bool(ln.get("is_substitute"))), "offered_product": ln.get("offered_product", ""), "offer_maker": ln.get("maker", ""),
                      "offer_model_no": ln.get("model_no", ""), "moq_milli": to_milli(ln, "moq", "moq_milli"), "offer_note": ln.get("note", ""),
                      "attrs": policy.check(o["rfq_type"], policy.RESPOND, "line", ln.get("attrs"), basis=req_attrs.get(n, {}))}
        if not o["partial_ok"] and any(n not in got or got[n]["qty_milli"] < a["requested_milli"] for n, a in asked.items()):
            raise HttpError(409, "부분 견적을 받지 않는 RFQ 입니다. 모든 품목을 요청 수량만큼 견적해야 합니다.")
        changes = []
        for n, a in asked.items():
            g = dict(got.get(n) or EMPTY_REPLY)
            if a["unit_minor"] != g["unit_minor"] or a["qty_milli"] != g["qty_milli"]:
                before = f"{qty(a['qty_milli'])}×{a['unit_minor'] if a['unit_minor'] is not None else '-'}"
                changes.append(f"{n}번 {before} → {qty(g['qty_milli'])}×{g['unit_minor'] if g['unit_minor'] is not None else '-'}")
            c.execute("DELETE FROM order_attr WHERE company_id=? AND order_id=? AND line_no=? AND kind='respond'", (user.company, o["id"], n))
            put_attrs(c, user.company, o["id"], n, "respond", g.pop("attrs"))
            c.execute("UPDATE purchase_order_line SET qty_milli=:qty_milli, unit_minor=:unit_minor, tax_bp=:tax_bp, delivery_on=:delivery_on, is_substitute=:is_substitute, "
                      "offered_product=:offered_product, offer_maker=:offer_maker, offer_model_no=:offer_model_no, moq_milli=:moq_milli, offer_note=:offer_note "
                      "WHERE company_id=:company AND order_id=:order AND line_no=:n", {**g, "company": user.company, "order": o["id"], "n": n})
        c.execute("DELETE FROM order_attr WHERE company_id=? AND order_id=? AND line_no=0 AND kind='respond'", (user.company, o["id"]))
        put_attrs(c, user.company, o["id"], 0, "respond", head)
        c.execute("UPDATE purchase_order SET partner_ref=?, quote_valid_till=?, quote_payment_terms=?, shipping_minor=?, tax_included=?, meets=?, exceptions=?, "
                  "currency=?, replied_at=CURRENT_TIMESTAMP WHERE id=?",
                  (ref, data.get("valid_till"), data.get("payment_terms", ""), int(data.get("shipping_minor", 0)),
                   int(bool(data.get("tax_included"))), int(bool(data.get("meets", True))), data.get("exceptions", ""), data.get("currency") or o["currency"], o["id"]))
        first = o["replied_at"] is None
        audit(c, user, "purchase_order", str(o["id"]), o["state"], o["state"],
              ("공급사 회신 반영" if first else "공급사 회신 수정") + (f" (견적번호 {ref})" if ref else "") + (": " + ", ".join(changes) if changes and not first else ""))
        return order_view(c, load_order(c, user, o["id"]))


@app.route("GET", "/purchase-orders/{order_id}/compare")
def compare(req):
    """대안 비교(Odoo Compare Product Lines): 같은 묶음 RFQ 들의 행을 구매요청 품목별로 모은다. 취소된 RFQ 는 빼고, 회신 단가가 싼 순서."""
    user = resolve_user(req)
    with store.read() as c:
        o = load_order(c, user, req.params["order_id"])
        docs = rows(c.execute("SELECT * FROM purchase_order WHERE company_id=? AND alternative_group=? AND state<>'cancel' ORDER BY id", (user.company, o["alternative_group"])))
        products: dict = {}
        for d in docs:
            for ln in order_lines(c, d):
                p = products.setdefault(ln["request_line"], {"request_line": ln["request_line"], "item_code": ln["item_code"], "item_name": ln["item_name"],
                                                             "uom_code": ln["uom_code"], "requested": ln["requested"], "rows": []})
                p["rows"].append({"order_id": d["id"], "name": d["name"], "supplier": d["partner_id"], "state": d["state"], "line_no": ln["line_no"],
                                  "qty": ln["qty"], "unit_minor": ln["unit_minor"], "net_minor": ln["net_minor"], "delivery_on": ln["delivery_on"],
                                  "is_substitute": ln["is_substitute"], "offered_product": ln["offered_product"], "quoted": ln["quoted"]})
        for p in products.values():
            p["rows"].sort(key=lambda r: (not r["quoted"], r["unit_minor"] if r["unit_minor"] is not None else 0))

        def order_key(p):
            k, i = p["request_line"].split("/")
            return int(k[3:]), int(i)
        return {"alternative_group": o["alternative_group"], "documents": [{"order_id": d["id"], "name": d["name"], "supplier": d["partner_id"], "state": d["state"]} for d in docs],
                "products": sorted(products.values(), key=order_key)}


@app.route("POST", "/purchase-orders/{order_id}/lines/{line_no}/choose")
def choose(req):
    """품목별 선택(Odoo action_choose): 이 행을 고르고, 같은 묶음의 다른 RFQ 에서 같은 구매요청 품목 행은 수량을 0으로 만든다."""
    user = resolve_user(req)
    require_role(user, "buyer")
    with store.write() as c:
        o = load_order(c, user, req.params["order_id"])
        if o["state"] not in OPEN_RFQ:
            raise HttpError(409, "RFQ(draft·sent) 상태에서만 고를 수 있습니다.")
        ln = one(c.execute("SELECT * FROM purchase_order_line WHERE company_id=? AND order_id=? AND line_no=?",
                           (user.company, o["id"], int(req.params["line_no"]) if req.params["line_no"].isdigit() else -1)))
        if not ln:
            raise HttpError(404, "행을 찾을 수 없습니다.")
        if ln["unit_minor"] is None:
            raise HttpError(409, "회신(단가)이 없는 행은 고를 수 없습니다.")
        if ln["qty_milli"] == 0:
            c.execute("UPDATE purchase_order_line SET qty_milli=requested_milli WHERE company_id=? AND order_id=? AND line_no=?", (user.company, o["id"], ln["line_no"]))
        others = rows(c.execute("SELECT l.order_id, l.line_no, h.state FROM purchase_order_line l JOIN purchase_order h ON h.company_id=l.company_id AND h.id=l.order_id "
                                f"WHERE h.company_id=? AND h.alternative_group=? AND h.id<>? AND h.state IN ({','.join('?' * len(OPEN_RFQ))}) "
                                "AND l.request_id=? AND l.request_idx=? AND l.qty_milli>0",
                                (user.company, o["alternative_group"], o["id"], *OPEN_RFQ, ln["request_id"], ln["request_idx"])))
        for x in others:
            c.execute("UPDATE purchase_order_line SET qty_milli=0 WHERE company_id=? AND order_id=? AND line_no=?", (user.company, x["order_id"], x["line_no"]))
            audit(c, user, "purchase_order", str(x["order_id"]), x["state"], x["state"], f"{o['name']} {ln['line_no']}번 행을 골라 {x['line_no']}번 행 수량 0")
        audit(c, user, "purchase_order", str(o["id"]), o["state"], o["state"], f"{ln['line_no']}번 행 선택")
        return order_view(c, load_order(c, user, o["id"]))


def setting(c, company: str) -> dict:
    return one(c.execute("SELECT * FROM purchase_setting WHERE company_id=?", (company,))) or {"double_validation": 1, "double_validation_minor": 5000000}


def is_purchase_manager(user: User) -> bool:
    """Odoo 구매 관리자 그룹과 같은 자리: 사업장 구매 담당 조직의 approver."""
    return user.role == "approver" and user.dept == plant_info(user).get("purchasing_dept", "PUR")


@app.route("POST", "/purchase-orders/{order_id}/confirm")
def confirm(req):
    """발주 확정(Odoo Confirm Order). 지금 수량이 있는 행으로 발주한다. lines 로 행 수량을 고치거나 미등록 자재에 자재코드를 정할 수 있다.
    단가가 없는 행(회신 없음)은 거래처 단가표에서 오늘 유효하고 최소 수량을 채우는 단가를 쓴다(최소 수량이 큰 것, 같으면 싼 것).
    같은 묶음에 열린 대안 RFQ 가 있으면 alternatives='cancel' 또는 'keep' 을 정해야 한다(Odoo 대안 경고 창).
    금액(세금 포함)이 회사 기준 이상이면 to approve 로 가고, 구매팀 승인자가 /approve 해야 발주가 된다(Odoo 주문 승인)."""
    user = resolve_user(req)
    require_role(user, "buyer")
    data = req.json
    given = {int(ln.get("line_no") or ln.get("order_line") or 0): ln for ln in data.get("lines", [])}
    today = date.today()
    with store.read() as c:
        o = load_order(c, user, req.params["order_id"])
        plines = rows(c.execute("SELECT * FROM purchase_order_line WHERE company_id=? AND order_id=?", (user.company, o["id"])))
    if bad := [n for n in given if n not in {p["line_no"] for p in plines}]:
        raise HttpError(400, f"이 RFQ 에 없는 행입니다: {bad}")
    prices = {}
    for pl in plines:
        g = given.get(pl["line_no"], {})
        m = to_milli(g, "qty", "qty_milli", pl["qty_milli"])
        if m < 0:
            raise HttpError(400, f"{pl['line_no']}번 행 수량이 0보다 작습니다.")
        if not m:
            continue
        code = g.get("item_code") or pl["product_code"]
        if not code:
            raise HttpError(409, f"{pl['line_no']}번 행은 미등록 자재입니다. 기준정보에 자재를 등록하고 lines[].item_code 로 지정해 발주하세요.")
        if code != pl["product_code"] and item_info(user.company, code)["uom_code"] != pl["uom_code"]:
            raise HttpError(409, f"{pl['line_no']}번 행: 자재 {code}의 단위가 요청 단위({pl['uom_code']})와 다릅니다.")
        if pl["unit_minor"] is not None:
            prices[pl["line_no"]] = (m, code, pl["unit_minor"], pl["tax_bp"], pl["delivery_on"])
            continue
        st, found = call(URLS["master"], "GET", "/prices?" + urlencode({"supplier": o["partner_id"], "item": code, "on": today.isoformat()}), {"X-Erp-User": user.header})
        ok = [p for p in (found if st == 200 else []) if p["currency"] == o["currency"] and p["minimum_qty_milli"] <= m]
        if not ok:
            raise HttpError(409, f"{pl['line_no']}번 행 {code}: 회신 단가가 없고 {o['partner_id']} 단가표에도 오늘 쓸 수 있는 단가가 없습니다. 공급사 회신을 먼저 적어 주세요.")
        p = min(ok, key=lambda p: (-p["minimum_qty_milli"], p["unit_minor"]))
        # shortcut: 세율은 부가세 10% 고정 → 품목별 세금 설정이 생기면 거기서 읽는다
        prices[pl["line_no"]] = (m, code, p["unit_minor"], 1000, (today + timedelta(days=p["lead_days"])).isoformat())
    if not prices:
        raise HttpError(400, "발주할 수량이 있는 행이 없습니다.")
    with store.write() as c:
        o = load_order(c, user, req.params["order_id"])
        if o["state"] not in OPEN_RFQ:
            raise HttpError(409, f"{PO_STATE[o['state']]} 상태 문서는 확정할 수 없습니다.")
        open_alts = rows(c.execute(f"SELECT id, name FROM purchase_order WHERE company_id=? AND alternative_group=? AND id<>? AND state IN ({','.join('?' * len(OPEN_RFQ))}) ORDER BY id",
                                   (user.company, o["alternative_group"], o["id"], *OPEN_RFQ)))
        choice = data.get("alternatives")
        if open_alts and choice not in ("cancel", "keep"):
            raise HttpError(409, "같은 묶음에 열린 대안 RFQ 가 있습니다. alternatives 를 'cancel'(나머지 취소) 또는 'keep'(남겨 두기)으로 정해 주세요.",
                            alternatives=[a["name"] for a in open_alts])
        req_lines: dict = {}
        for pl in rows(c.execute("SELECT * FROM purchase_order_line WHERE company_id=? AND order_id=?", (user.company, o["id"]))):
            m, code, unit, tax, due = prices.get(pl["line_no"], (0, pl["product_code"], pl["unit_minor"], pl["tax_bp"], pl["delivery_on"]))
            if pl["request_id"] not in req_lines:
                req_lines[pl["request_id"]] = {ln["line_no"]: ln for ln in pr_lines(c, user.company, pl["request_id"], exclude_order=o["id"])}
            rl = req_lines[pl["request_id"]][pl["request_idx"]]
            if m > rl["remaining_milli"]:
                raise HttpError(409, f"요청 {pr_key(pl['request_id'])}/{pl['request_idx']} 잔량({qty(rl['remaining_milli'])})보다 많이 발주할 수 없습니다.",
                                remaining=qty(rl["remaining_milli"]), requested=qty(m))
            c.execute("UPDATE purchase_order_line SET qty_milli=?, product_code=?, unit_minor=?, tax_bp=?, delivery_on=? WHERE company_id=? AND order_id=? AND line_no=?",
                      (m, code, unit, tax, due, user.company, o["id"], pl["line_no"]))
        gross = c.execute("SELECT COALESCE(SUM(net_minor + tax_minor),0) FROM purchase_order_line WHERE company_id=? AND order_id=? AND qty_milli>0", (user.company, o["id"])).fetchone()[0]
        s = setting(c, user.company)
        needs_approval = bool(s["double_validation"]) and gross >= s["double_validation_minor"]
        after = "to approve" if needs_approval else "purchase"
        c.execute("UPDATE purchase_order SET state=?, confirmed_at=CASE WHEN ?='purchase' THEN CURRENT_TIMESTAMP END WHERE id=?", (after, after, o["id"]))
        audit(c, user, "purchase_order", str(o["id"]), o["state"], after,
              f"발주 확정 ({gross:,}원)" + (f", {s['double_validation_minor']:,}원 이상이라 구매팀 승인 대기" if needs_approval else ""))
        emit(c, "vdf.purchase.events", "PurchaseOrderConfirmed", o["id"], {"company": user.company, "order_id": o["id"], "state": after})
        if choice == "cancel":
            for a in open_alts:
                _cancel(c, user, a["id"], f"{o['name']} 확정으로 대안 취소")
        for rid in req_lines:
            refresh_done(c, user.company, rid)
        return order_view(c, load_order(c, user, str(o["id"])))


@app.route("POST", "/purchase-orders/{order_id}/approve")
def approve_order(req):
    """주문 승인(Odoo button_approve): to approve → purchase. 사업장 구매 담당 조직의 승인자만."""
    user = resolve_user(req)
    require_role(user, "approver")
    if not is_purchase_manager(user):
        raise HttpError(403, "구매 담당 조직의 승인자만 발주를 승인할 수 있습니다.")
    with store.write() as c:
        o = load_order(c, user, req.params["order_id"])
        if o["state"] != "to approve":
            raise HttpError(409, f"승인 대기 상태에서만 승인할 수 있습니다. (현재: {PO_STATE[o['state']]})")
        c.execute("UPDATE purchase_order SET state='purchase', confirmed_at=CURRENT_TIMESTAMP, approved_by=? WHERE id=?", (user.login, o["id"]))
        audit(c, user, "purchase_order", str(o["id"]), "to approve", "purchase", req.json.get("comment") or "발주 승인")
        emit(c, "vdf.purchase.events", "PurchaseOrderConfirmed", o["id"], {"company": user.company, "order_id": o["id"], "state": "purchase"})
        return order_view(c, load_order(c, user, str(o["id"])))


def _lock(req, before, after, reason):
    user = resolve_user(req)
    require_role(user, "buyer", "approver")
    with store.write() as c:
        o = load_order(c, user, req.params["order_id"])
        if o["state"] != before:
            raise HttpError(409, f"{PO_STATE[before]} 상태에서만 할 수 있습니다. (현재: {PO_STATE[o['state']]})")
        c.execute("UPDATE purchase_order SET state=? WHERE id=?", (after, o["id"]))
        audit(c, user, "purchase_order", str(o["id"]), before, after, reason)
        return order_view(c, load_order(c, user, str(o["id"])))


@app.route("POST", "/purchase-orders/{order_id}/lock")
def lock(req):
    """잠금(Odoo button_done): 확정된 발주를 더 고치지 못하게 한다."""
    return _lock(req, "purchase", "done", "발주 잠금")


@app.route("POST", "/purchase-orders/{order_id}/unlock")
def unlock(req):
    return _lock(req, "done", "purchase", "발주 잠금 해제")


def _cancel(c, user: User, order_id, reason: str) -> dict:
    o = load_order(c, user, order_id)
    if o["state"] == "cancel":
        return o
    if o["state"] == "done":
        raise HttpError(409, "잠긴 발주는 먼저 잠금을 풀어야 취소할 수 있습니다.")
    c.execute("UPDATE purchase_order SET state='cancel' WHERE id=?", (o["id"],))
    audit(c, user, "purchase_order", str(o["id"]), o["state"], "cancel", reason)
    emit(c, "vdf.purchase.events", "PurchaseOrderCancelled", o["id"], {"company": user.company, "order_id": o["id"]})
    for (rid,) in c.execute("SELECT DISTINCT request_id FROM purchase_order_line WHERE company_id=? AND order_id=?", (user.company, o["id"])).fetchall():
        refresh_done(c, user.company, rid)
    return o


@app.route("POST", "/purchase-orders/{order_id}/cancel")
def cancel(req):
    user = resolve_user(req)
    require_role(user, "buyer")
    with store.write() as c:
        _cancel(c, user, req.params["order_id"], req.json.get("reason", "취소"))
        return order_view(c, load_order(c, user, req.params["order_id"]))


@app.route("GET", "/purchase-history")
def history(req):
    """확정된 발주 이력(발주·잠김). 기존 거래처 실적과 직전 단가를 볼 때 쓴다."""
    user = resolve_user(req)
    sql = ("SELECT h.id AS order_id, h.name, h.partner_id AS supplier, l.request_id, l.product_code AS item_code, l.qty_milli, l.unit_minor, "
           "l.tax_bp, l.delivery_on, h.confirmed_at FROM purchase_order_line l JOIN purchase_order h ON h.company_id=l.company_id AND h.id=l.order_id "
           "WHERE h.company_id=? AND h.state IN ('purchase','done') AND l.qty_milli>0")
    args: list = [user.company]
    if req.query.get("item"):
        sql += " AND l.product_code=?"; args.append(req.query["item"])
    if req.query.get("supplier"):
        sql += " AND h.partner_id=?"; args.append(req.query["supplier"])
    with store.read() as c:
        out = rows(c.execute(sql + " ORDER BY h.confirmed_at DESC, h.id DESC", args))
    for r in out:
        r["qty"] = qty(r["qty_milli"]); r["request_key"] = pr_key(r.pop("request_id"))
    return out


# ---------- 회사 구매 설정 ----------
@app.route("GET", "/settings")
def get_settings(req):
    user = resolve_user(req)
    with store.read() as c:
        s = setting(c, user.company)
    return {"double_validation": bool(s["double_validation"]), "double_validation_minor": s["double_validation_minor"]}


@app.route("PUT", "/settings")
def put_settings(req):
    """주문 승인 사용 여부와 최소 금액(Odoo 구매 설정 > Purchase Order Approval). 구매 담당 조직 승인자만 바꾼다."""
    user = resolve_user(req)
    if not is_purchase_manager(user):
        raise HttpError(403, "구매 담당 조직의 승인자만 구매 설정을 바꿀 수 있습니다.")
    d = req.json
    with store.write() as c:
        s = setting(c, user.company)
        on = int(bool(d.get("double_validation", s["double_validation"])))
        minor = int(d.get("double_validation_minor", s["double_validation_minor"]))
        c.execute("INSERT INTO purchase_setting(company_id,double_validation,double_validation_minor) VALUES (?,?,?) "
                  "ON CONFLICT(company_id) DO UPDATE SET double_validation=excluded.double_validation, double_validation_minor=excluded.double_validation_minor",
                  (user.company, on, minor))
    return {"double_validation": bool(on), "double_validation_minor": minor}
