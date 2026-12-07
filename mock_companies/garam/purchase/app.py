"""가람디스플레이 구매 서비스 (신규 B 모델, 상태 전환형).

구매요청(PR) → 공급사별 RFQ 문서 → 공급사 회신 견적 → 추천 견적 수신 → 같은 문서를 발주로 전환.
벤핏이 쓰는 곳은 두 군데다: PR 등록(POST /purchase-requests), 추천 견적 수신(POST /quote-handoffs).
발주 확정(award)은 ERP 구매 담당자의 일이며 벤핏 범위 밖이다.
"""
from datetime import date
from pathlib import Path

from garam.common import SEED_ENV, User, db_env, master, require_role, resolve_user
from kit.events import consume, emit, start_relay
from kit.web import App, HttpError, Store, need, one, qty, rows

store = Store(db_env("purchase"), Path(__file__).parent, "garam-purchase.sqlite3", SEED_ENV)
app = App("garam-purchase")
app.on_startup(store.init)
app.on_startup(lambda: start_relay(store))

STATUS = {"10": "등록", "20": "검토 완료", "30": "구매 승인"}


# ---------- 공통 ----------
def pr_id(key: str) -> int:
    raw = key.upper().removeprefix("PR-")
    if not raw.isdigit():
        raise HttpError(404, "요청을 찾을 수 없습니다.")
    return int(raw)


def pr_key(i: int) -> str:
    return f"PR-{i}"


def audit(c, user: User, entity: str, record: str, before, after, reason: str):
    c.execute("INSERT INTO audit_event(company_id,plant_code,actor,entity,record_id,before_state,after_state,reason) VALUES (?,?,?,?,?,?,?,?)",
              (user.company, user.plant, user.login, entity, record, before, after, reason))


def load_pr(c, user: User, key: str) -> dict:
    """회사·사업장이 같아야 연다. 범위 밖이면 존재 여부도 알려 주지 않고 404."""
    pr = one(c.execute("SELECT * FROM purchase_request WHERE id=? AND company_id=? AND plant_code=?",
                       (pr_id(key), user.company, user.plant)))
    if not pr:
        raise HttpError(404, "요청을 찾을 수 없습니다.")
    if user.role == "requester" and pr["requested_by"] != user.login:
        raise HttpError(404, "요청을 찾을 수 없습니다.")
    return pr


def load_order(c, user: User, order_id: str) -> dict:
    o = one(c.execute("SELECT * FROM purchase_order WHERE id=? AND company_id=? AND plant_code=?",
                      (int(order_id) if order_id.isdigit() else -1, user.company, user.plant)))
    if not o:
        raise HttpError(404, "문서를 찾을 수 없습니다.")
    return o


def item_info(company: str, code: str) -> dict:
    status, it = master(f"/internal/items/{company}/{code}")
    if status != 200:
        raise HttpError(400, f"등록되지 않은 품목입니다: {code}")
    return it


def pr_lines(c, company: str, rid: int, exclude_order: int | None = None) -> list[dict]:
    lines = rows(c.execute(
        "SELECT line_no, product_code, uom_code, qty_milli AS requested_milli FROM purchase_request_line "
        "WHERE company_id=? AND request_id=? ORDER BY line_no", (company, rid)))
    for ln in lines:
        sql = ("SELECT COALESCE(SUM(l.qty_milli),0) FROM purchase_order_line l JOIN purchase_order h "
               "ON h.company_id=l.company_id AND h.id=l.order_id WHERE h.state='purchase' AND l.company_id=? "
               "AND l.request_id=? AND l.request_idx=?")
        args = [company, rid, ln["line_no"]]
        if exclude_order is not None:
            sql += " AND l.order_id<>?"; args.append(exclude_order)
        ln["ordered_milli"] = c.execute(sql, args).fetchone()[0]
        ln["remaining_milli"] = ln["requested_milli"] - ln["ordered_milli"]
    return lines


def stamp(c, company: str, record: str, after: str) -> dict | None:
    return one(c.execute("SELECT actor AS by, happened_at AS at FROM audit_event WHERE company_id=? AND entity='purchase_request' "
                         "AND record_id=? AND after_state=? ORDER BY id DESC LIMIT 1", (company, record, after)))


