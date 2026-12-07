"""Purchasing-owned data supplied to the mail process and its replies."""
import base64
from datetime import date, timedelta

if __package__:
    from . import purchasing as erp
    from .mail_protocol import call_mail
else:
    import purchasing as erp
    from mail_protocol import call_mail


def rfq_for_buyer(db, user, rfq):
    header = erp.get_rfq(db, user, rfq)
    erp.require_role(user, "buyer")
    return header


def draft_defaults(db, user, header, vendor):
    company, rfq = user["company_id"], header["name"]
    request = erp.get_request(db, user, header["request_name"])
    erp.require_approved(request)
    contact = erp.found(db.execute("""SELECT c.code,c.email FROM rfq_supplier r JOIN contact c
        ON (c.company_id,c.vendor,c.code)=(r.company_id,r.vendor,r.contact_code)
        WHERE r.company_id=? AND r.rfq=? AND r.vendor=?""", (company, rfq, vendor)).fetchone())
    template = db.execute("SELECT id,body FROM mail_template WHERE company_id=? AND id='RFQ'", (company,)).fetchone()
    if template is None:
        raise erp.DomainError("회사에 RFQ 메일 템플릿이 없습니다.", 409)
    lines = erp.records(db, """SELECT f.idx,i.name,i.specification,f.uom_code,r.qty_milli
        FROM request_for_quotation_item f
        JOIN item i ON (i.company_id,i.code)=(f.company_id,f.item_code)
        JOIN material_request_item r ON (r.company_id,r.parent,r.idx)=(f.company_id,f.request_name,f.request_idx)
        WHERE f.company_id=? AND f.parent=? ORDER BY f.idx""", (company, rfq))
    listing = "\n".join(f"{line['idx']}. {line['name']} · {line['specification']} · "
                        f"{line['qty_milli'] / 1000:g} {line['uom_code']}" for line in lines)
    summary = f"요청 {request['name']}\n필요일 {request['schedule_date']}\n\n{listing}"
    return {"contact_code": contact["code"], "recipient": contact["email"], "template": template["id"],
            "subject": f"[{rfq}] 견적요청", "body": f"{template['body']}\n\n{summary}",
            "attachment_id": f"{rfq}-SPEC", "filename": f"{rfq}.txt", "summary": summary}


def reply_number(message):
    return f"MOCK-{message['id']}"


def decorate(db, user, rfq, result):
    view = result if isinstance(result, list) else [result]
    for message in view:
        reply = db.execute("""SELECT name FROM supplier_quotation
            WHERE company_id=? AND rfq=? AND vendor=? AND external_number=?""",
            (user["company_id"], rfq, message["vendor"], reply_number(message))).fetchone()
        message["reply_quote"] = reply["name"] if reply else None
    return result


def call(port, token, command, user, rfq, vendor, data, defaults):
    return call_mail(port, token, command, {
        "scope": dict(zip(("company_id", "plant_code", "login"), erp.scope(user))),
        "rfq": rfq, "vendor": vendor, "data": data, "defaults": defaults,
    })


def register_mock_reply(db, user, rfq, vendor, message):
    rfq_for_buyer(db, user, rfq)
    number = reply_number(message)
    existing = next((quote for quote in erp.quote_list(db, user, rfq)
                     if quote["vendor"] == vendor and quote["external_number"] == number), None)
    if existing:
        return existing
    header = erp.rfq_detail(db, user, rfq)
    today = date.today()
    as_of = today.isoformat()
    lines = []
    for line in header["lines"]:
        price = db.execute("""SELECT unit_minor,lead_days FROM supplier_price
            WHERE company_id=? AND vendor=? AND item_code=? AND currency=? AND minimum_qty_milli<=?
              AND valid_from<=? AND (valid_to IS NULL OR valid_to>=?)
            ORDER BY valid_from DESC,minimum_qty_milli DESC LIMIT 1""",
            (user["company_id"], vendor, line["item_code"], header["currency"], line["qty_milli"], as_of, as_of)).fetchone()
        if price:
            lines.append({"rfq_idx": line["idx"], "offered_milli": line["qty_milli"], "unit_minor": price["unit_minor"],
                          "tax_bp": 1000, "delivery_on": (today + timedelta(days=price["lead_days"])).isoformat()})
    if not lines:
        raise erp.DomainError("이 공급사에 적용할 시연 단가가 없습니다.", 409)
    original = "\n".join(f"{line['rfq_idx']}: {line['offered_milli']} / {line['unit_minor']} / {line['delivery_on']}"
                         for line in lines)
    return erp.register_quote(db, user, rfq, {
        "vendor": vendor, "external_number": number, "valid_till": (today + timedelta(days=14)).isoformat(), "lines": lines,
        "attachment": {"filename": f"{vendor}-reply.txt", "mime_type": "text/plain",
                       "content_base64": base64.b64encode(f"{rfq} · {vendor}\n{original}".encode()).decode()},
    })
