"""도담푸드 구매 서비스 (K-ERP 참고 모델): 청구품의 → 발주.

벤핏이 쓰는 곳: 청구품의 등록(POST .../approval-requests), 추천 견적 접수함(POST .../quote-inbox).
발주는 ERP 구매 담당자의 일이다. 단가 출처 네 가지와 잔량 규칙을 여기서 강제한다.
"""
from datetime import date, datetime
from pathlib import Path

from dodam.common import COMPANY, PUR_ORD, PUR_REQ, QT_IN, SEED_ENV, URLS, authorize, db_env, master
from kit.events import consume
from kit.web import App, HttpError, Store, call, need, one, qty, rows

store = Store(db_env("purchase"), Path(__file__).parent, "dodam-purchase.sqlite3", SEED_ENV)
app = App("dodam-purchase")
app.on_startup(store.init)


def on_stock_posted(c, event):
    """입고 서비스가 재고에 반영했다 → 발주 라인별 반영 수량 사본에 기록한다."""
    d = event["data"]
    c.execute("INSERT OR IGNORE INTO order_line_receipt VALUES (?,?,?,?,?,?,?)",
              (COMPANY, d["site"], d["order_no"], d["order_line"], d["receipt_no"], d["qty_milli"], d["posted_at"]))


app.on_startup(lambda: consume(store, "dodam-purchase", ["dodam.receiving.events"], {"StockPosted": on_stock_posted}))


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def next_no(c, table: str, col: str, prefix: str, site: str, day: str) -> str:
    base = f"{prefix}{day.replace('-', '')}"
    n = c.execute(f"SELECT count(*) FROM {table} WHERE company_code=? AND site_code=? AND {col} LIKE ?", (COMPANY, site, base + "%")).fetchone()[0]
    return f"{base}{n + 1:03d}"


def to_milli(ln: dict, qty_key="qty", milli_key="qty_milli") -> int:
    if ln.get(milli_key) is not None:
        return int(ln[milli_key])
    return int(round(float(ln.get(qty_key) or 0) * 1000))


def load_request(c, site: str, no: str) -> dict:
    r = one(c.execute("SELECT * FROM approval_request WHERE company_code=? AND site_code=? AND request_no=?", (COMPANY, site, no)))
    if not r:
        raise HttpError(404, "청구품의를 찾을 수 없습니다.")
    return r


def ordered_milli(c, site: str, no: str, line: int) -> int:
    return c.execute(
        "SELECT COALESCE(SUM(l.ordered_qty_milli),0) FROM purchase_order_line l JOIN purchase_order h "
        "ON h.company_code=l.company_code AND h.site_code=l.site_code AND h.order_no=l.order_no "
        "WHERE l.company_code=? AND l.site_code=? AND l.source_request=? AND l.source_request_line=? AND h.order_state='issued'",
        (COMPANY, site, no, line)).fetchone()[0]


def request_view(c, r: dict, detail: bool) -> dict:
    site, no = r["site_code"], r["request_no"]
    lines = rows(c.execute("SELECT line_no, item_code, requested_qty_milli FROM approval_request_line WHERE company_code=? AND site_code=? AND request_no=? ORDER BY line_no",
                           (COMPANY, site, no)))
    for ln in lines:
        o = ordered_milli(c, site, no, ln["line_no"])
        ln.update(ordered_qty_milli=o, remaining_qty_milli=ln["requested_qty_milli"] - o,
                  requested=qty(ln["requested_qty_milli"]), ordered=qty(o), remaining=qty(ln["requested_qty_milli"] - o))
        if detail:
            st, it = master(f"/internal/items/{ln['item_code']}")
            if st == 200:
                ln.update(item_name=it["name"], spec=it["spec"], uom_code=it["uom_code"])
    out = {"site": site, "request_no": no, "requested_by": r["requested_by"], "requested_on": r["requested_on"], "need_by": r["need_by"],
           "reason": r["reason"], "approval_state": r["approval_state"], "approved_by": r["approved_by"], "approved_at": r["approved_at"],
           "closed": None if not r["closed_at"] else {"at": r["closed_at"], "by": r["closed_by"], "reason": r["closure_reason"]},
           "lines": lines}
    if detail:
        out["orders"] = rows(c.execute(
            "SELECT DISTINCT h.order_no, h.vendor_code, h.order_state FROM purchase_order h JOIN purchase_order_line l "
            "ON l.company_code=h.company_code AND l.site_code=h.site_code AND l.order_no=h.order_no "
            "WHERE h.company_code=? AND h.site_code=? AND l.source_request=? ORDER BY h.order_no", (COMPANY, site, no)))
        out["quote_inbox"] = [x["handoff_key"] for x in rows(c.execute(
            "SELECT handoff_key FROM quote_inbox WHERE company_code=? AND site_code=? AND request_no=? ORDER BY received_at", (COMPANY, site, no)))]
    return out


