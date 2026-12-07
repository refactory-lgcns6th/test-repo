"""가람디스플레이 기준정보 서비스: 조직, 사용자, 거래처, 품목, 단가, 예시 재고."""
from pathlib import Path

from garam.common import SEED_ENV, db_env, parse_user
from kit.web import App, HttpError, Store, one, rows

store = Store(db_env("master"), Path(__file__).parent, "garam-master.sqlite3", SEED_ENV)
app = App("garam-master")
app.on_startup(store.init)


def _scope(req) -> tuple[str, str]:
    company, plant, login = parse_user(req.header("X-Erp-User"))
    with store.read() as c:
        if not one(c.execute("SELECT 1 FROM member WHERE company_id=? AND plant_code=? AND login=?", (company, plant, login))):
            raise HttpError(401, "등록되지 않은 ERP 사용자입니다.")
    return company, plant


# ---- 회사 안의 다른 서비스가 부르는 내부 API (게이트웨이가 막음) ----
@app.route("GET", "/internal/members/{company}/{plant}/{login}")
def internal_member(req):
    p = req.params
    with store.read() as c:
        m = one(c.execute("SELECT * FROM member WHERE company_id=? AND plant_code=? AND login=?", (p["company"], p["plant"], p["login"])))
    if not m:
        raise HttpError(404, "사용자 없음")
    return m


@app.route("GET", "/internal/items/{company}/{code}")
def internal_item(req):
    p = req.params
    with store.read() as c:
        it = one(c.execute("SELECT i.*, u.label_ko AS uom_label FROM item i JOIN uom u ON u.code=i.uom_code WHERE i.company_id=? AND i.code=?", (p["company"], p["code"])))
    if not it:
        raise HttpError(404, "품목 없음")
    return it


@app.route("GET", "/internal/contacts/{company}/{vendor}/{code}")
def internal_contact(req):
    p = req.params
    with store.read() as c:
        ct = one(c.execute(
            "SELECT c.*, s.name AS vendor_name, s.active FROM contact c JOIN supplier s ON s.company_id=c.company_id AND s.code=c.vendor "
            "WHERE c.company_id=? AND c.vendor=? AND c.code=?", (p["company"], p["vendor"], p["code"])))
    if not ct:
        raise HttpError(404, "거래처 담당자 없음")
    return ct


@app.route("GET", "/internal/plants/{company}/{code}")
def internal_plant(req):
    p = req.params
    with store.read() as c:
        pl = one(c.execute("SELECT * FROM plant WHERE company_id=? AND code=?", (p["company"], p["code"])))
    if not pl:
        raise HttpError(404, "사업장 없음")
    return pl


# ---- 외부(벤핏 등)에 공개하는 조회 API ----
@app.route("GET", "/me")
def me(req):
    company, plant, login = parse_user(req.header("X-Erp-User"))
    req.params.update(company=company, plant=plant, login=login)
    return internal_member(req)


@app.route("GET", "/items")
def items(req):
    company, _ = _scope(req)
    sql = ("SELECT i.code, i.name, i.specification, i.uom_code, u.label_ko AS uom_label FROM item i "
           "JOIN uom u ON u.code=i.uom_code WHERE i.company_id=?")
    args: list = [company]
    if q := req.query.get("q"):
        sql += " AND (i.code LIKE ? OR i.name LIKE ? OR i.specification LIKE ?)"
        args += [f"%{q}%"] * 3
    with store.read() as c:
        return rows(c.execute(sql + " ORDER BY i.code", args))


@app.route("GET", "/suppliers")
def suppliers(req):
    company, _ = _scope(req)
    with store.read() as c:
        sup = rows(c.execute("SELECT code, name, active FROM supplier WHERE company_id=? ORDER BY code", (company,)))
        for s in sup:
            s["contacts"] = rows(c.execute("SELECT code, name, email FROM contact WHERE company_id=? AND vendor=?", (company, s["code"])))
    return sup


@app.route("GET", "/prices")
def prices(req):
    """거래처별 유효기간 단가. on=YYYY-MM-DD 를 주면 그날 유효한 단가만 준다."""
    company, _ = _scope(req)
    sql = ("SELECT p.vendor AS supplier, s.name AS supplier_name, p.item_code, p.valid_from, p.valid_to, p.currency, "
           "p.unit_minor, p.minimum_qty_milli, p.lead_days FROM supplier_price p "
           "JOIN supplier s ON s.company_id=p.company_id AND s.code=p.vendor WHERE p.company_id=?")
    args: list = [company]
    q = req.query
    if q.get("item"):
        sql += " AND p.item_code=?"; args.append(q["item"])
    if q.get("supplier"):
        sql += " AND p.vendor=?"; args.append(q["supplier"])
    if q.get("on"):
        sql += " AND p.valid_from<=? AND (p.valid_to IS NULL OR p.valid_to>=?)"; args += [q["on"], q["on"]]
    with store.read() as c:
        return rows(c.execute(sql + " ORDER BY p.item_code, p.unit_minor", args))


@app.route("GET", "/stock")
def stock(req):
    company, plant = _scope(req)
    sql = "SELECT item_code, qty_milli FROM stock_hint WHERE company_id=? AND plant_code=?"
    args: list = [company, plant]
    if req.query.get("item"):
        sql += " AND item_code=?"; args.append(req.query["item"])
    with store.read() as c:
        return rows(c.execute(sql, args))