def pr_view(c, user: User, pr: dict, detail: bool) -> dict:
    key = pr_key(pr["id"])
    out = {
        "request_key": key, "company": pr["company_id"], "plant": pr["plant_code"],
        "requested_by": pr["requested_by"], "requested_on": pr["requested_on"], "need_by": pr["need_by"],
        "reason": pr["reason"], "status": {"code": pr["pa_001"], "label": STATUS.get(pr["pa_001"], pr["pa_001"])},
        "review": stamp(c, pr["company_id"], key, "20"), "approval": stamp(c, pr["company_id"], key, "30"),
    }
    lines = pr_lines(c, pr["company_id"], pr["id"])
    out["lines"] = []
    for ln in lines:
        row = {"line_no": ln["line_no"], "item_code": ln["product_code"], "uom": ln["uom_code"],
               "requested": qty(ln["requested_milli"]), "ordered": qty(ln["ordered_milli"]),
               "remaining": qty(ln["remaining_milli"]), "requested_milli": ln["requested_milli"],
               "ordered_milli": ln["ordered_milli"], "remaining_milli": ln["remaining_milli"]}
        if detail:
            it = item_info(pr["company_id"], ln["product_code"])
            row.update(item_name=it["name"], specification=it["specification"], uom_label=it["uom_label"])
        out["lines"].append(row)
    if detail:
        out["documents"] = rows(c.execute(
            "SELECT id AS order_id, name, partner_id AS supplier, alternative_group, state FROM purchase_order "
            "WHERE company_id=? AND request_id=? ORDER BY id", (pr["company_id"], pr["id"])))
        out["handoffs"] = [h["approval_key"] for h in rows(c.execute(
            "SELECT approval_key FROM quote_handoff WHERE company_id=? AND request_key=? ORDER BY created_at", (pr["company_id"], key)))]
        out["history"] = rows(c.execute(
            "SELECT actor, before_state, after_state, reason, happened_at FROM audit_event WHERE company_id=? AND record_id=? ORDER BY id",
            (pr["company_id"], key)))
    return out


# ---------- 구매요청 ----------
@app.route("POST", "/purchase-requests")
def create_pr(req):
    """벤핏 쓰기 지점 1 (수행계획서 v0.9 사용 흐름 2번). 요청자 본인 계정으로 등록한다."""
    user = resolve_user(req)
    require_role(user, "requester", "buyer")
    data = req.json
    need_by, reason, lines = need(data, "need_by", "reason", "lines")
    requested_on = data.get("requested_on") or date.today().isoformat()
    if not isinstance(lines, list):
        raise HttpError(400, "lines 는 배열이어야 합니다.")
    checked = []
    for i, ln in enumerate(lines, 1):
        code = ln.get("item_code")
        milli = ln.get("qty_milli") if ln.get("qty_milli") is not None else (int(round(float(ln.get("qty", 0)) * 1000)))
        if not code or milli <= 0:
            raise HttpError(400, f"{i}번 라인의 item_code 와 수량(qty 또는 qty_milli)이 필요합니다.")
        it = item_info(user.company, code)
        checked.append((i, code, it["uom_code"], milli))
    with store.write() as c:
        cur = c.execute("INSERT INTO purchase_request(company_id,plant_code,requested_by,requested_on,need_by,reason,pa_001) VALUES (?,?,?,?,?,?,'10')",
                        (user.company, user.plant, user.login, requested_on, need_by, reason))
        rid = cur.lastrowid
        c.executemany("INSERT INTO purchase_request_line VALUES (?,?,?,?,?,?)", [(user.company, rid, *x) for x in checked])
        audit(c, user, "purchase_request", pr_key(rid), None, "10", data.get("source", "구매요청 등록"))
        return 201, pr_view(c, user, load_pr(c, user, pr_key(rid)), detail=False)


@app.route("GET", "/purchase-requests")
def list_pr(req):
    user = resolve_user(req)
    sql = "SELECT * FROM purchase_request WHERE company_id=? AND plant_code=?"
    args: list = [user.company, user.plant]
    if user.role == "requester":
        sql += " AND requested_by=?"; args.append(user.login)
    if req.query.get("status"):
        sql += " AND pa_001=?"; args.append(req.query["status"])
    with store.read() as c:
        return [pr_view(c, user, pr, detail=False) for pr in rows(c.execute(sql + " ORDER BY id DESC", args))]