# ---------- 청구품의 ----------
@app.route("POST", "/sites/{site}/approval-requests")
def create_request(req):
    """벤핏 쓰기 지점 1. submit=true 면 바로 상신(submitted)한다."""
    site = req.params["site"]
    emp = authorize(req, PUR_REQ, "create")
    data = req.json
    reason, lines = need(data, "reason", "lines")
    checked = []
    for i, ln in enumerate(lines, 1):
        code, m = ln.get("item_code"), to_milli(ln)
        if not code or m <= 0:
            raise HttpError(400, f"{i}번 라인의 item_code 와 수량이 필요합니다.")
        if master(f"/internal/items/{code}")[0] != 200:
            raise HttpError(400, f"등록되지 않은 품목입니다: {code}")
        checked.append((i, code, m))
    today = data.get("requested_on") or date.today().isoformat()
    with store.write() as c:
        no = next_no(c, "approval_request", "request_no", "QP", site, today)
        c.execute("INSERT INTO approval_request(company_code,site_code,request_no,requested_by,requested_on,need_by,reason,approval_state) VALUES (?,?,?,?,?,?,?,?)",
                  (COMPANY, site, no, emp, today, data.get("need_by"), reason, "submitted" if data.get("submit") else "draft"))
        c.executemany("INSERT INTO approval_request_line VALUES (?,?,?,?,?,?)", [(COMPANY, site, no, *x) for x in checked])
        return 201, request_view(c, load_request(c, site, no), detail=False)


@app.route("GET", "/sites/{site}/approval-requests")
def list_requests(req):
    site = req.params["site"]
    authorize(req, PUR_REQ, "read")
    sql = "SELECT * FROM approval_request WHERE company_code=? AND site_code=?"
    args: list = [COMPANY, site]
    if req.query.get("state"):
        sql += " AND approval_state=?"; args.append(req.query["state"])
    if req.query.get("open") == "1":
        sql += " AND closed_at IS NULL"
    with store.read() as c:
        return [request_view(c, r, detail=False) for r in rows(c.execute(sql + " ORDER BY request_no DESC", args))]


@app.route("GET", "/sites/{site}/approval-requests/{no}")
def get_request(req):
    site = req.params["site"]
    authorize(req, PUR_REQ, "read")
    with store.read() as c:
        return request_view(c, load_request(c, site, req.params["no"]), detail=True)


def _move(req, action, frm, to, extra=""):
    site = req.params["site"]
    emp = authorize(req, PUR_REQ, action)
    with store.write() as c:
        r = load_request(c, site, req.params["no"])
        if r["closed_at"]:
            raise HttpError(409, "종결된 청구품의입니다.")
        if r["approval_state"] not in frm:
            raise HttpError(409, f"{r['approval_state']} 상태에서는 할 수 없습니다.")
        c.execute(f"UPDATE approval_request SET approval_state=?{extra} WHERE company_code=? AND site_code=? AND request_no=?",
                  (to, *((emp, now()) if extra else ()), COMPANY, site, r["request_no"]))
        return request_view(c, load_request(c, site, r["request_no"]), detail=True)


@app.route("POST", "/sites/{site}/approval-requests/{no}/submit")
def submit(req):
    return _move(req, "create", ("draft", "rejected"), "submitted")


@app.route("POST", "/sites/{site}/approval-requests/{no}/approve")
def approve(req):
    return _move(req, "approve", ("submitted",), "approved", ", approved_by=?, approved_at=?")


@app.route("POST", "/sites/{site}/approval-requests/{no}/reject")
def reject(req):
    return _move(req, "approve", ("submitted",), "rejected")


