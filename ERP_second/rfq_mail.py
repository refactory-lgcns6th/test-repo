"""RFQ mail service with a private SQLite store."""
import argparse
import hmac
import json
import sqlite3
from contextlib import closing
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

if __package__:
    from . import service_core as erp
    from .mail_protocol import BODY_LIMIT, INTERNAL_PATH, MAIL_PORT, TOKEN_HEADER, service_token
else:
    import service_core as erp
    from mail_protocol import BODY_LIMIT, INTERNAL_PATH, MAIL_PORT, TOKEN_HEADER, service_token

DATABASE = Path(__file__).resolve().with_name("erp-second-mail.sqlite3")
APPLICATION_ID = 0x42464D32

SCHEMA = (
    """CREATE TABLE attachment (
        company_id TEXT NOT NULL,id TEXT NOT NULL,filename TEXT NOT NULL,mime_type TEXT NOT NULL,
        content BLOB NOT NULL,PRIMARY KEY(company_id,id)) STRICT""",
    """CREATE TABLE mail_document (
        company_id TEXT NOT NULL,id INTEGER PRIMARY KEY,rfq TEXT NOT NULL,vendor TEXT NOT NULL,
        contact_code TEXT NOT NULL,author TEXT NOT NULL,plant_code TEXT NOT NULL,template TEXT NOT NULL,
        subject TEXT NOT NULL,body TEXT NOT NULL,attachment_id TEXT NOT NULL,recipient TEXT NOT NULL,
        revision INTEGER NOT NULL DEFAULT 1 CHECK(revision>0),
        state TEXT NOT NULL DEFAULT 'draft' CHECK(state IN ('draft','queued')),
        UNIQUE(company_id,id),FOREIGN KEY(company_id,attachment_id) REFERENCES attachment(company_id,id)) STRICT""",
    """CREATE TABLE mail_delivery (
        company_id TEXT NOT NULL,message_id INTEGER NOT NULL,recipient TEXT NOT NULL,approval_key TEXT NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('queued','failed','accepted')),
        PRIMARY KEY(company_id,message_id,recipient),UNIQUE(company_id,approval_key,recipient),
        FOREIGN KEY(company_id,message_id) REFERENCES mail_document(company_id,id)) STRICT""",
    """CREATE TABLE mail_attempt (
        company_id TEXT NOT NULL,message_id INTEGER NOT NULL,recipient TEXT NOT NULL,
        attempt INTEGER NOT NULL CHECK(attempt>0),outcome TEXT NOT NULL CHECK(outcome IN ('failed','accepted')),
        happened_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(company_id,message_id,recipient,attempt),
        FOREIGN KEY(company_id,message_id,recipient) REFERENCES mail_delivery(company_id,message_id,recipient)) STRICT""",
    """CREATE TABLE audit_event (
        id INTEGER PRIMARY KEY,company_id TEXT NOT NULL,plant_code TEXT NOT NULL,actor TEXT NOT NULL,
        entity TEXT NOT NULL,record_id TEXT NOT NULL,before_state TEXT,after_state TEXT NOT NULL,
        reason TEXT NOT NULL,happened_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP) STRICT""",
    "CREATE TABLE legacy_import (id INTEGER PRIMARY KEY CHECK(id=1)) STRICT",
)


def initialize(path):
    with closing(erp.connect(path)) as db, erp.transaction(db):
        app_id = db.execute("PRAGMA application_id").fetchone()[0]
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if (app_id, version) == (APPLICATION_ID, 1):
            return
        if app_id or version or db.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone():
            raise RuntimeError("RFQ 메일 서비스에는 별도 SQLite 파일이 필요합니다.")
        for statement in SCHEMA:
            db.execute(statement)
        db.execute(f"PRAGMA application_id={APPLICATION_ID}")
        db.execute("PRAGMA user_version=1")


def audit(db, user, entity, key, before, after, reason):
    db.execute("""INSERT INTO audit_event(company_id,plant_code,actor,entity,record_id,
        before_state,after_state,reason) VALUES (?,?,?,?,?,?,?,?)""",
        (*erp.scope(user), entity, key, before, after, reason))


