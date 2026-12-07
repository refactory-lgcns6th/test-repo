"""Copy a previous standalone mail store back into the purchasing DB."""
from contextlib import closing
from pathlib import Path

if __package__:
    from .service_core import connect, transaction
else:
    from service_core import connect, transaction

MAIL_APPLICATION_ID = 0x42464D32


def merge(purchase_path, mail_path):
    purchase = Path(purchase_path).resolve()
    source = Path(mail_path).resolve(strict=True)
    if source == purchase:
        raise RuntimeError("이전에 사용한 별도 메일 DB를 지정하세요.")
    with closing(connect(purchase)) as db, transaction(db):
        db.execute("CREATE TABLE IF NOT EXISTS mail_reintegration (source_path TEXT PRIMARY KEY) STRICT")
        previous = db.execute("SELECT source_path FROM mail_reintegration").fetchone()
        if previous:
            if Path(previous["source_path"]) != source:
                raise RuntimeError("이미 다른 메일 DB를 이 구매 DB에 병합했습니다.")
            return
        with closing(connect(source.as_uri() + "?mode=ro", uri=True)) as mail:
            mail.execute("BEGIN")
            if mail.execute("PRAGMA application_id").fetchone()[0] != MAIL_APPLICATION_ID:
                raise RuntimeError("ERP_second에서 사용하던 별도 메일 DB를 지정하세요.")
            copy_mail(db, mail)
        db.execute("INSERT INTO mail_reintegration VALUES (?)", (str(source),))


def copy_mail(db, mail):
    for attachment in mail.execute("SELECT * FROM attachment"):
        key = (attachment["company_id"], attachment["id"])
        existing = db.execute("SELECT * FROM attachment WHERE company_id=? AND id=?", key).fetchone()
        if existing and tuple(existing) != tuple(attachment):
            raise RuntimeError("같은 ID의 메일 첨부 내용이 달라 병합할 수 없습니다.")
        if not existing:
            db.execute("INSERT INTO attachment VALUES (?,?,?,?,?)", tuple(attachment))
    for document in mail.execute("SELECT * FROM mail_document ORDER BY id"):
        existing = db.execute("""SELECT id FROM mail_document WHERE company_id=? AND rfq=? AND vendor=?""",
                              (document["company_id"], document["rfq"], document["vendor"])).fetchall()
        if any(row["id"] != document["id"] for row in existing):
            raise RuntimeError("RFQ와 공급사가 같은 메일의 ID가 달라 병합할 수 없습니다.")
        updated = db.execute("""INSERT INTO mail_document VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET subject=excluded.subject,body=excluded.body,
                revision=excluded.revision,state=excluded.state
            WHERE (mail_document.company_id,mail_document.rfq,mail_document.vendor,mail_document.contact_code,
                   mail_document.author,mail_document.plant_code,mail_document.template,mail_document.attachment_id,
                   mail_document.recipient)=(excluded.company_id,excluded.rfq,excluded.vendor,excluded.contact_code,
                   excluded.author,excluded.plant_code,excluded.template,excluded.attachment_id,excluded.recipient)
              AND (mail_document.revision<excluded.revision OR
                   (mail_document.revision=excluded.revision AND
                    (mail_document.subject,mail_document.body)=(excluded.subject,excluded.body)))
              AND (mail_document.state='draft' OR excluded.state='queued')""", tuple(document))
        if updated.rowcount != 1:
            raise RuntimeError("구매 DB의 메일과 기존 메일 DB의 내용 또는 버전이 충돌합니다.")
    for delivery in mail.execute("SELECT * FROM mail_delivery"):
        updated = db.execute("""INSERT INTO mail_delivery VALUES (?,?,?,?,?)
            ON CONFLICT(company_id,message_id,recipient) DO UPDATE SET status=excluded.status
            WHERE mail_delivery.approval_key=excluded.approval_key AND
                  (mail_delivery.status=excluded.status OR mail_delivery.status='queued' OR
                   (mail_delivery.status='failed' AND excluded.status='accepted'))""", tuple(delivery))
        if updated.rowcount != 1:
            raise RuntimeError("메일 발송 승인 또는 상태가 충돌합니다.")
    for attempt in mail.execute("SELECT * FROM mail_attempt"):
        existing = db.execute("""SELECT * FROM mail_attempt
            WHERE company_id=? AND message_id=? AND recipient=? AND attempt=?""", tuple(attempt)[:4]).fetchone()
        if existing and tuple(existing) != tuple(attempt):
            raise RuntimeError("메일 발송 시도 이력이 충돌합니다.")
        if not existing:
            db.execute("INSERT INTO mail_attempt VALUES (?,?,?,?,?,?)", tuple(attempt))
    original_events = {row["id"]: tuple(row) for row in db.execute(
        "SELECT * FROM audit_event WHERE entity='mail_document'"
    )}
    for event in mail.execute("SELECT * FROM audit_event WHERE entity='mail_document' ORDER BY id"):
        existing = original_events.get(event["id"])
        if existing != tuple(event):
            db.execute("""INSERT INTO audit_event(company_id,plant_code,actor,entity,record_id,
                before_state,after_state,reason,happened_at) VALUES (?,?,?,?,?,?,?,?,?)""", tuple(event)[1:])