@app.route("POST", "/sites/{site}/approval-requests/{no}/close")
def close_request(req):
    """종결. 문서와 수량은 그대로 두고, 이후 발주만 막는다. 사유는 필수."""
    site = req.params["site"]
    emp = authorize(req, PUR_REQ, "close")
    (reason,) = need(req.json, "reason")
    with store.write() as c:
        r = load_request(c, site, req.params["no"])
        if r["closed_at"]:
            raise HttpError(409, "이미 종결되었습니다.")
        c.execute("UPDATE approval_request SET closed_at=?, closed_by=?, closure_reason=? WHERE company_code=? AND site_code=? AND request_no=?",
                  (now(), emp, reason, COMPANY, site, r["request_no"]))
        return request_view(c, load_request(c, site, r["request_no"]), detail=True)


# ---------- 발주 ----------
def order_view(c, site: str, no: str) -> dict:
    h = one(c.execute("SELECT * FROM purchase_order WHERE company_code=? AND site_code=? AND order_no=?", (COMPANY, site, no)))
    if not h:
        raise HttpError(404, "발주를 찾을 수 없습니다.")
    lines = rows(c.execute(
        "SELECT l.line_no, l.source_request, l.source_request_line, r.item_code, l.ordered_qty_milli, l.price_basis, l.price_id, "
        "(SELECT COALESCE(SUM(x.qty_milli),0) FROM order_line_receipt x WHERE x.company_code=l.company_code AND x.site_code=l.site_code "
        "AND x.order_no=l.order_no AND x.order_line=l.line_no) AS posted_qty_milli, "
        "l.prior_order_site, l.prior_order_no, l.prior_order_line, l.currency, l.unit_price_minor FROM purchase_order_line l "
        "JOIN approval_request_line r ON r.company_code=l.company_code AND r.site_code=l.site_code AND r.request_no=l.source_request AND r.line_no=l.source_request_line "
        "WHERE l.company_code=? AND l.site_code=? AND l.order_no=? ORDER BY l.line_no", (COMPANY, site, no)))
    total = 0
    for ln in lines:
        ln["ordered"] = qty(ln["ordered_qty_milli"])
        ln["posted"] = qty(ln["posted_qty_milli"])
        ln["amount_minor"] = (ln["ordered_qty_milli"] * ln["unit_price_minor"] + 500) // 1000
        total += ln["amount_minor"]
        if ln["prior_order_no"]:
            ln["prior"] = {"site": ln.pop("prior_order_site"), "order_no": ln.pop("prior_order_no"), "line": ln.pop("prior_order_line")}
        else:
            for k in ("prior_order_site", "prior_order_no", "prior_order_line"):
                ln.pop(k)
    return {"site": site, "order_no": no, "vendor_code": h["vendor_code"], "policy_version": h["policy_version"], "ordered_on": h["ordered_on"],
            "ordered_by": h["ordered_by"], "order_state": h["order_state"],
            "closed": None if not h["closed_at"] else {"at": h["closed_at"], "by": h["closed_by"], "reason": h["closure_reason"]},
            "lines": lines, "supply_amount_minor": total}


def _price_for(c, site: str, ln: dict, item: str, vendor: str, ordered_on: str) -> tuple[str | None, tuple, str, int]:
    """단가 출처 규칙. 반환: (price_id, prior(site,no,line), currency, unit_price)"""
    basis = ln.get("price_basis")
    if basis in ("item", "vendor"):
        pid = ln.get("price_id")
        if not pid:
            raise HttpError(400, f"price_basis={basis} 에는 price_id 가 필요합니다.")
        st, p = master(f"/internal/prices/{pid}")
        if st != 200:
            raise HttpError(400, f"단가 버전이 없습니다: {pid}")
        if p["item_code"] != item:
            raise HttpError(409, f"단가 {pid} 는 다른 품목({p['item_code']})의 단가입니다.")
        if basis == "item" and p["vendor_code"] is not None:
            raise HttpError(409, f"공통 품목 단가가 아닙니다: {pid} (거래처 {p['vendor_code']} 단가)")
        if basis == "vendor" and p["vendor_code"] != vendor:
            raise HttpError(409, f"발주 거래처({vendor})의 단가가 아닙니다: {pid}")
        if not (p["valid_from"] <= ordered_on and (p["valid_to"] is None or ordered_on < p["valid_to"])):
            raise HttpError(409, f"발주일 {ordered_on} 에 유효하지 않은 단가입니다: {pid} ({p['valid_from']} ~ {p['valid_to'] or ''})")
        return pid, (None, None, None), p["currency"], p["unit_price_minor"]
    if basis in ("last_item", "last_vendor"):
        prior = ln.get("prior") or {}
        psite, pno, pline = prior.get("site", site), prior.get("order_no"), prior.get("line")
        if not pno or not pline:
            raise HttpError(400, f"price_basis={basis} 에는 prior.order_no 와 prior.line 이 필요합니다.")
        pl = one(c.execute(
            "SELECT l.*, h.vendor_code, h.order_state, r.item_code FROM purchase_order_line l "
            "JOIN purchase_order h ON h.company_code=l.company_code AND h.site_code=l.site_code AND h.order_no=l.order_no "
            "JOIN approval_request_line r ON r.company_code=l.company_code AND r.site_code=l.site_code AND r.request_no=l.source_request AND r.line_no=l.source_request_line "
            "WHERE l.company_code=? AND l.site_code=? AND l.order_no=? AND l.line_no=?", (COMPANY, psite, pno, int(pline))))
        if not pl or pl["order_state"] != "issued":
            raise HttpError(400, f"직전 발주 라인을 찾을 수 없습니다: {psite}/{pno}/{pline}")
        if pl["item_code"] != item:
            raise HttpError(409, f"직전 발주 라인의 품목({pl['item_code']})이 다릅니다.")
        if basis == "last_vendor" and pl["vendor_code"] != vendor:
            raise HttpError(409, f"직전 발주 라인의 거래처({pl['vendor_code']})가 다릅니다.")
        return None, (psite, pno, int(pline)), pl["currency"], pl["unit_price_minor"]
    raise HttpError(400, "price_basis 는 item | vendor | last_item | last_vendor 중 하나입니다.")


