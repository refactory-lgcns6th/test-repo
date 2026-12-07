"""도담푸드 기준정보 서비스: 사업장, 사번 권한, 품목, 거래처, 단가 이력, 구매 단계 설정."""
from pathlib import Path

from dodam.common import COMPANY, MST, SEED_ENV, db_env, emp_no
from kit.web import App, HttpError, Store, one, rows

store = Store(db_env("master"), Path(__file__).parent, "dodam-master.sqlite3", SEED_ENV)
app = App("dodam-master")
app.on_startup(store.init)


def _site(c, site: str):
    if not one(c.execute("SELECT 1 FROM site WHERE company_code=? AND site_code=?", (COMPANY, site))):
        raise HttpError(404, "사업장을 찾을 수 없습니다.")


def _allowed(c, site, emp, menu, action) -> bool:
    return bool(one(c.execute("SELECT 1 FROM site_permission WHERE company_code=? AND site_code=? AND employee_id=? AND menu_code=? AND action_code=?",
                              (COMPANY, site, emp, menu, action))))


def _guard(req):
    emp, site = emp_no(req), req.params["site"]
    with store.read() as c:
        _site(c, site)
        if not _allowed(c, site, emp, MST, "read"):
            raise HttpError(403, f"권한이 없습니다: {site} / {MST} / read")


# ---- 내부 API ----
@app.route("GET", "/internal/permissions/{site}/{emp}/{menu}/{action}")
def internal_perm(req):
    p = req.params
    with store.read() as c:
        _site(c, p["site"])
        return {"allowed": _allowed(c, p["site"], p["emp"], p["menu"], p["action"])}


@app.route("GET", "/internal/items/{code}")
def internal_item(req):
    with store.read() as c:
        it = one(c.execute("SELECT * FROM item WHERE company_code=? AND item_code=?", (COMPANY, req.params["code"])))
    if not it:
        raise HttpError(404, "품목 없음")
    return it


@app.route("GET", "/internal/vendors/{code}")
def internal_vendor(req):
    with store.read() as c:
        v = one(c.execute("SELECT * FROM vendor WHERE company_code=? AND vendor_code=?", (COMPANY, req.params["code"])))
    if not v:
        raise HttpError(404, "거래처 없음")
    return v


@app.route("GET", "/internal/prices/{price_id}")
def internal_price(req):
    with store.read() as c:
        p = one(c.execute("SELECT * FROM item_price_version WHERE company_code=? AND price_id=?", (COMPANY, req.params["price_id"])))
    if not p:
        raise HttpError(404, "단가 버전 없음")
    return p


@app.route("GET", "/internal/policies/{site}/current")
def internal_policy_current(req):
    with store.read() as c:
        p = one(c.execute("SELECT * FROM purchase_stage_policy WHERE company_code=? AND site_code=? ORDER BY policy_version DESC LIMIT 1",
                          (COMPANY, req.params["site"])))
    if not p:
        raise HttpError(404, "구매 단계 설정 없음")
    return p


@app.route("GET", "/internal/policies/{site}/{version}")
def internal_policy(req):
    with store.read() as c:
        p = one(c.execute("SELECT * FROM purchase_stage_policy WHERE company_code=? AND site_code=? AND policy_version=?",
                          (COMPANY, req.params["site"], int(req.params["version"]))))
    if not p:
        raise HttpError(404, "구매 단계 설정 없음")
    return p


# ---- 공개 조회 API ----
@app.route("GET", "/sites/{site}/me")
def me(req):
    emp, site = emp_no(req), req.params["site"]
    with store.read() as c:
        _site(c, site)
        e = one(c.execute("SELECT employee_id, name, dept FROM employee WHERE company_code=? AND employee_id=?", (COMPANY, emp)))
        if not e:
            raise HttpError(401, "등록되지 않은 사번입니다.")
        e["permissions"] = rows(c.execute("SELECT menu_code AS menu, action_code AS action FROM site_permission "
                                          "WHERE company_code=? AND site_code=? AND employee_id=? ORDER BY 1,2", (COMPANY, site, emp)))
    return e


@app.route("GET", "/sites/{site}/items")
def items(req):
    _guard(req)
    with store.read() as c:
        return rows(c.execute("SELECT item_code, name, spec, uom_code FROM item WHERE company_code=? ORDER BY item_code", (COMPANY,)))


@app.route("GET", "/sites/{site}/vendors")
def vendors(req):
    _guard(req)
    with store.read() as c:
        return rows(c.execute("SELECT vendor_code, name, biz_no FROM vendor WHERE company_code=? ORDER BY vendor_code", (COMPANY,)))


@app.route("GET", "/sites/{site}/prices")
def prices(req):
    """단가 이력. vendor_code 가 비어 있으면 공통 품목 단가, 있으면 거래처 단가."""
    _guard(req)
    q = req.query
    sql = "SELECT price_id, item_code, vendor_code, currency, unit_price_minor, valid_from, valid_to FROM item_price_version WHERE company_code=?"
    args: list = [COMPANY]
    if q.get("item"):
        sql += " AND item_code=?"; args.append(q["item"])
    if q.get("vendor"):
        sql += " AND vendor_code=?"; args.append(q["vendor"])
    if q.get("on"):
        sql += " AND valid_from<=? AND (valid_to IS NULL OR valid_to>?)"; args += [q["on"], q["on"]]
    with store.read() as c:
        return rows(c.execute(sql + " ORDER BY item_code, vendor_code IS NOT NULL, valid_from", args))


@app.route("GET", "/sites/{site}/policies/current")
def policy_current(req):
    _guard(req)
    return internal_policy_current(req)
