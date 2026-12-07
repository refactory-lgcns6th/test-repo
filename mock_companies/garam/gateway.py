"""가람디스플레이 API 게이트웨이. 외부(벤핏)는 이 주소 하나만 안다.

  /api/master/...   → 기준정보 서비스
  /api/purchase/... → 구매 서비스
  /api/mail/...     → 메일 서비스

인증: X-Api-Key (회사가 벤핏에 발급한 키) + X-Erp-User (회사/사업장/로그인)
"""
import hmac

from garam.common import API_KEY, URLS
from kit.web import HttpError, make_gateway


def authorize(req):
    if req.params.get("prefix") != "api":
        raise HttpError(404, "경로 없음")
    if not hmac.compare_digest(req.header("X-Api-Key") or "", API_KEY):
        raise HttpError(401, "X-Api-Key 가 없거나 틀렸습니다.")


app = make_gateway("garam-gateway", URLS, authorize, ("X-Erp-User",))