@app.route("POST", "/sites/{site}/purchase-orders")
def create_order(req):
    site = req.params["site"]
    emp = authorize(req, PUR_ORD, "create")
    data = req.json
    vendor, lines = need(data, "vendor_code", "lines")
    ordered_on = data.get("ordered_on") or date.today().isoformat()
    if master(f"/internal/vendors/{vendor}")[0] != 200:
        raise HttpError(400, f"등록되지 않은 거래처입니다: {vendor}")
    st, policy = master(f"/internal/policies/{site}/current")
    if st != 200:
        raise HttpError(409, "사업장 구매 단계 설정이 없습니다.")
    with store.write() as c:
        planned: dict[tuple, int] = {}
        built = []
        for i, ln in enumerate(lines, 1):
            src, src_line, m = ln.get("source_request"), ln.get("source_line"), to_milli(ln)
            if not src or not src_line or m <= 0:
                raise HttpError(400, f"{i}번 라인의 source_request, source_line, 수량이 필요합니다.")
            r = load_request(c, site, src)
            if r["approval_state"] != "approved":
                raise HttpError(409, f"{src} 는 승인된 청구품의가 아닙니다. ({r['approval_state']})")
            if r["closed_at"]:
                raise HttpError(409, f"{src} 는 종결된 청구품의입니다.")
            rl = one(c.execute("SELECT * FROM approval_request_line WHERE company_code=? AND site_code=? AND request_no=? AND line_no=?",
                               (COMPANY, site, src, int(src_line))))
            if not rl:
                raise HttpError(400, f"{src}/{src_line} 라인이 없습니다.")
            key = (src, int(src_line))
            planned[key] = planned.get(key, 0) + m
            remaining = rl["requested_qty_milli"] - ordered_milli(c, site, src, int(src_line))
            if planned[key] > remaining:
                raise HttpError(409, f"{src}/{src_line} 잔량({qty(remaining)})보다 많이 발주할 수 없습니다.", remaining=qty(remaining), requested=qty(planned[key]))
            pid, prior, cur, unit = _price_for(c, site, ln, rl["item_code"], vendor, ordered_on)
            built.append((i, src, int(src_line), m, ln["price_basis"], pid, *prior, cur, unit))
        no = next_no(c, "purchase_order", "order_no", "PO", site, ordered_on)
        c.execute("INSERT INTO purchase_order(company_code,site_code,order_no,vendor_code,policy_version,ordered_on,ordered_by,order_state) VALUES (?,?,?,?,?,?,?,'issued')",
                  (COMPANY, site, no, vendor, policy["policy_version"], ordered_on, emp))
        c.executemany("INSERT INTO purchase_order_line VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", [(COMPANY, site, no, *b) for b in built])
        return 201, order_view(c, site, no)