@app.route("GET", "/purchase-requests/{key}")
def get_pr(req):
    user = resolve_user(req)
    with store.read() as c:
        return pr_view(c, user, load_pr(c, user, req.params["key"]), detail=True)


def _transition(req, roles, before, after, label):
    user = resolve_user(req)
    require_role(user, *roles)
    with store.write() as c:
        pr = load_pr(c, user, req.params["key"])
        if pr["pa_001"] != before:
            raise HttpError(409, f"{STATUS[before]} 상태에서만 {label}할 수 있습니다. (현재: {STATUS.get(pr['pa_001'])})")
        c.execute("UPDATE purchase_request SET pa_001=? WHERE id=?", (after, pr["id"]))
        audit(c, user, "purchase_request", pr_key(pr["id"]), before, after, req.json.get("comment") or label)
        return pr_view(c, user, load_pr(c, user, req.params["key"]), detail=True)


@app.route("POST", "/purchase-requests/{key}/review")
def review_pr(req):
    return _transition(req, ("buyer",), "10", "20", "검토 완료")


@app.route("POST", "/purchase-requests/{key}/approve")
def approve_pr(req):
    return _transition(req, ("approver",), "20", "30", "구매 승인")


# ---------- RFQ (공급사별 문서) ----------
@app.route("POST", "/purchase-requests/{key}/rfqs")
def create_rfqs(req):
    """공급사마다 draft 문서를 하나씩 만든다. 남은 수량만큼 라인을 만든다."""
    user = resolve_user(req)
    require_role(user, "buyer")
    data = req.json
    (suppliers,) = need(data, "suppliers")
    with store.write() as c:
        pr = load_pr(c, user, req.params["key"])
        if pr["pa_001"] != "30":
            raise HttpError(409, "구매 승인된 요청에서만 RFQ를 만들 수 있습니다.")
        group = data.get("alternative_group") or f"T-{pr['id']}"
        status, plant = master(f"/internal/plants/{user.company}/{user.plant}")
        lines = [ln for ln in pr_lines(c, user.company, pr["id"]) if ln["remaining_milli"] > 0
                 and (not data.get("line_nos") or ln["line_no"] in data["line_nos"])]
        if not lines:
            raise HttpError(409, "RFQ로 보낼 잔량이 없습니다.")
        created = []
        for s in suppliers:
            vendor, contact = s.get("supplier"), s.get("contact", "S1")
            st, ct = master(f"/internal/contacts/{user.company}/{vendor}/{contact}")
            if st != 200 or not ct.get("active"):
                raise HttpError(400, f"사용할 수 없는 거래처입니다: {vendor}/{contact}")
            cur = c.execute("INSERT INTO purchase_order(company_id,name,request_id,alternative_group,partner_id,contact_code,plant_code,currency,ship_to,state) "
                            "VALUES (?,?,?,?,?,?,?,?,?,'draft')",
                            (user.company, f"{group}-{vendor}", pr["id"], group, vendor, contact, user.plant, "KRW", plant["ship_to"]))
            oid = cur.lastrowid
            for n, ln in enumerate(lines, 1):
                c.execute("INSERT INTO purchase_order_line(company_id,order_id,line_no,request_id,request_idx,product_code,uom_code,qty_milli) VALUES (?,?,?,?,?,?,?,?)",
                          (user.company, oid, n, pr["id"], ln["line_no"], ln["product_code"], ln["uom_code"], ln["remaining_milli"]))
            audit(c, user, "purchase_order", str(oid), None, "draft", f"{pr_key(pr['id'])} RFQ 생성 ({vendor})")
            created.append(order_view(c, load_order(c, user, str(oid))))
        return 201, {"request_key": pr_key(pr["id"]), "alternative_group": group, "documents": created}


