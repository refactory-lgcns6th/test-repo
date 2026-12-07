"""Run the local ERP_second purchasing API."""
import argparse
import hashlib
import json
import os
import re
import secrets
import sqlite3
import socket
from contextlib import closing
from functools import partial
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import time
from urllib.parse import unquote, urlsplit

if __package__:
    from . import purchasing as erp
    from . import rfq_mail, mail_reintegration, venfit
else:
    import purchasing as erp
    import rfq_mail
    import mail_reintegration
    import venfit

COOKIE_NAME = "erp_second"
SESSION_TTL = 8 * 60 * 60
BODY_LIMIT = 1024 * 1024
STATIC = {
    "/": ("index.html", "text/html"),
    "/app.css": ("app.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
    "/venfit-logo.svg": ("venfit-logo.svg", "image/svg+xml"),
}


def session_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


class Handler(BaseHTTPRequestHandler):
    def __init__(self, *args, database, venfit_config=None, **kwargs):
        self.database = database
        self.venfit_config = venfit_config
        super().__init__(*args, **kwargs)

    def send_json(self, payload, status=200, cookie=None):
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        if status == 405:
            self.send_header("Allow", "GET")
        if cookie is not None:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        if self.headers.get_content_type() != "application/json":
            raise erp.DomainError("application/json 본문이 필요합니다.", 415)
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise erp.DomainError("잘못된 Content-Length입니다.") from None
        if length > BODY_LIMIT:
            raise erp.DomainError("요청 본문이 너무 큽니다.", 413)
        if length <= 0:
            raise erp.DomainError("JSON 객체 본문이 필요합니다.")
        try:
            value = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, RecursionError):
            raise erp.DomainError("JSON 객체 본문이 필요합니다.") from None
        if not isinstance(value, dict):
            raise erp.DomainError("JSON 객체 본문이 필요합니다.")
        return value

    def token_hash(self):
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
        except CookieError:
            return None
        token = cookie.get(COOKIE_NAME)
        if token and re.fullmatch(r"[A-Za-z0-9_-]{43}", token.value):
            return session_hash(token.value)
        return None

    def current_user(self, db):
        user = db.execute("""SELECT m.* FROM erp_sessions s JOIN member m
            ON (m.company_id,m.plant_code,m.login)=(s.company_id,s.plant_code,s.login)
            WHERE s.token_hash=? AND s.expires_at>?""", (self.token_hash(), int(time()))).fetchone()
        if user is None:
            raise erp.DomainError("로그인해 주세요.", 401)
        return user

    def login(self, db, data):
        # shortcut: loopback-only demo account selection, add real credentials before shared deployment.
        account = erp.text(data, "account").split("/")
        if len(account) != 3:
            raise erp.DomainError("시연 계정은 회사/사업장/로그인 형식입니다.")
        user = db.execute("SELECT * FROM member WHERE company_id=? AND plant_code=? AND login=?",
                          account).fetchone()
        if user is None:
            raise erp.DomainError("등록된 시연 계정을 선택하세요.")
        now = int(time())
        token = secrets.token_urlsafe(32)
        db.execute("DELETE FROM erp_sessions WHERE token_hash=? OR expires_at<=?", (self.token_hash(), now))
        db.execute("INSERT INTO erp_sessions VALUES (?,?,?,?,?)",
                   (session_hash(token), *erp.scope(user), now + SESSION_TTL))
        return dict(user), 200, self.cookie(token, SESSION_TTL)

    @staticmethod
    def cookie(token, max_age):
        return f"{COOKIE_NAME}={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={max_age}"

    def get(self, db, path):
        if path == ["health"]:
            return {"status": "ok"}
        user = self.current_user(db)
        match path:
            case ["auth", "me"]:
                return dict(user)
            case ["items"]:
                return erp.records(db, "SELECT * FROM item WHERE company_id=? ORDER BY code",
                                   (user["company_id"],))
            case ["suppliers"]:
                return erp.records(db, """SELECT s.code AS vendor,s.name,c.code AS contact_code,
                    c.name AS contact_name,c.email FROM supplier s JOIN contact c
                    ON (c.company_id,c.vendor)=(s.company_id,s.code)
                    WHERE s.company_id=? AND s.active=1 ORDER BY s.code,c.code""", (user["company_id"],))
            case ["requests"]:
                return erp.list_requests(db, user)
            case ["documents", category]:
                return erp.document_list(db, user, category)
            case ["requests", key]:
                return erp.request_detail(db, user, key)
            case ["requests", key, "rfqs"]:
                return erp.list_rfqs(db, user, key)
            case ["requests", key, "handoffs"]:
                return erp.list_handoffs(db, user, key)
            case ["requests", key, "orders"]:
                return erp.list_orders(db, user, key)
            case ["rfqs", rfq]:
                return erp.rfq_detail(db, user, rfq)
            case ["rfqs", rfq, "quotes"]:
                return erp.quote_list(db, user, rfq)
            case ["rfqs", rfq, "mail"]:
                return rfq_mail.messages(db, user, rfq)
        raise erp.DomainError("API 경로를 찾을 수 없습니다.", 404)

    def post(self, db, path, data):
        match path:
            case ["auth", "login"]:
                return self.login(db, data)
            case ["auth", "logout"]:
                db.execute("DELETE FROM erp_sessions WHERE token_hash=?", (self.token_hash(),))
                return {"ok": True}, 200, self.cookie("", 0)
        user = self.current_user(db)
        match path:
            case ["requests"]:
                return erp.save_request(db, user, data), 201, None
            case ["requests", key, ("review" | "approve") as action]:
                return erp.transition(db, user, key, action), 200, None
            case ["requests", key, "rfqs"]:
                return erp.create_rfq(db, user, key, data), 201, None
            case ["rfqs", rfq, "quotes"]:
                if erp.text(data, "external_number").startswith("MOCK-"):
                    raise erp.DomainError("MOCK- 번호는 모의 회신에 예약되어 있습니다.")
                return erp.register_quote(db, user, rfq, data), 201, None
            case ["rfqs", rfq, "mail", vendor, "draft"]:
                return rfq_mail.save_draft(db, user, rfq, vendor, data), 200, None
            case ["rfqs", rfq, "mail", vendor, "approve"]:
                return rfq_mail.approve_send(db, user, rfq, vendor, data), 200, None
            case ["rfqs", rfq, "mail", vendor, "process"]:
                return rfq_mail.process_delivery(db, user, rfq, vendor, data), 200, None
            case ["rfqs", rfq, "mail", vendor, "reply"]:
                return rfq_mail.mock_reply(db, user, rfq, vendor), 200, None
            case ["requests", key, "handoffs"]:
                return erp.handoff(db, user, key, data), 200, None
            case ["requests", key, "orders"]:
                return erp.issue_order(db, user, key, data), 201, None
        raise erp.DomainError("API 경로를 찾을 수 없습니다.", 404)

    def change_request(self, db, path, data):
        match path:
            case ["requests", key]:
                user = self.current_user(db)
                if self.command == "PATCH":
                    return erp.save_request(db, user, data, key), 200, None
                return erp.transition(db, user, key, "cancel"), 200, None
        raise erp.DomainError("API 경로를 찾을 수 없습니다.", 404)


    def handle_api(self, *, write=False):
        try:
            port = self.server.server_port
            allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
            host = self.headers.get("Host", "").lower()
            if host not in allowed_hosts:
                raise erp.DomainError("로컬 주소로 접속해 주세요.", 403)
            origin = self.headers.get("Origin")
            if write and origin is not None and origin != f"http://{host}":
                raise erp.DomainError("같은 주소에서 API를 호출해 주세요.", 403)
            url = urlsplit(self.path)
            target = url.path
            if not write and target in STATIC:
                filename, mime = STATIC[target]
                content = (erp.ROOT / "public" / filename).read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", f"{mime}; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.send_header("Cache-Control", "no-cache")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Security-Policy", "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
                self.end_headers()
                self.wfile.write(content)
                return
            path = [unquote(part) for part in target.split("/")[1:]]
            if path[0] != "api":
                raise erp.DomainError("API 경로를 찾을 수 없습니다.", 404)
            is_venfit = path[1:] == venfit.ROUTE
            if is_venfit and write:
                raise erp.DomainError("조회 API는 GET을 사용해 주세요.", 405)
            data = self.body() if write and self.command != "DELETE" else None
            with closing(erp.connect(self.database)) as db:
                if write:
                    with erp.transaction(db):
                        handler = self.post if self.command == "POST" else self.change_request
                        response = handler(db, path[1:], data)
                else:
                    db.execute("BEGIN")
                    payload = (venfit.read(db, self.venfit_config, self.headers.get("Authorization"), url.query)
                               if is_venfit else self.get(db, path[1:]))
                    response = (payload, 200, None)
        except erp.DomainError as error:
            response = ({"error": str(error)}, error.status, None)
        except sqlite3.OperationalError as error:
            if getattr(error, "sqlite_errorcode", None) not in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                raise
            response = ({"error": "DB가 사용 중입니다. 다시 시도해 주세요."}, 503, None)
        self.send_json(*response)

    def do_GET(self):
        self.handle_api()

    def do_POST(self):
        self.handle_api(write=True)


    def do_PATCH(self):
        self.handle_api(write=True)

    def do_DELETE(self):
        self.handle_api(write=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--setup", action="store_true", help="initialize the demo database and exit")
    parser.add_argument("--port", type=int, default=8768)
    parser.add_argument("--db", type=Path, default=erp.DEFAULT_DATABASE)
    parser.add_argument("--mail-db", type=Path, help="import a previous standalone mail database")
    args = parser.parse_args()
    if not args.setup:
        with socket.socket() as probe:
            probe.settimeout(0.3)
            if probe.connect_ex(("127.0.0.1", args.port)) == 0:
                parser.error(f"{args.port} 포트가 사용 중입니다. 기존 ERP를 종료하거나 다른 포트를 지정하세요.")
    erp.initialize(args.db)
    source = args.mail_db
    if source is None and args.db.resolve() == erp.DEFAULT_DATABASE:
        previous = erp.ROOT / "erp-second-mail.sqlite3"
        if previous.is_file():
            source = previous
    if source is not None:
        mail_reintegration.merge(args.db, source)
    if args.setup:
        print(f"ERP_second DB: {args.db}")
        return
    try:
        venfit_config = venfit.Config.from_env(os.environ)
        if venfit_config:
            with closing(erp.connect(args.db)) as db:
                venfit.member(db, venfit_config)
    except (ValueError, erp.DomainError) as error:
        parser.error(str(error))
    handler = partial(Handler, database=args.db, venfit_config=venfit_config)
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        print(f"ERP_second: http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