@app.route("GET", "/sites/{site}/purchase-orders")
def list_orders(req):
    site = req.params["site"]
    authorize(req, PUR_ORD, "read")
    with store.read() as c:
        if req.query.get("request_no"):
            nos = rows(c.execute("SELECT DISTINCT order_no FROM purchase_order_line WHERE company_code=? AND site_code=? AND source_request=? ORDER BY order_no",
                                 (COMPANY, site, req.query["request_no"])))
        else:
            nos = rows(c.execute("SELECT order_no FROM purchase_order WHERE company_code=? AND site_code=? ORDER BY order_no DESC", (COMPANY, site)))
        return [order_view(c, site, n["order_no"]) for n in nos]


@app.route("GET", "/sites/{site}/purchase-orders/{no}")
def get_order(req):
    site = req.params["site"]
    authorize(req, PUR_ORD, "read")
    with store.read() as c:
        return order_view(c, site, req.params["no"])


@app.route("POST", "/sites/{site}/purchase-orders/{no}/cancel")
def cancel_order(req):
    site = req.params["site"]
    authorize(req, PUR_ORD, "close")
    st, got = call(URLS["receiving"], "GET", f"/internal/orders/{site}/{req.params['no']}/received")
    if st != 200:
        raise HttpError(502, "입고 서비스 응답 오류")
    if got["received_milli"]:  # 취소하면 그 수량을 다시 발주할 수 있게 되므로, 입고가 있으면 종결로만 끝낸다
        raise HttpError(409, "입고된 발주는 취소할 수 없습니다. 남은 수량을 더 받지 않으려면 종결처리하세요.")
    with store.write() as c:
        o = order_view(c, site, req.params["no"])
        if o["closed"]:
            raise HttpError(409, "종결된 발주는 취소할 수 없습니다.")
        c.execute("UPDATE purchase_order SET order_state='cancelled' WHERE company_code=? AND site_code=? AND order_no=?", (COMPANY, site, o["order_no"]))
        return order_view(c, site, o["order_no"])


@app.route("POST", "/sites/{site}/purchase-orders/{no}/close")
def close_order(req):
    """발주 종결. 미입고 잔량은 조회로 남고, 이후 입고가 막힌다."""
    site = req.params["site"]
    emp = authorize(req, PUR_ORD, "close")
    (reason,) = need(req.json, "reason")
    with store.write() as c:
        o = order_view(c, site, req.params["no"])
        if o["closed"]:
            raise HttpError(409, "이미 종결되었습니다.")
        c.execute("UPDATE purchase_order SET closed_at=?, closed_by=?, closure_reason=? WHERE company_code=? AND site_code=? AND order_no=?",
                  (now(), emp, reason, COMPANY, site, o["order_no"]))
        return order_view(c, site, o["order_no"])


@app.route("GET", "/internal/orders/{site}/{no}/lines/{line}")
def internal_order_line(req):
    """입고 서비스용. 발주 라인 상태, 품목, 수량, 적용된 구매 단계 설정 버전."""
    p = req.params
    with store.read() as c:
        o = order_view(c, p["site"], p["no"])
    ln = next((x for x in o["lines"] if x["line_no"] == int(p["line"])), None)
    if not ln:
        raise HttpError(404, "발주 라인 없음")
    return {"order_state": o["order_state"], "closed": o["closed"], "vendor_code": o["vendor_code"], "policy_version": o["policy_version"],
            "item_code": ln["item_code"], "ordered_qty_milli": ln["ordered_qty_milli"]}


