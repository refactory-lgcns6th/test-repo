"""도담푸드 API 게이트웨이. 외부(벤핏)는 이 주소 하나만 안다.

  /erp/master/...    → 기준정보 서비스
  /erp/purchase/...  → 구매 서비스
  /erp/receiving/... → 입고 서비스

인증: Authorization: Bearer <회사가 발급한 토큰> + X-Emp-No (사번)
"""
import hmac

from dodam.common import TOKEN, URLS
from kit.web import HttpError, make_gateway


def authorize(req):
    if req.params.get("prefix") != "erp":
        raise HttpError(404, "경로 없음")
    auth = req.header("Authorization") or ""
    if not auth.startswith("Bearer ") or not hmac.compare_digest(auth[7:], TOKEN):
        raise HttpError(401, "Authorization: Bearer 토큰이 없거나 틀렸습니다.")


app = make_gateway("dodam-gateway", URLS, authorize, ("X-Emp-No",))
