"""견적요청서(RFQ) 작성 정책 표: 유형별 필수·조건부·미사용 항목과 값 바꾸기. 서버 없이 돈다."""
import unittest

from tests.support import ROOT  # noqa: F401  (sys.path 에 mock_companies 를 넣는다)
from dodam.purchase import policy as dodam
from garam.purchase import policy as garam
from kit.web import HttpError


class PolicyTest(unittest.TestCase):
    def missing(self, *args, **kw) -> list:
        with self.assertRaises(HttpError) as e:
            garam.check(*args, **kw)
        self.assertEqual(e.exception.status, 400)
        return e.exception.extra.get("missing", [])

    def test_required_by_type(self):
        R = garam.REQUIRE
        self.assertEqual(garam.check("STANDARD", R, "header", {}), {}, "일반 물품은 추가 필수 항목이 없다")
        self.assertEqual(self.missing("RATE", R, "header", {}), ["계약 기간"])
        self.assertEqual(self.missing("RATE", R, "line", {}), ["연간 예상 구매량", "수량별 견적 구간"])
        self.assertEqual(self.missing("CAPEX", R, "header", {"warranty": "1년"}), ["검수 기준", "세부 비용 명세 요청"])
        self.assertEqual(garam.check("CUSTOM", R, "line", {"tech_spec": "도면 A-12"}), {"tech_spec": "도면 A-12"}, "조건부 항목은 해당 있음일 때만 필수")

    def test_conditional_and_unused(self):
        R = garam.REQUIRE
        self.assertEqual(self.missing("CAPEX", R, "line", {"tech_spec": "x"}, applies=["install"]), ["설치 및 시운전 요구사항"])
        self.assertEqual(self.missing("CUSTOM", R, "line", {"tech_spec": "x"}, applies=["drawing", "tooling"]), ["제작 도면", "금형·치공구 요구사항"])
        for bad in ({"annual_qty": 100}, {"nope": 1}):
            with self.assertRaises(HttpError, msg=bad):
                garam.check("STANDARD", R, "line", bad)

    def test_response_conditional_follows_rfq(self):
        S = garam.RESPOND
        base = {"performance_ok": True, "warranty_period": "2년"}
        self.assertEqual(garam.check("CAPEX", S, "line", base, basis={}), {"performance_ok": 1, "warranty_period": "2년"})
        self.assertEqual(self.missing("CAPEX", S, "line", base, basis={"install": "현장 설치·시운전 포함"}), ["설치비", "시운전 비용"])
        self.assertEqual(garam.check("CAPEX", S, "line", {"performance_ok": False, "warranty_period": "1년", "install_minor": 0, "commissioning_minor": 50000},
                                     basis={"install": "포함"})["install_minor"], 0, "0원도 값이다")
        self.assertEqual(self.missing("CUSTOM", S, "line", {"lead_days": 30}), ["제작 가능 여부"])

    def test_kinds(self):
        self.assertEqual(garam.check("RATE", garam.REQUIRE, "line", {"annual_qty": "1200.5", "qty_breaks": "100/500/1000"})["annual_qty"], 1200500)
        for bad in ({"tier_prices": "x", "supply_volume": -1}, {"tier_prices": "x", "supply_volume": "많이"}):
            with self.assertRaises(HttpError):
                garam.check("RATE", garam.RESPOND, "line", bad)
        with self.assertRaises(HttpError):
            garam.check("CAPEX", garam.RESPOND, "line", {"performance_ok": "예", "warranty_period": "1년"})
        with self.assertRaises(HttpError):
            garam.check("SPOT", garam.REQUIRE, "header", {})

    def test_same_table_in_both_companies(self):
        for name in ("TYPES", "UNIT_LABEL", "COMMON_RESPONSE", "REQUIRE", "RESPOND"):
            self.assertEqual(getattr(garam, name), getattr(dodam, name), f"가람·도담 정책 표가 다릅니다: {name}")

    def test_tax_included_price(self):
        self.assertEqual(garam.excl_tax(110000, 1000), 100000)
        self.assertEqual(garam.excl_tax(1000, 1000), 909)
        self.assertEqual(garam.excl_tax(5000, 0), 5000)


if __name__ == "__main__":
    unittest.main()
