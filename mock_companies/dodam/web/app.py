"""도담푸드 직원용 진입점. 회사 안 사람만 쓰고, 모든 업무 경로를 내부 서비스로 넘긴다.

권한은 각 서비스가 X-Emp-No 로 판단한다. Ven:Fit 은 이 서비스가 아니라 gateway 로 붙는다.
"""
from dodam.common import URLS
from kit.web import HttpError, make_gateway


def authorize(req):
    # shortcut: 로그인 없이 X-Emp-No 를 믿는다(시연 계정 선택), 운영이면 SSO 세션으로 바꾼다
    if req.params.get("prefix") != "erp":
        raise HttpError(404, "경로 없음")


app = make_gateway("dodam-web", URLS, authorize, ("X-Emp-No",))