def order_view(c, o: dict) -> dict:
    lines = rows(c.execute("SELECT line_no, request_idx, product_code AS item_code, uom_code, qty_milli, unit_minor, tax_bp, delivery_on, net_minor, tax_minor "
                           "FROM purchase_order_line WHERE company_id=? AND order_id=? ORDER BY line_no", (o["company_id"], o["id"])))
    for ln in lines:
        ln["qty"] = qty(ln["qty_milli"])
        ln["request_line"] = f"{pr_key(o['request_id'])}/{ln['request_idx']}"
    award = one(c.execute("SELECT offer_id, actor, awarded_at FROM award WHERE company_id=? AND order_id=?", (o["company_id"], o["id"])))
    total_net = sum(ln["net_minor"] or 0 for ln in lines)
    total_tax = sum(ln["tax_minor"] or 0 for ln in lines)
    return {"order_id": o["id"], "name": o["name"], "request_key": pr_key(o["request_id"]), "supplier": o["partner_id"],
            "contact": o["contact_code"], "alternative_group": o["alternative_group"], "state": o["state"], "currency": o["currency"],
            "lines": lines, "award": award, "total": {"net_minor": total_net, "tax_minor": total_tax, "gross_minor": total_net + total_tax}}


@app.route("GET", "/purchase-orders/{order_id}")
def get_order(req):
    user = resolve_user(req)
    with store.read() as c:
        return order_view(c, load_order(c, user, req.params["order_id"]))


@app.route("POST", "/purchase-orders/{order_id}/sent")
def mark_sent(req):
    user = resolve_user(req)
    require_role(user, "buyer")
    with store.write() as c:
        return _sent(c, user, req.params["order_id"], "견적요청 발송 처리")


def _sent(c, user, order_id, reason):
    o = load_order(c, user, order_id)
    if o["state"] == "draft":
        c.execute("UPDATE purchase_order SET state='sent' WHERE id=?", (o["id"],))
        audit(c, user, "purchase_order", str(o["id"]), "draft", "sent", reason)
    return order_view(c, load_order(c, user, order_id))


def on_mail_dispatched(c, event):
    """메일 서비스가 RFQ 메일 첫 발송에 성공했다 → 문서를 draft → sent 로."""
    d = event["data"]
    _sent(c, User(d["company"], d["plant"], d["login"], "", ""), str(d["order_id"]), f"견적요청 메일 {d['message_id']} 발송")


app.on_startup(lambda: consume(store, "garam-purchase", ["garam.mail.events"], {"MailDispatched": on_mail_dispatched}))


@app.route("GET", "/internal/purchase-orders/{order_id}")
def internal_order(req):
    user = resolve_user(req)
    with store.read() as c:
        return order_view(c, load_order(c, user, req.params["order_id"]))


# ---------- 공급사 회신 견적 ----------
@app.route("POST", "/purchase-orders/{order_id}/offers")
def add_offer(req):
    user = resolve_user(req)
    require_role(user, "buyer")
    data = req.json
    external, valid_till, lines = need(data, "external_number", "valid_till", "lines")
    with store.write() as c:
        o = load_order(c, user, req.params["order_id"])
        if o["state"] not in ("draft", "sent"):
            raise HttpError(409, f"{o['state']} 상태 문서에는 견적을 등록할 수 없습니다.")
        rev = c.execute("SELECT COALESCE(MAX(revision),0)+1 FROM vendor_offer WHERE company_id=? AND order_id=?", (user.company, o["id"])).fetchone()[0]
        cur = c.execute("INSERT INTO vendor_offer(company_id,order_id,revision,external_number,valid_till,attachment_id) VALUES (?,?,?,?,?,?)",
                        (user.company, o["id"], rev, external, valid_till, data.get("attachment_id")))
        oid = cur.lastrowid
        for ln in lines:
            milli = ln.get("offered_milli") or int(round(float(ln.get("offered_qty", 0)) * 1000))
            c.execute("INSERT INTO vendor_offer_line VALUES (?,?,?,?,?,?,?,?)",
                      (user.company, oid, o["id"], ln["order_line"], milli, ln["unit_minor"], ln.get("tax_bp", 1000), ln["delivery_on"]))
        audit(c, user, "vendor_offer", str(oid), None, f"rev{rev}", f"{o['name']} 회신 견적 등록")
        return 201, offer_view(c, user.company, oid)


