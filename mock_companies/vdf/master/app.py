"""VDF디스플레이 기준정보 서비스: 조직, 사용자, 거래처, 품목, 단가, 예시 재고."""
import hashlib
import secrets
from pathlib import Path

from vdf.common import SEED_ENV, db_env, parse_user
from kit.web import App, HttpError, Store, need, one, rows, save

store = Store(db_env("master"), Path(__file__).parent, "vdf-master.sqlite3", SEED_ENV)
app = App("vdf-master")
app.on_startup(store.init)


def _scope(req) -> tuple[str, str]:
    company, plant, login = parse_user(req.header("X-Erp-User"))
    with store.read() as c:
        if not one(c.execute("SELECT 1 FROM member WHERE company_id=? AND plant_code=? AND login=?", (company, plant, login))):
            raise HttpError(401, "등록되지 않은 ERP 사용자입니다.")
    return company, plant


# ---- 기준정보 관리 (관리자 역할만) ----
# 경로 이름: (테이블, 키 열, 값 열, 회사별 여부). 회사 열은 관리자의 회사로 채운다.
ADMIN = {
    "plants": ("plant", ("code",), ("name", "ship_to", "purchasing_dept"), True),
    "departments": ("department", ("plant_code", "code"), ("name",), True),
    "members": ("member", ("plant_code", "login"), ("dept_code", "role", "name"), True),
    "units": ("uom", ("code",), ("label_ko",), False),
    "items": ("item", ("code",), ("name", "specification", "uom_code", "pack_uom_code", "pack_qty_milli"), True),
    "suppliers": ("supplier", ("code",), ("name", "active"), True),
    "contacts": ("contact", ("vendor", "code"), ("name", "email"), True),
    "prices": ("supplier_price", ("vendor", "item_code", "valid_from", "currency", "minimum_qty_milli"), ("valid_to", "unit_minor", "lead_days"), True),
    "stock": ("stock_hint", ("plant_code", "item_code"), ("qty_milli",), True),
}


def _admin(req) -> tuple[str, tuple]:
    company, plant, login = parse_user(req.header("X-Erp-User"))
    entity = ADMIN.get(req.params["entity"])
    if not entity:
        raise HttpError(404, "경로 없음")
    with store.read() as c:
        m = one(c.execute("SELECT role FROM member WHERE company_id=? AND plant_code=? AND login=?", (company, plant, login)))
    if not m:
        raise HttpError(401, "등록되지 않은 ERP 사용자입니다.")
    if m["role"] != "admin":
        raise HttpError(403, f"기준정보는 관리자(admin)만 바꿀 수 있습니다. (현재 역할: {m['role']})")
    return company, entity


@app.route("GET", "/admin/{entity}")
def admin_list(req):
    company, (table, keys, _, scoped) = _admin(req)
    with store.read() as c:
        where, args = ("WHERE company_id=?", (company,)) if scoped else ("", ())
        return rows(c.execute(f"SELECT * FROM {table} {where} ORDER BY {', '.join(keys)}", args))


@app.route("PUT", "/admin/{entity}")
def admin_save(req):
    """등록과 수정을 같이 한다. 키가 같으면 보낸 값 열만 고친다."""
    company, (table, keys, cols, scoped) = _admin(req)
    d = req.json
    pk = {**({"company_id": company} if scoped else {}), **dict(zip(keys, need(d, *keys)))}
    with store.write() as c:
        save(c, table, pk, {k: d[k] for k in cols if k in d})
        return one(c.execute(f"SELECT * FROM {table} WHERE {' AND '.join(f'{k}=?' for k in pk)}", list(pk.values())))


@app.route("GET", "/accounts")
def accounts(req):
    """직원용 화면의 계정 선택 목록. shortcut: 로그인 대신 계정을 고른다(web/app.py 참고), 운영이면 SSO."""
    with store.read() as c:
        return rows(c.execute(
            "SELECT m.company_id AS company, co.name AS company_name, m.plant_code AS plant, p.name AS plant_name, p.purchasing_dept, m.login, m.name, m.role, m.dept_code, d.name AS dept "
            "FROM member m JOIN company co ON co.id=m.company_id JOIN plant p ON p.company_id=m.company_id AND p.code=m.plant_code "
            "JOIN department d ON d.company_id=m.company_id AND d.plant_code=m.plant_code AND d.code=m.dept_code ORDER BY 1, 3, 5"))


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
        pl = one(c.execute("SELECT p.*, co.name AS company_name FROM plant p JOIN company co ON co.id=p.company_id WHERE p.company_id=? AND p.code=?", (p["company"], p["code"])))
    if not pl:
        raise HttpError(404, "사업장 없음")
    return pl


@app.route("GET", "/internal/api-keys/{key_hash}")
def internal_api_key(req):
    """게이트웨이용: 키 해시 → 키 주인. 키가 없거나 주인이 지워졌으면 404."""
    with store.read() as c:
        m = one(c.execute("SELECT m.* FROM api_key k JOIN member m ON m.company_id=k.company_id AND m.plant_code=k.plant_code AND m.login=k.login "
                          "WHERE k.key_hash=?", (req.params["key_hash"],)))
    if not m:
        raise HttpError(404, "키 없음")
    return m


def key_hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


# ---- 내 API 키 (Odoo 환경설정 > 계정 보안 > API 키와 같은 자리) ----
@app.route("GET", "/me/api-keys")
def my_keys(req):
    company, plant, login = parse_user(req.header("X-Erp-User"))
    with store.read() as c:
        return rows(c.execute("SELECT id, name, created_at FROM api_key WHERE company_id=? AND plant_code=? AND login=? ORDER BY id", (company, plant, login)))


@app.route("POST", "/me/api-keys")
def new_key(req):
    """키를 만든다. 원문은 이 응답에서 한 번만 보여 준다."""
    company, plant, login = parse_user(req.header("X-Erp-User"))
    (name,) = need(req.json, "name")
    key = f"vdf_{secrets.token_urlsafe(24)}"
    with store.write() as c:
        if not one(c.execute("SELECT 1 FROM member WHERE company_id=? AND plant_code=? AND login=?", (company, plant, login))):
            raise HttpError(401, "등록되지 않은 ERP 사용자입니다.")
        cur = c.execute("INSERT INTO api_key(company_id,plant_code,login,name,key_hash) VALUES (?,?,?,?,?)", (company, plant, login, name, key_hash(key)))
        return 201, {"id": cur.lastrowid, "name": name, "key": key}


@app.route("DELETE", "/me/api-keys/{key_id}")
def drop_key(req):
    company, plant, login = parse_user(req.header("X-Erp-User"))
    with store.write() as c:
        cur = c.execute("DELETE FROM api_key WHERE id=? AND company_id=? AND plant_code=? AND login=?",
                        (int(req.params["key_id"]) if req.params["key_id"].isdigit() else -1, company, plant, login))
        if not cur.rowcount:
            raise HttpError(404, "키 없음")
        return {"deleted": int(req.params["key_id"])}


# ---- 조회 API ----
@app.route("GET", "/me")
def me(req):
    company, plant, login = parse_user(req.header("X-Erp-User"))
    req.params.update(company=company, plant=plant, login=login)
    return internal_member(req)


@app.route("GET", "/items")
def items(req):
    company, _ = _scope(req)
    sql = ("SELECT i.code, i.name, i.specification, i.uom_code, u.label_ko AS uom_label, i.pack_uom_code, i.pack_qty_milli FROM item i "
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