# ---------- 추천 견적 접수함 (벤핏 쓰기 지점 2) ----------
@app.route("POST", "/sites/{site}/quote-inbox")
def receive_quotes(req):
    """수행계획서 v0.9 사용 흐름 15번. 추천 견적을 순위대로 접수만 한다. 같은 handoff_key 재전송은 처음 결과를 돌려준다."""
    site = req.params["site"]
    emp = authorize(req, QT_IN, "create")
    data = req.json
    key, no, reason, offers = need(data, "handoff_key", "request_no", "selection_reason", "offers")
    with store.write() as c:
        r = load_request(c, site, no)
        prev = one(c.execute("SELECT * FROM quote_inbox WHERE company_code=? AND handoff_key=?", (COMPANY, key)))
        if prev:
            if prev["request_no"] != no or prev["site_code"] != site:
                raise HttpError(409, "같은 handoff_key 로 다른 청구품의가 이미 접수되었습니다.")
            return 200, inbox_view(c, key, replay=True)
        if r["approval_state"] != "approved" or r["closed_at"]:
            raise HttpError(409, "승인되고 종결되지 않은 청구품의만 견적을 접수할 수 있습니다.")
        req_lines = {x["line_no"]: x for x in rows(c.execute(
            "SELECT * FROM approval_request_line WHERE company_code=? AND site_code=? AND request_no=?", (COMPANY, site, no)))}
        c.execute("INSERT INTO quote_inbox(company_code,site_code,handoff_key,request_no,sender_emp,selection_reason) VALUES (?,?,?,?,?,?)",
                  (COMPANY, site, key, no, emp, reason))
        for i, off in enumerate(offers, 1):
            rank = int(off.get("rank") or i)
            for ln in off.get("lines", []):
                rl = req_lines.get(int(ln.get("request_line", 0)))
                if not rl:
                    raise HttpError(400, f"{no} 에 없는 라인입니다: {ln.get('request_line')}")
                c.execute("INSERT INTO quote_inbox_line VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                          (COMPANY, key, rank, rl["line_no"], off["vendor_code"], off.get("vendor_name", ""), rl["item_code"],
                           to_milli(ln), int(ln["unit_price_minor"]), ln["delivery_on"], off.get("source_ref", "")))
        return 201, inbox_view(c, key, replay=False)


def inbox_view(c, key: str, replay: bool) -> dict:
    h = one(c.execute("SELECT * FROM quote_inbox WHERE company_code=? AND handoff_key=?", (COMPANY, key)))
    lines = rows(c.execute("SELECT * FROM quote_inbox_line WHERE company_code=? AND handoff_key=? ORDER BY rank, request_line", (COMPANY, key)))
    offers: dict[int, dict] = {}
    for ln in lines:
        o = offers.setdefault(ln["rank"], {"rank": ln["rank"], "vendor_code": ln["vendor_code"], "vendor_name": ln["vendor_name"], "source_ref": ln["source_ref"], "lines": []})
        o["lines"].append({"request_line": ln["request_line"], "item_code": ln["item_code"], "offered": qty(ln["offered_qty_milli"]),
                           "unit_price_minor": ln["unit_price_minor"], "delivery_on": ln["delivery_on"]})
    return {"handoff_key": key, "site": h["site_code"], "request_no": h["request_no"], "sender_emp": h["sender_emp"],
            "selection_reason": h["selection_reason"], "received_at": h["received_at"], "replay": replay, "offers": list(offers.values())}


@app.route("GET", "/sites/{site}/quote-inbox")
def list_inbox(req):
    site = req.params["site"]
    authorize(req, QT_IN, "read")
    sql = "SELECT handoff_key FROM quote_inbox WHERE company_code=? AND site_code=?"
    args: list = [COMPANY, site]
    if req.query.get("request_no"):
        sql += " AND request_no=?"; args.append(req.query["request_no"])
    with store.read() as c:
        return [inbox_view(c, r["handoff_key"], replay=False) for r in rows(c.execute(sql + " ORDER BY received_at", args))]


@app.route("GET", "/sites/{site}/purchase-history")
def history(req):
    """발주 이력과 확정 단가. 벤핏이 직전 단가·기존 거래처 실적을 볼 때 쓴다."""
    site = req.params["site"]
    authorize(req, PUR_ORD, "read")
    sql = ("SELECT h.order_no, h.vendor_code, h.ordered_on, r.item_code, l.ordered_qty_milli, l.price_basis, l.unit_price_minor, l.currency "
           "FROM purchase_order_line l JOIN purchase_order h ON h.company_code=l.company_code AND h.site_code=l.site_code AND h.order_no=l.order_no "
           "JOIN approval_request_line r ON r.company_code=l.company_code AND r.site_code=l.site_code AND r.request_no=l.source_request AND r.line_no=l.source_request_line "
           "WHERE h.company_code=? AND h.site_code=? AND h.order_state='issued'")
    args: list = [COMPANY, site]
    if req.query.get("item"):
        sql += " AND r.item_code=?"; args.append(req.query["item"])
    if req.query.get("vendor"):
        sql += " AND h.vendor_code=?"; args.append(req.query["vendor"])
    with store.read() as c:
        out = rows(c.execute(sql + " ORDER BY h.ordered_on DESC, h.order_no DESC", args))
    for r in out:
        r["ordered"] = qty(r["ordered_qty_milli"])
    return out