def offer_view(c, company: str, offer_id: int) -> dict:
    o = one(c.execute("SELECT v.*, h.partner_id AS supplier, h.request_id FROM vendor_offer v JOIN purchase_order h ON h.company_id=v.company_id AND h.id=v.order_id "
                      "WHERE v.company_id=? AND v.id=?", (company, offer_id)))
    lines = rows(c.execute("SELECT v.order_line, l.product_code AS item_code, l.request_idx, v.offered_milli, v.unit_minor, v.tax_bp, v.delivery_on "
                           "FROM vendor_offer_line v JOIN purchase_order_line l ON l.company_id=v.company_id AND l.order_id=v.order_id AND l.line_no=v.order_line "
                           "WHERE v.company_id=? AND v.offer_id=? ORDER BY v.order_line", (company, offer_id)))
    net = tax = 0
    for ln in lines:
        ln["offered"] = qty(ln["offered_milli"])
        ln["net_minor"] = (ln["offered_milli"] * ln["unit_minor"] + 500) // 1000
        ln["tax_minor"] = (ln["net_minor"] * ln["tax_bp"] + 5000) // 10000
        net += ln["net_minor"]; tax += ln["tax_minor"]
    latest = c.execute("SELECT MAX(revision) FROM vendor_offer WHERE company_id=? AND order_id=?", (company, o["order_id"])).fetchone()[0]
    return {"offer_id": o["id"], "order_id": o["order_id"], "supplier": o["supplier"], "request_key": pr_key(o["request_id"]),
            "revision": o["revision"], "is_latest": o["revision"] == latest, "external_number": o["external_number"],
            "valid_till": o["valid_till"], "attachment_id": o["attachment_id"], "received_at": o["received_at"],
            "lines": lines, "total": {"net_minor": net, "tax_minor": tax, "gross_minor": net + tax}}


@app.route("GET", "/purchase-requests/{key}/offers")
def compare_offers(req):
    """견적 비교용. 문서마다 최신 회신 견적 한 건씩."""
    user = resolve_user(req)
    with store.read() as c:
        pr = load_pr(c, user, req.params["key"])
        latest = rows(c.execute(
            "SELECT v.id FROM vendor_offer v JOIN purchase_order h ON h.company_id=v.company_id AND h.id=v.order_id "
            "WHERE h.company_id=? AND h.request_id=? AND h.state<>'cancel' AND v.revision=(SELECT MAX(revision) FROM vendor_offer x WHERE x.company_id=v.company_id AND x.order_id=v.order_id) "
            "ORDER BY h.id", (user.company, pr["id"])))
        return {"request_key": pr_key(pr["id"]), "need_by": pr["need_by"], "offers": [offer_view(c, user.company, r["id"]) for r in latest]}


# ---------- 추천 견적 수신 (벤핏 쓰기 지점 2) ----------
@app.route("POST", "/quote-handoffs")
def receive_handoff(req):
    """수행계획서 v0.9 사용 흐름 15번 / 기능 15: 추천 업체 전부의 견적을 순위와 함께 받는다.
    발주는 만들지 않는다. 같은 approval_key 로 다시 보내면 처음 결과를 돌려준다."""
    user = resolve_user(req)
    require_role(user, "buyer")
    data = req.json
    key, approval_key, reason, offer_ids = need(data, "request_key", "approval_key", "selection_reason", "offer_ids")
    with store.write() as c:
        pr = load_pr(c, user, key)
        if pr["pa_001"] != "30":
            raise HttpError(409, "구매 승인된 요청만 추천 견적을 받을 수 있습니다.")
        prev = one(c.execute("SELECT * FROM quote_handoff WHERE company_id=? AND approval_key=?", (user.company, approval_key)))
        wanted = [str(x) for x in offer_ids]
        if prev:
            had = [r["native_offer_key"] for r in rows(c.execute(
                "SELECT native_offer_key FROM quote_handoff_offer WHERE company_id=? AND approval_key=? ORDER BY rank", (user.company, approval_key)))]
            if prev["request_key"] != pr_key(pr["id"]) or had != wanted:
                raise HttpError(409, "같은 approval_key 로 다른 내용이 이미 전송되었습니다.")
            return 200, handoff_view(c, user.company, approval_key, replay=True)
        if len(set(wanted)) != len(wanted):
            raise HttpError(400, "같은 견적이 두 번 들어 있습니다.")
        for oid in wanted:
            ov = one(c.execute("SELECT v.revision, v.order_id, h.request_id, h.state FROM vendor_offer v JOIN purchase_order h ON h.company_id=v.company_id AND h.id=v.order_id "
                               "WHERE v.company_id=? AND v.id=?", (user.company, int(oid) if oid.isdigit() else -1)))
            if not ov or ov["request_id"] != pr["id"]:
                raise HttpError(400, f"이 요청의 견적이 아닙니다: {oid}")
            latest = c.execute("SELECT MAX(revision) FROM vendor_offer WHERE company_id=? AND order_id=?", (user.company, ov["order_id"])).fetchone()[0]
            if ov["revision"] != latest or ov["state"] == "cancel":
                raise HttpError(409, f"최신 견적이 아니거나 취소된 문서입니다: {oid}")
        c.execute("INSERT INTO quote_handoff(company_id,plant_code,approval_key,request_key,actor,selection_reason) VALUES (?,?,?,?,?,?)",
                  (user.company, user.plant, approval_key, pr_key(pr["id"]), user.login, reason))
        c.executemany("INSERT INTO quote_handoff_offer VALUES (?,?,?,?)", [(user.company, approval_key, oid, i) for i, oid in enumerate(wanted, 1)])
        audit(c, user, "quote_handoff", approval_key, None, "received", f"{pr_key(pr['id'])} 추천 견적 {len(wanted)}건 수신")
        return 201, handoff_view(c, user.company, approval_key, replay=False)


