"""Read-only purchasing view for a locally configured Ven:Fit backend."""
import re
import secrets
from dataclasses import dataclass, field
from urllib.parse import parse_qs, quote

if __package__:
    from . import purchasing as erp
    from . import rfq_mail
else:
    import purchasing as erp
    import rfq_mail

ROUTE = ["venfit", "v1", "purchase-requests"]


@dataclass(frozen=True)
class Config:
    token: str = field(repr=False)
    account: tuple[str, str, str]
    instance: str = "narugyeol-local"

    @classmethod
    def from_env(cls, env):
        token = env.get("VENFIT_ERP_TOKEN", "")
        account = env.get("VENFIT_ERP_ACCOUNT", "")
        if not token and not account:
            return None
        instance = env.get("VENFIT_ERP_INSTANCE_ID", "narugyeol-local")
        parts = account.split("/")
        if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", token):
            raise ValueError("VENFIT_ERP_TOKEN은 32~128자의 URL 안전 문자로 설정해 주세요.")
        if len(parts) != 3 or not all(parts):
            raise ValueError("VENFIT_ERP_ACCOUNT는 회사/사업장/로그인 형식으로 설정해 주세요.")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", instance):
            raise ValueError("VENFIT_ERP_INSTANCE_ID는 1~64자의 URL 안전 문자로 설정해 주세요.")
        return cls(token, tuple(parts), instance)


def member(db, config):
    user = db.execute("""SELECT * FROM member WHERE company_id=? AND plant_code=? AND login=?""",
                      config.account).fetchone()
    if user is None:
        raise erp.DomainError("Ven:Fit 조회 계정을 사용할 수 없습니다.", 403)
    return user


def parameters(query):
    try:
        args = parse_qs(query, keep_blank_values=True, strict_parsing=True, max_num_fields=3,
                        errors="strict")
    except ValueError as error:
        raise erp.DomainError("Ven:Fit 조회 조건을 확인해 주세요.") from error
    if args.keys() - {"requestId", "limit", "offset"} or any(len(values) != 1 for values in args.values()):
        raise erp.DomainError("Ven:Fit 조회 조건을 확인해 주세요.")
    if "requestId" in args:
        key = args["requestId"][0]
        if not 1 <= len(key) <= 128 or set(args) != {"requestId"} or any(char.isspace() for char in key):
            raise erp.DomainError("요청번호 형식을 확인해 주세요.")
        return key, 0, 0
    limit = args.get("limit", ["50"])[0]
    offset = args.get("offset", ["0"])[0]
    if not re.fullmatch(r"[0-9]{1,3}", limit) or not re.fullmatch(r"[0-9]{1,9}", offset) or not 1 <= int(limit) <= 100:
        raise erp.DomainError("limit은 1~100, offset은 0 이상의 정수여야 합니다.")
    return None, int(limit), int(offset)


def request_header(row, instance, version):
    identity = (instance, row["company_id"], row["plant_code"], row["name"])
    return {
        "externalKey": "/".join(quote(value, safe="") for value in identity),
        "requestId": row["name"], "requestVersion": version,
        "requester": row["owner"], "status": row["status"], "reason": row["reason"],
        "requestDate": row["transaction_date"], "requiredDate": row["schedule_date"],
    }


def rfq_view(db, user, rfq):
    detail = erp.rfq_detail(db, user, rfq["name"])
    quotes = erp.quote_list(db, user, rfq["name"])
    messages = rfq_mail.messages(db, user, rfq["name"]) if user["role"] == "buyer" else []
    return {
        "rfqId": rfq["name"], "requestId": rfq["request_name"], "currency": rfq["currency"],
        "supplierCodes": [row["vendor"] for row in detail["suppliers"]],
        "lines": [
            {"rfqLineId": row["idx"], "requestId": row["request_name"], "requestLineId": row["request_idx"],
             "itemCode": row["item_code"], "unitCode": row["uom_code"], "qtyMilli": row["qty_milli"]}
            for row in detail["lines"]
        ],
        "quotes": [
            {"quoteId": offer["name"], "supplierCode": offer["vendor"],
             "supplierQuoteNumber": offer["external_number"], "validUntil": offer["valid_till"],
             "lines": [
                 {"quoteLineId": row["idx"], "rfqLineId": row["rfq_idx"], "requestId": row["request_name"],
                  "requestLineId": row["request_idx"], "itemCode": row["item_code"], "unitCode": row["uom_code"],
                  "offeredQtyMilli": row["offered_milli"], "unitPriceMinor": row["unit_minor"],
                  "taxBasisPoints": row["tax_bp"], "deliveryDate": row["delivery_on"]}
                 for row in offer["lines"]
             ]}
            for offer in quotes
        ],
        "mail": [
            {"supplierCode": row["vendor"], "status": row["delivery_status"] or row["state"],
             "replyQuoteId": row["reply_quote"]}
            for row in messages
        ],
    }


def order_view(row):
    return {
        "orderId": row["name"], "quoteId": row["quote"], "supplierCode": row["vendor"],
        "currency": row["currency"], "status": row["status"],
        "totalMinor": sum(line["gross_minor"] for line in row["lines"]),
        "lines": [
            {"orderLineId": line["idx"], "quoteLineId": line["quote_idx"], "requestId": line["request_name"],
             "requestLineId": line["request_idx"], "qtyMilli": line["qty_milli"],
             "unitPriceMinor": line["unit_minor"], "taxMinor": line["tax_minor"], "totalMinor": line["gross_minor"],
             "deliveryDate": line["delivery_on"]}
            for line in row["lines"]
        ],
    }


def read(db, config, authorization, query):
    if config is None:
        raise erp.DomainError("API 경로를 찾을 수 없습니다.", 404)
    scheme, _, supplied = (authorization or "").partition(" ")
    if (scheme.lower() != "bearer" or not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", supplied)
            or not secrets.compare_digest(supplied, config.token)):
        raise erp.DomainError("Ven:Fit 조회 인증이 필요합니다.", 401)
    user = member(db, config)
    key, limit, offset = parameters(query)
    scope = {"erpInstanceId": config.instance, "companyId": user["company_id"], "plantId": user["plant_code"]}
    if key is None:
        # shortcut: slice the scoped demo list in memory, move the window into SQL for larger data sets.
        rows = erp.list_requests(db, user)
        return {
            **scope,
            "requests": [
                request_header(row, config.instance, erp.request_version(db, user["company_id"], row["name"]))
                for row in rows[offset:offset + limit]
            ],
            "nextOffset": offset + limit if offset + limit < len(rows) else None,
        }
    request = erp.request_detail(db, user, key)
    return {
        **scope,
        "request": request_header(request, config.instance, request["version"]),
        "lines": [
            {"requestLineId": row["idx"], "itemCode": row["item_code"], "itemName": row["item_name"],
             "unitCode": row["uom_code"], "qtyMilli": row["qty_milli"],
             "orderedQtyMilli": row["ordered_milli"], "remainingQtyMilli": row["remaining_milli"]}
            for row in request["lines"]
        ],
        "rfqs": [rfq_view(db, user, row) for row in erp.list_rfqs(db, user, key)],
        "handoffs": [
            {"handoffId": row["approval_key"], "recommendedQuoteIds": row["offers"],
             "selectionReason": row["selection_reason"], "createdAt": row["created_at"]}
            for row in erp.list_handoffs(db, user, key)
        ],
        "orders": [order_view(row) for row in erp.list_orders(db, user, key)],
    }
