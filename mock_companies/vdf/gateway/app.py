"""VDF디스플레이 외부 API 입구. Odoo 외부 API 처럼, 회사 밖 시스템은 직원 한 명의 API 키로 들어온다.

경로 허용 목록은 없다. 키 주인(직원)의 역할로 각 서비스가 할 수 있는 일을 정한다(Odoo 의 그룹 권한과 같은 자리).
서비스끼리 쓰는 /internal 경로만 막는다. 어떤 외부 시스템이 붙든 ERP 는 그 시스템을 모른다.

인증: X-Api-Key (직원이 기준정보 서비스의 /master/me/api-keys 로 만든 키)
"""
import hashlib

from vdf.common import URLS
from kit.web import HttpError, call, make_gateway


def authorize(req):
    if req.params.get("prefix") != "api":
        raise HttpError(404, "경로 없음")
    key = req.header("X-Api-Key") or ""
    if not key:
        raise HttpError(401, "X-Api-Key 가 없거나 틀렸습니다.")
    st, m = call(URLS["master"], "GET", f"/internal/api-keys/{hashlib.sha256(key.encode()).hexdigest()}")
    if st == 404:
        raise HttpError(401, "X-Api-Key 가 없거나 틀렸습니다.")
    if st != 200:
        raise HttpError(502, "기준정보 서비스 응답 오류")
    return {"X-Erp-User": f"{m['company_id']}/{m['plant_code']}/{m['login']}"}


app = make_gateway("vdf-gateway", URLS, authorize, ())