def handoff_view(c, company: str, approval_key: str, replay: bool) -> dict:
    h = one(c.execute("SELECT * FROM quote_handoff WHERE company_id=? AND approval_key=?", (company, approval_key)))
    offers = rows(c.execute("SELECT native_offer_key, rank FROM quote_handoff_offer WHERE company_id=? AND approval_key=? ORDER BY rank", (company, approval_key)))
    return {"approval_key": approval_key, "request_key": h["request_key"], "actor": h["actor"], "selection_reason": h["selection_reason"],
            "received_at": h["created_at"], "replay": replay,
            "offers": [{"rank": o["rank"], **offer_view(c, company, int(o["native_offer_key"]))} for o in offers]}


@app.route("GET", "/quote-handoffs")
def list_handoffs(req):
    user = resolve_user(req)
    with store.read() as c:
        sql = "SELECT approval_key FROM quote_handoff WHERE company_id=? AND plant_code=?"
        args: list = [user.company, user.plant]
        if req.query.get("request_key"):
            sql += " AND request_key=?"; args.append(req.query["request_key"].upper())
        return [handoff_view(c, user.company, r["approval_key"], replay=False) for r in rows(c.execute(sql + " ORDER BY created_at", args))]


# ---------- 발주 확정·취소 (ERP 구매 담당자의 일) ----------
@app.route("POST", "/purchase-orders/{order_id}/award")
def award(req):
    """선택한 견적으로 같은 문서를 발주(purchase)로 바꾼다. lines 로 품목별 수량을 줄일 수 있다(부분 발주)."""
    user = resolve_user(req)
    require_role(user, "buyer")
    data = req.json
    (offer_id,) = need(data, "offer_id")
    with store.write() as c:
        o = load_order(c, user, req.params["order_id"])
        if o["state"] not in ("draft", "sent"):
            raise HttpError(409, f"{o['state']} 상태 문서는 발주할 수 없습니다.")
        offer = one(c.execute("SELECT * FROM vendor_offer WHERE company_id=? AND id=? AND order_id=?", (user.company, int(offer_id), o["id"])))
        if not offer:
            raise HttpError(400, "이 문서의 견적이 아닙니다.")
        olines = {r["order_line"]: r for r in rows(c.execute("SELECT * FROM vendor_offer_line WHERE company_id=? AND offer_id=?", (user.company, offer["id"])))}
        wanted = {ln["order_line"]: (ln.get("qty_milli") if ln.get("qty_milli") is not None else int(round(float(ln.get("qty", 0)) * 1000)))
                  for ln in data.get("lines", [])} if data.get("lines") else {k: v["offered_milli"] for k, v in olines.items()}
        req_lines = {ln["line_no"]: ln for ln in pr_lines(c, user.company, o["request_id"], exclude_order=o["id"])}
        plines = rows(c.execute("SELECT * FROM purchase_order_line WHERE company_id=? AND order_id=?", (user.company, o["id"])))
        if not any(v > 0 for v in wanted.values()):
            raise HttpError(400, "발주 수량이 모두 0입니다.")
        for pl in plines:
            m = wanted.get(pl["line_no"], 0)
            if m and pl["line_no"] not in olines:
                raise HttpError(400, f"{pl['line_no']}번 라인에 견적이 없습니다.")
            if m > (olines.get(pl["line_no"]) or {}).get("offered_milli", 0):
                raise HttpError(409, f"{pl['line_no']}번 라인: 견적 수량보다 많이 발주할 수 없습니다.")
            rl = req_lines[pl["request_idx"]]
            if m > rl["remaining_milli"]:
                raise HttpError(409, f"요청 {pr_key(o['request_id'])}/{pl['request_idx']} 잔량({qty(rl['remaining_milli'])})보다 많이 발주할 수 없습니다.",
                                remaining=qty(rl["remaining_milli"]), requested=qty(m))
            ol = olines.get(pl["line_no"])
            c.execute("UPDATE purchase_order_line SET qty_milli=?, unit_minor=?, tax_bp=?, delivery_on=? WHERE company_id=? AND order_id=? AND line_no=?",
                      (m, ol["unit_minor"] if ol else None, ol["tax_bp"] if ol else None, ol["delivery_on"] if ol else None, user.company, o["id"], pl["line_no"]))
        c.execute("UPDATE purchase_order SET state='purchase' WHERE id=?", (o["id"],))
        c.execute("INSERT INTO award(company_id,order_id,offer_id,actor) VALUES (?,?,?,?)", (user.company, o["id"], offer["id"], user.login))
        audit(c, user, "purchase_order", str(o["id"]), o["state"], "purchase", f"견적 {offer['id']}로 발주 확정")
        emit(c, "garam.purchase.events", "PurchaseOrderAwarded", o["id"], {"company": user.company, "order_id": o["id"], "offer_id": offer["id"]})
        return order_view(c, load_order(c, user, str(o["id"])))


