"""Local RFQ correspondence stored in the A-schema mail tables."""
import base64
from datetime import date, timedelta

if __package__:
    from . import purchasing as erp
else:
    import purchasing as erp


def rfq_for_buyer(db, user, rfq):
    header = erp.get_rfq(db, user, rfq)
    erp.require_role(user, "buyer")
    return header


def messages(db, user, rfq):
    rfq_for_buyer(db, user, rfq)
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
        reply = db.execute("""SELECT q.name FROM supplier_quotation q
            WHERE q.company_id=? AND q.supplier=? AND q.external_number=? AND q.docstatus<2 AND EXISTS (
                SELECT 1 FROM supplier_quotation_item l WHERE (l.company_id,l.parent)=(q.company_id,q.name)
                AND l.request_for_quotation=?)""",
            (company, message["vendor"], f"MOCK-{message['id']}", rfq)).fetchone()
        message["reply_quote"] = reply["name"] if reply else None
    return result


def message_for_vendor(db, user, rfq, vendor):
    return next((message for message in messages(db, user, rfq) if message["vendor"] == vendor), None)


def save_draft(db, user, rfq, vendor, data):
    header = rfq_for_buyer(db, user, rfq)
    company, plant, author = erp.scope(user)
    if header["docstatus"] != 1:
        raise erp.DomainError("제출된 견적요청만 메일로 보낼 수 있습니다.", 409)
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
        erp.audit(db, user, "mail_document", str(current["id"]), "draft", "draft", "revision saved")
    else:
        if data:
            raise erp.DomainError("초안을 먼저 만들어 주세요.", 409)
        if db.execute("SELECT 1 FROM mail_document WHERE company_id=? AND rfq=? AND vendor=?",
                      (company, rfq, vendor)).fetchone():
            raise erp.DomainError("다른 담당자가 작성한 초안입니다.", 403)
        contact = erp.found(db.execute("""SELECT c.code,c.email FROM rfq_supplier r JOIN contact c
            ON (c.company_id,c.vendor,c.code)=(r.company_id,r.supplier,r.contact)
            WHERE r.company_id=? AND r.parent=? AND r.supplier=?""", (company, rfq, vendor)).fetchone())
        template = db.execute("SELECT * FROM mail_template WHERE company_id=? AND id='RFQ'", (company,)).fetchone()
        if template is None:
            raise erp.DomainError("회사에 RFQ 메일 템플릿이 없습니다.", 409)
        lines = erp.records(db, """SELECT f.idx,i.name,i.specification,f.uom_code,f.qty_milli,f.schedule_date
            FROM request_for_quotation_item f
            JOIN item i ON (i.company_id,i.code)=(f.company_id,f.item_code)
            WHERE f.company_id=? AND f.parent=? ORDER BY f.idx""", (company, rfq))
        listing = "\n".join(f"{line['idx']}. {line['name']} · {line['specification']} · "
                            f"{line['qty_milli'] / 1000:g} {line['uom_code']}" for line in lines)
        requests = ", ".join(sorted({row[0] for row in db.execute(
            "SELECT material_request FROM request_for_quotation_item WHERE company_id=? AND parent=?", (company, rfq))}))
        summary = f"요청 {requests}\n필요일 {min(line['schedule_date'] for line in lines)}\n\n{listing}"
        attachment = f"{rfq}-SPEC"
        db.execute("INSERT OR IGNORE INTO attachment VALUES (?,?,?,?,?)",
                   (company, attachment, f"{rfq}.txt", "text/plain", summary.encode("utf-8")))
        message_id = db.execute("""INSERT INTO mail_document(company_id,rfq,vendor,contact_code,author,plant_code,
            template,subject,body,attachment_id,recipient) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (company, rfq, vendor, contact["code"], author, plant, template["id"],
             f"[{rfq}] 견적요청", f"{template['body']}\n\n{summary}", attachment, contact["email"])).lastrowid
        erp.audit(db, user, "mail_document", str(message_id), None, "draft", "draft created")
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
    erp.audit(db, user, "mail_document", str(current["id"]), "draft", "queued", "buyer approved exact revision")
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


def mock_reply(db, user, rfq, vendor):
    current = erp.found(message_for_vendor(db, user, rfq, vendor))
    if current["delivery_status"] != "accepted":
        raise erp.DomainError("로컬 발송 접수 후에 모의 회신을 등록할 수 있습니다.", 409)
    if current["reply_quote"]:
        return erp.quote_detail(db, user, current["reply_quote"])
    header = erp.rfq_detail(db, user, rfq)
    today = date.today()
    as_of = today.isoformat()
    lines = []
    for line in header["items"]:
        price = db.execute("""SELECT unit_minor,lead_days FROM supplier_price
            WHERE company_id=? AND vendor=? AND item_code=? AND currency=? AND minimum_qty_milli<=?
              AND valid_from<=? AND (valid_to IS NULL OR valid_to>=?)
            ORDER BY valid_from DESC,minimum_qty_milli DESC LIMIT 1""",
            (user["company_id"], vendor, line["item_code"], header["currency"], line["qty_milli"], as_of, as_of)).fetchone()
        if price:
            lines.append({"request_for_quotation_item": line["idx"], "qty_milli": line["qty_milli"], "unit_minor": price["unit_minor"],
                          "tax_bp": 1000, "delivery_on": (today + timedelta(days=price["lead_days"])).isoformat()})
    if not lines:
        raise erp.DomainError("이 공급사에 적용할 시연 단가가 없습니다.", 409)
    original = "\n".join(f"{line['request_for_quotation_item']}: {line['qty_milli']} / {line['unit_minor']} / {line['delivery_on']}"
                         for line in lines)
    return erp.register_quote(db, user, rfq, {
        "supplier": vendor, "external_number": f"MOCK-{current['id']}",
        "valid_till": (today + timedelta(days=14)).isoformat(), "items": lines,
        "attachment": {"filename": f"{vendor}-reply.txt", "mime_type": "text/plain",
                       "content_base64": base64.b64encode(f"{rfq} · {vendor}\n{original}".encode()).decode()},
    })
