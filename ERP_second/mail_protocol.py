"""Loopback service authentication and the procurement-side mail client."""
import http.client
import json
import os

if __package__:
    from .service_core import DomainError
else:
    from service_core import DomainError

MAIL_PORT = 8769
INTERNAL_PATH = "/internal/mail"
TOKEN_HEADER = "X-ERP-Service-Token"
BODY_LIMIT = 1024 * 1024
RESPONSE_LIMIT = 8 * BODY_LIMIT


def service_token():
    value = os.environ.get("ERP_SECOND_SERVICE_TOKEN", "")
    if len(value) < 32 or not all(33 <= ord(char) <= 126 for char in value):
        raise RuntimeError("ERP_SECOND_SERVICE_TOKEN에 32자 이상의 서비스 키를 설정하세요.")
    return value


def call_mail(port, token, command, payload):
    if token is None:
        raise DomainError("RFQ 메일 서비스가 연결되지 않았습니다.", 503)
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        conn.request("POST", INTERNAL_PATH, json.dumps({"command": command, **payload}).encode(),
                     {"Content-Type": "application/json", TOKEN_HEADER: token})
        response = conn.getresponse()
        raw = response.read(RESPONSE_LIMIT + 1)
        if len(raw) > RESPONSE_LIMIT:
            raise ValueError("mail response too large")
        result = json.loads(raw)
        if response.status == 200:
            if not isinstance(result, list if command == "list" else dict):
                raise ValueError("invalid mail response")
            return result
        if response.status in {400, 403, 404, 409, 503} and isinstance(result, dict) and isinstance(result.get("error"), str):
            raise DomainError(result["error"], response.status)
        raise ValueError("unexpected mail status")
    except (OSError, ValueError, http.client.HTTPException) as error:
        raise DomainError("RFQ 메일 서비스에 연결할 수 없습니다. 잠시 후 다시 시도해 주세요.", 503) from error
    finally:
        conn.close()
