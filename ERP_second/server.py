"""Run the local ERP_second purchasing API."""
import argparse
import hashlib
import json
import os
import re
import secrets
import sqlite3
from contextlib import closing
from functools import partial
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import time
from urllib.parse import unquote, urlsplit

if __package__:
    from . import purchasing as erp
    from . import procurement_mail
    from .mail_protocol import MAIL_PORT, service_token
else:
    import purchasing as erp
    import procurement_mail
    from mail_protocol import MAIL_PORT, service_token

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
    def __init__(self, *args, database, mail_port=MAIL_PORT, mail_token=None, **kwargs):
        self.database = database
        self.mail_port = mail_port
        self.mail_token = mail_token
        super().__init__(*args, **kwargs)

    def send_json(self, payload, status=200, cookie=None):
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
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
                return erp.create_request(db, user, data), 201, None
            case ["requests", key, ("review" | "approve") as action]:
                return erp.transition(db, user, key, action), 200, None
            case ["requests", key, "rfqs"]:
                return erp.create_rfq(db, user, key, data), 201, None
            case ["rfqs", rfq, "quotes"]:
                if erp.text(data, "external_number").startswith("MOCK-"):
                    raise erp.DomainError("MOCK- 번호는 모의 회신에 예약되어 있습니다.")
                return erp.register_quote(db, user, rfq, data), 201, None
            case ["requests", key, "handoffs"]:
                return erp.handoff(db, user, key, data), 200, None
            case ["requests", key, "orders"]:
                return erp.issue_order(db, user, key, data), 201, None
        raise erp.DomainError("API 경로를 찾을 수 없습니다.", 404)

    def mail(self, path, write):
        rfq = path[2]
        if not write and len(path) == 4:
            command, vendor, data = "list", None, {}
        elif write and len(path) == 6 and path[5] in {"draft", "approve", "process", "reply"}:
            vendor, command, data = path[4], path[5], self.body()
        else:
            raise erp.DomainError("API 경로를 찾을 수 없습니다.", 404)
        defaults = None
        with closing(erp.connect(self.database)) as db:
            db.execute("BEGIN")
            user = self.current_user(db)
            header = procurement_mail.rfq_for_buyer(db, user, rfq)
            if command == "draft":
                erp.require_approved(erp.get_request(db, user, header["request_name"]))
                if not data:
                    defaults = procurement_mail.draft_defaults(db, user, header, vendor)
        result = procurement_mail.call(self.mail_port, self.mail_token, command, user, rfq, vendor, data, defaults)
        with closing(erp.connect(self.database)) as db:
            if command == "reply":
                with erp.transaction(db):
                    current_user = self.current_user(db)
                    return procurement_mail.register_mock_reply(db, current_user, rfq, vendor, result)
            db.execute("BEGIN")
            return procurement_mail.decorate(db, user, rfq, result)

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
            target = urlsplit(self.path).path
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
            if len(path) >= 4 and path[1] == "rfqs" and path[3] == "mail":
                response = (self.mail(path, write), 200, None)
            else:
                data = self.body() if write else None
                with closing(erp.connect(self.database)) as db:
                    if write:
                        with erp.transaction(db):
                            response = self.post(db, path[1:], data)
                    else:
                        db.execute("BEGIN")
                        response = (self.get(db, path[1:]), 200, None)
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--setup", action="store_true", help="initialize the demo database and exit")
    parser.add_argument("--port", type=int, default=8768)
    parser.add_argument("--db", type=Path, default=erp.ROOT / "erp-second.sqlite3")
    parser.add_argument("--mail-port", type=int, default=MAIL_PORT)
    args = parser.parse_args()
    erp.initialize(args.db)
    if args.setup:
        print(f"ERP_second DB: {args.db}")
        return
    token = service_token() if "ERP_SECOND_SERVICE_TOKEN" in os.environ else None
    handler = partial(Handler, database=args.db, mail_port=args.mail_port, mail_token=token)
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        print(f"ERP_second: http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