def messages(db, user, rfq):
    company, plant, author = erp.scope(user)
    result = erp.records(db, """SELECT d.*, a.filename, m.status AS delivery_status, m.approval_key
        FROM mail_document d JOIN attachment a ON (a.company_id,a.id)=(d.company_id,d.attachment_id)
        LEFT JOIN mail_delivery m ON (m.company_id,m.message_id,m.recipient)=(d.company_id,d.id,d.recipient)
        WHERE d.company_id=? AND d.plant_code=? AND d.author=? AND d.rfq=? ORDER BY d.vendor,d.id""",
        (company, plant, author, rfq))
    for message in result:
        message["attempts"] = erp.records(db, """SELECT attempt,outcome,happened_at FROM mail_attempt
            WHERE company_id=? AND message_id=? AND recipient=? ORDER BY attempt""",
            (company, message["id"], message["recipient"]))
    return result


def message_for_vendor(db, user, rfq, vendor):
    return next((message for message in messages(db, user, rfq) if message["vendor"] == vendor), None)


def save_draft(db, user, rfq, vendor, data, defaults):
    company, plant, author = erp.scope(user)
    current = message_for_vendor(db, user, rfq, vendor)
    if current:
        if not data:
            return current
        revision = erp.integer(data, "revision")
        if current["state"] != "draft" or revision != current["revision"]:
            raise erp.DomainError("초안이 변경되었거나 이미 승인됐습니다. 다시 열어 주세요.", 409)
        subject, body = erp.text(data, "subject", 200), erp.text(data, "body", 10000)
        db.execute("UPDATE mail_document SET subject=?,body=?,revision=revision+1 WHERE id=?",
                   (subject, body, current["id"]))
        audit(db, user, "mail_document", str(current["id"]), "draft", "draft", "revision saved")
    else:
        if data:
            raise erp.DomainError("초안을 먼저 만들어 주세요.", 409)
        if db.execute("SELECT 1 FROM mail_document WHERE company_id=? AND rfq=? AND vendor=?",
                      (company, rfq, vendor)).fetchone():
            raise erp.DomainError("다른 담당자가 작성한 초안입니다.", 403)
        if not isinstance(defaults, dict):
            raise erp.DomainError("RFQ 초안에 필요한 정보가 없습니다.", 409)
        attachment = erp.text(defaults, "attachment_id")
        summary = erp.text(defaults, "summary", 50000)
        db.execute("INSERT OR IGNORE INTO attachment VALUES (?,?,?,?,?)",
                   (company, attachment, erp.text(defaults,"filename",200), "text/plain", summary.encode("utf-8")))
        message_id = db.execute("""INSERT INTO mail_document(company_id,rfq,vendor,contact_code,author,plant_code,
            template,subject,body,attachment_id,recipient) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (company, rfq, vendor, erp.text(defaults,"contact_code"), author, plant, erp.text(defaults,"template"),
             erp.text(defaults,"subject",200), erp.text(defaults,"body",50000), attachment,
             erp.text(defaults,"recipient",320))).lastrowid
        audit(db, user, "mail_document", str(message_id), None, "draft", "draft created")
    return message_for_vendor(db, user, rfq, vendor)


def approve_send(db, user, rfq, vendor, data):
    current = erp.found(message_for_vendor(db, user, rfq, vendor))
    revision, key = erp.integer(data, "revision"), erp.text(data, "approval_key")
    if revision != current["revision"]:
        raise erp.DomainError("검토한 초안 버전이 변경됐습니다.", 409)
    if current["approval_key"] == key:
        return current
    company = user["company_id"]
    if current["state"] != "draft" or db.execute(
        "SELECT 1 FROM mail_delivery WHERE company_id=? AND approval_key=?", (company, key)
    ).fetchone():
        raise erp.DomainError("이미 승인된 메일이거나 사용된 승인 키입니다.", 409)
    db.execute("INSERT INTO mail_delivery VALUES (?,?,?,?,'queued')",
               (company, current["id"], current["recipient"], key))
    db.execute("UPDATE mail_document SET state='queued' WHERE id=?", (current["id"],))
    audit(db, user, "mail_document", str(current["id"]), "draft", "queued", "buyer approved exact revision")
    return message_for_vendor(db, user, rfq, vendor)


def process_delivery(db, user, rfq, vendor, data):
    current = erp.found(message_for_vendor(db, user, rfq, vendor))
    outcome = erp.text(data, "outcome")
    if outcome not in {"failed", "accepted"}:
        raise erp.DomainError("로컬 처리 결과를 선택해 주세요.")
    status = current["delivery_status"]
    if status == "accepted":
        return current
    if status not in {"queued", "failed"}:
        raise erp.DomainError("발송 승인 후 처리할 수 있습니다.", 409)
    attempts = current["attempts"]
    expected = erp.integer(data, "attempt", 1)
    if expected <= len(attempts) and attempts[expected - 1]["outcome"] == outcome:
        return current
    if expected != len(attempts) + 1:
        raise erp.DomainError("처리 이력이 변경됐습니다. 다시 열어 주세요.", 409)
    identity = (user["company_id"], current["id"], current["recipient"])
    db.execute("""INSERT INTO mail_attempt(company_id,message_id,recipient,attempt,outcome)
        VALUES (?,?,?,?,?)""", (*identity, expected, outcome))
    db.execute("""UPDATE mail_delivery SET status=? WHERE company_id=? AND message_id=? AND recipient=?""",
               (outcome, *identity))
    return message_for_vendor(db, user, rfq, vendor)


def dispatch(db, payload):
    command = erp.text(payload, "command")
    scope = payload.get("scope")
    data = payload.get("data")
    if not isinstance(scope, dict) or not isinstance(data, dict):
        raise erp.DomainError("서비스 요청 형식이 올바르지 않습니다.")
    user = {key: erp.text(scope, key) for key in ("company_id", "plant_code", "login")}
    rfq = erp.text(payload, "rfq")
    if command == "list":
        return messages(db, user, rfq)
    vendor = erp.text(payload, "vendor")
    if command == "draft":
        return save_draft(db, user, rfq, vendor, data, payload.get("defaults"))
    if command == "approve":
        return approve_send(db, user, rfq, vendor, data)
    if command == "process":
        return process_delivery(db, user, rfq, vendor, data)
    if command == "reply":
        current = erp.found(message_for_vendor(db, user, rfq, vendor))
        if current["delivery_status"] != "accepted":
            raise erp.DomainError("로컬 발송 접수 후에 모의 회신을 등록할 수 있습니다.", 409)
        return current
    raise erp.DomainError("메일 서비스 경로를 찾을 수 없습니다.", 404)


class Handler(BaseHTTPRequestHandler):
    def __init__(self, *args, database, token, **kwargs):
        self.database = database
        self.token = token
        super().__init__(*args, **kwargs)

    def send_json(self, status, data):
        raw = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/health":
            self.send_json(200, {"status": "ok", "service": "rfq-mail"})
        else:
            self.send_json(404, {"error": "메일 서비스 경로를 찾을 수 없습니다."})

    def do_POST(self):
        if self.path != INTERNAL_PATH:
            self.send_json(404, {"error": "메일 서비스 경로를 찾을 수 없습니다."})
            return
        if not hmac.compare_digest(self.headers.get(TOKEN_HEADER, "").encode(), self.token.encode()):
            self.send_json(403, {"error": "서비스 인증이 필요합니다."})
            return
        try:
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if self.headers.get_content_type() != "application/json" or not 0 < size <= BODY_LIMIT:
                    raise ValueError("invalid body")
                payload = json.loads(self.rfile.read(size).decode("utf-8"))
                if not isinstance(payload, dict):
                    raise ValueError("expected JSON object")
            except (ValueError, RecursionError) as error:
                raise erp.DomainError("JSON 객체 본문이 필요합니다.") from error
            with closing(erp.connect(self.database)) as db:
                if payload.get("command") in ("list", "reply"):
                    db.execute("BEGIN")
                    result = dispatch(db, payload)
                else:
                    with erp.transaction(db):
                        result = dispatch(db, payload)
        except erp.DomainError as error:
            self.send_json(error.status, {"error": str(error)})
        except sqlite3.OperationalError as error:
            if getattr(error, "sqlite_errorcode", None) not in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                raise
            self.send_json(503, {"error": "메일 DB가 사용 중입니다. 다시 시도해 주세요."})
        else:
            self.send_json(200, result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=MAIL_PORT)
    parser.add_argument("--db", type=Path, default=DATABASE)
    args = parser.parse_args()
    token = service_token()
    initialize(args.db)
    with ThreadingHTTPServer(("127.0.0.1", args.port), partial(Handler, database=args.db, token=token)) as server:
        print(f"RFQ mail: http://127.0.0.1:{server.server_port}/health", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