@app.route("POST", "/purchase-orders/{order_id}/cancel")
def cancel(req):
    user = resolve_user(req)
    require_role(user, "buyer")
    with store.write() as c:
        o = load_order(c, user, req.params["order_id"])
        if o["state"] == "cancel":
            return order_view(c, o)
        c.execute("UPDATE purchase_order SET state='cancel' WHERE id=?", (o["id"],))
        audit(c, user, "purchase_order", str(o["id"]), o["state"], "cancel", req.json.get("reason", "취소"))
        emit(c, "garam.purchase.events", "PurchaseOrderCancelled", o["id"], {"company": user.company, "order_id": o["id"]})
        return order_view(c, load_order(c, user, str(o["id"])))


@app.route("GET", "/purchase-history")
def history(req):
    """발주 확정 이력. 벤핏이 기존 거래처 실적과 직전 단가를 볼 때 쓴다."""
    user = resolve_user(req)
    sql = ("SELECT h.id AS order_id, h.name, h.partner_id AS supplier, h.request_id, l.product_code AS item_code, l.qty_milli, l.unit_minor, "
           "l.tax_bp, l.delivery_on, a.awarded_at FROM purchase_order_line l JOIN purchase_order h ON h.company_id=l.company_id AND h.id=l.order_id "
           "LEFT JOIN award a ON a.company_id=h.company_id AND a.order_id=h.id WHERE h.company_id=? AND h.state='purchase' AND l.qty_milli>0")
    args: list = [user.company]
    if req.query.get("item"):
        sql += " AND l.product_code=?"; args.append(req.query["item"])
    if req.query.get("supplier"):
        sql += " AND h.partner_id=?"; args.append(req.query["supplier"])
    with store.read() as c:
        out = rows(c.execute(sql + " ORDER BY a.awarded_at DESC", args))
    for r in out:
        r["qty"] = qty(r["qty_milli"]); r["request_key"] = pr_key(r.pop("request_id"))
    return out
