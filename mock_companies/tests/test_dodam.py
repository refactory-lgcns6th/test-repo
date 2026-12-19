"""도담푸드(K-ERP형): 권한, 단가 출처, 잔량 세 가지, 검사 필수·과입고 규칙을 확인한다.

Ven:Fit 이 하는 일은 외부 API(gateway)로, ERP 담당자가 하는 일은 직원용 진입점(web)으로 부른다.
"""
import unittest
from urllib.parse import quote

from tests.support import Client, eventually, start

REQ = "QP20261201001"


class DodamFlowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        env = start()
        cls.api = Client(env["dodam"], {"Authorization": "Bearer dodam-demo-token"})
        cls.web = Client(env["dodam_web"], {})

    def as_(self, emp, m, p, b=None):
        return self.web(m, p, b, X_Emp_No=emp)

    def vf(self, emp, m, p, b=None):
        return self.api(m, p, b, X_Emp_No=emp)

    def buyer(self, *a): return self.as_("E2001", *a)
    def vf_buyer(self, *a): return self.vf("E2001", *a)

    def test_1_permissions(self):
        self.assertEqual(self.vf("E2001", "GET", f"/purchase/sites/IC/approval-requests/{REQ}")[0], 200)
        self.assertEqual(self.vf("E9001", "GET", f"/purchase/sites/IC/approval-requests/{REQ}")[0], 403, "안성 사번은 인천 품의를 못 봄")
        self.assertEqual(self.as_("E1001", "POST", "/purchase/sites/IC/purchase-orders", {"vendor_code": "V100", "lines": []})[0], 403, "생산팀은 발주 권한 없음")
        self.assertEqual(self.api("GET", f"/purchase/sites/IC/approval-requests/{REQ}", X_Emp_No="E2001", Authorization="Bearer x")[0], 401)
        st, me = self.vf("E3001", "GET", "/master/sites/IC/me")
        self.assertIn({"menu": "RCV", "action": "post"}, me["permissions"])
        for m, p in (("POST", "/purchase/sites/IC/purchase-orders"), ("POST", f"/purchase/sites/IC/approval-requests/{REQ}/approve"),
                     ("POST", "/receiving/sites/IC/receipts"), ("GET", "/purchase/internal/orders/IC/x/lines/1")):
            self.assertEqual(self.vf("E2001", m, p, {})[0], 404, f"Ven:Fit 대응표 밖 경로: {m} {p}")

    def test_2_request_lifecycle(self):
        st, r = self.vf("E1001", "POST", "/purchase/sites/IC/approval-requests", {"reason": "예비품", "need_by": "2026-12-20", "lines": [{"item_code": "CL-50", "qty": 4}], "submit": True})
        self.assertEqual((st, r["approval_state"]), (201, "submitted"), r)
        no = r["request_no"]
        self.assertEqual(self.as_("E1001", "POST", f"/purchase/sites/IC/approval-requests/{no}/approve", {})[0], 403)
        st, r = self.as_("E2002", "POST", f"/purchase/sites/IC/approval-requests/{no}/approve", {})
        self.assertEqual((r["approval_state"], r["approved_by"]), ("approved", "E2002"))
        self.assertEqual(self.as_("E2002", "POST", f"/purchase/sites/IC/approval-requests/{no}/close", {"reason": "  "})[0], 400)
        st, r = self.as_("E2002", "POST", f"/purchase/sites/IC/approval-requests/{no}/close", {"reason": "다른 품의로 통합"})
        self.assertEqual((r["closed"]["by"], r["approval_state"]), ("E2002", "approved"), "승인 상태와 종결은 따로")
        st, err = self.buyer("POST", "/purchase/sites/IC/purchase-orders", {"vendor_code": "V100", "lines": [
            {"source_request": no, "source_line": 1, "qty": 1, "price_basis": "item", "price_id": "P-SV50-STD"}]})
        self.assertEqual(st, 409, "종결된 품의는 발주 불가")

    def test_3_flow_three_remainders(self):
        # 외부에서 받은 거래처 견적 접수 → 발주는 생기지 않음
        body = {"handoff_key": "vf-1", "request_no": REQ, "offers": [
            {"vendor_code": "V100", "vendor_name": "한맥위생", "lines": [{"request_line": 1, "qty": 10, "unit_price_minor": 95000, "delivery_on": "2026-12-15"}]},
            {"vendor_code": "V200", "vendor_name": "청솔기계", "lines": [{"request_line": 1, "qty": 10, "unit_price_minor": 93000, "delivery_on": "2026-12-21"}]}]}
        st, inbox = self.vf_buyer("POST", "/purchase/sites/IC/quote-inbox", body)
        self.assertEqual((st, len(inbox["offers"]), inbox["status"]), (201, 2, "received"), inbox)
        self.assertEqual([(o["seq"], o["revision"]) for o in inbox["offers"]], [(1, 1), (2, 1)])
        self.assertRegex(inbox["receipt_no"], r"^QI\d{11}$", "ERP 가 매긴 접수번호(FR-15)")
        again = self.vf_buyer("POST", "/purchase/sites/IC/quote-inbox", body)[1]
        self.assertEqual((again["replay"], again["receipt_no"]), (True, inbox["receipt_no"]), "재전송은 같은 접수번호")
        st, listed = self.vf_buyer("GET", f"/purchase/sites/IC/quote-inbox?request_no={REQ}")
        self.assertEqual((st, [x["receipt_no"] for x in listed]), (200, [inbox["receipt_no"]]))
        first = body["offers"][0]
        changed = {**body, "offers": [{**first, "lines": [{**first["lines"][0], "unit_price_minor": 90000}]}, body["offers"][1]]}
        self.assertEqual(self.vf_buyer("POST", "/purchase/sites/IC/quote-inbox", changed)[0], 409, "같은 키·같은 품의라도 단가가 다르면 거절")
        self.assertEqual(self.vf_buyer("GET", f"/purchase/sites/IC/purchase-orders?request_no={REQ}")[1], [])

        # 문서 단위 접수: 없는 거래처·라인은 그 문서만 거절
        st, mixed = self.vf_buyer("POST", "/purchase/sites/IC/quote-inbox", {"handoff_key": "vf-m", "request_no": REQ, "offers": [
            {"vendor_code": "V999", "lines": [{"request_line": 1, "qty": 10, "unit_price_minor": 1, "delivery_on": "2026-12-15"}]},
            {"vendor_code": "V200", "external_ref": "Q-V200-1", "lines": [{"request_line": 9, "qty": 10, "unit_price_minor": 1, "delivery_on": "2026-12-15"}]}]})
        self.assertEqual((st, mixed["status"], [r["code"] for r in mixed["results"]]), (201, "rejected", ["UNKNOWN_VENDOR", "UNKNOWN_LINE"]), mixed)

        # 같은 거래처의 재견적은 revision 2, 새 접수번호. 같은 견적 번호는 다시 쌓지 않는다
        v100 = {"vendor_code": "V100", "vendor_name": "한맥위생", "external_ref": "Q-V100-2", "lines": [{"request_line": 1, "qty": 10, "unit_price_minor": 91000, "delivery_on": "2026-12-15"}]}
        st, second = self.vf_buyer("POST", "/purchase/sites/IC/quote-inbox", {"handoff_key": "vf-2", "request_no": REQ, "note": "V100 단가 조정", "offers": [v100]})
        self.assertEqual((st, second["offers"][0]["revision"], second["note"]), (201, 2, "V100 단가 조정"), second)
        self.assertNotEqual(second["receipt_no"], inbox["receipt_no"])
        st, again2 = self.vf_buyer("POST", "/purchase/sites/IC/quote-inbox", {"handoff_key": "vf-2b", "request_no": REQ, "offers": [v100]})
        self.assertEqual((again2["results"][0]["replay"], again2["offers"][0]["revision"], again2["offers"][0]["lines"][0]["unit_price_minor"]), (True, 2, 91000))
        bad = self.vf_buyer("POST", "/purchase/sites/IC/quote-inbox", {"handoff_key": "vf-2c", "request_no": REQ,
                                                                       "offers": [{**v100, "lines": [{**v100["lines"][0], "unit_price_minor": 1}]}]})[1]
        self.assertEqual(bad["results"][0]["code"], "EXTERNAL_REF_CONFLICT")
        self.assertEqual([x["handoff_key"] for x in self.vf_buyer("GET", "/purchase/sites/IC/quote-inbox?external_ref=Q-V100-2")[1]], ["vf-2", "vf-2b", "vf-2c"])

        # 업체선정 결과: 견적한 거래처만, 라인 하나에 하나, 발주는 생기지 않음
        award = {"award_key": "aw-1", "request_no": REQ, "vendor_code": "V100", "reason": "납기 충족, 조정 단가 최저"}
        self.assertEqual(self.vf_buyer("POST", "/purchase/sites/IC/quote-awards", {**award, "vendor_code": "V300"})[0], 400, "견적 없는 거래처")
        self.assertEqual(self.vf_buyer("POST", "/purchase/sites/IC/quote-awards", {**award, "request_lines": [9]})[0], 400, "견적에 없는 라인")
        st, aw = self.vf_buyer("POST", "/purchase/sites/IC/quote-awards", award)
        self.assertEqual((st, aw["quote_receipt_no"], aw["request_lines"]), (201, again2["receipt_no"], [1]), "그 거래처의 마지막 견적, 견적한 라인 전부")
        self.assertRegex(aw["receipt_no"], r"^QA\d{11}$")
        self.assertTrue(self.vf_buyer("POST", "/purchase/sites/IC/quote-awards", award)[1]["replay"])
        self.assertEqual(self.vf_buyer("POST", "/purchase/sites/IC/quote-awards", {**award, "award_key": "aw-2", "vendor_code": "V200"})[0], 409, "1번 라인은 이미 선정")
        late = self.vf_buyer("POST", "/purchase/sites/IC/quote-inbox", {**body, "handoff_key": "vf-3"})[1]
        self.assertEqual([r["code"] for r in late["results"]], ["LINE_AWARDED", "LINE_AWARDED"], "선정 끝난 라인의 견적은 받지 않는다")
        self.assertEqual([a["receipt_no"] for a in self.vf_buyer("GET", f"/purchase/sites/IC/quote-awards?request_no={REQ}")[1]], [aw["receipt_no"]])
        self.assertEqual(self.vf_buyer("GET", f"/purchase/sites/IC/purchase-orders?request_no={REQ}")[1], [], "선정만 기록, 발주 없음")

        # 단가 출처 규칙
        def po(lines, vendor="V100"):
            return self.buyer("POST", "/purchase/sites/IC/purchase-orders", {"vendor_code": vendor, "ordered_on": "2026-12-07", "lines": lines})
        bad = [
            ({"price_basis": "vendor", "price_id": "P-SV50-V200"}, "다른 거래처 단가"),
            ({"price_basis": "item", "price_id": "P-SV50-V100"}, "거래처 단가를 공통 단가로"),
            ({"price_basis": "vendor", "price_id": "P-SV50-V100-25"}, "만료된 단가"),
            ({"price_basis": "vendor", "price_id": "P-FG50-V100"}, "다른 품목 단가"),
        ]
        for extra, why in bad:
            st, err = po([{"source_request": REQ, "source_line": 1, "qty": 6, **extra}])
            self.assertEqual(st, 409, f"{why}: {err}")
        st, err = po([{"source_request": REQ, "source_line": 1, "qty": 11, "price_basis": "vendor", "price_id": "P-SV50-V100"}])
        self.assertEqual(st, 409, "품의 수량 초과")

        st, order = po([{"source_request": REQ, "source_line": 1, "qty": 6, "price_basis": "vendor", "price_id": "P-SV50-V100"}])
        self.assertEqual((st, order["supply_amount_minor"], order["policy_version"]), (201, 570000, 1), order)
        no = order["order_no"]

        # 직전단가: 같은 품목·같은 거래처만
        st, err = po([{"source_request": REQ, "source_line": 1, "qty": 1, "price_basis": "last_vendor", "prior": {"order_no": no, "line": 1}}], vendor="V200")
        self.assertEqual(st, 409, "직전단가 거래처 불일치")
        st, err = po([{"source_request": REQ, "source_line": 2, "qty": 1, "price_basis": "last_item", "prior": {"order_no": no, "line": 1}}])
        self.assertEqual(st, 409, "직전단가 품목 불일치")

        # 입고 4 → 검사 전 재고 반영 거절 → 검사 3/1 → 반영 3
        st, rc = self.as_("E3001", "POST", "/receiving/sites/IC/receipts", {"order_no": no, "order_line": 1, "qty": 4})
        self.assertEqual((st, rc["inspection_required"]), (201, True), rc)
        path = f"/receiving/sites/IC/receipts/{no}/1/{rc['receipt_no']}"
        self.assertEqual(self.as_("E3001", "POST", path + "/post", {})[0], 409, "검사 필수 사업장")
        self.assertEqual(self.as_("E3002", "POST", path + "/inspection", {"accepted": 3, "rejected": 0})[0], 409, "합계 불일치")
        self.assertEqual(self.as_("E3002", "POST", path + "/inspection", {"accepted": 3, "rejected": 1, "reject_reason": "가스켓 홈 찍힘"})[0], 201)
        st, posted = self.as_("E3001", "POST", path + "/post", {})
        self.assertEqual((st, posted["posted"]), (201, 3))
        self.assertEqual(self.as_("E3001", "POST", path + "/post", {})[1]["replay"], True, "중복 반영 없음")
        # 구매 서비스는 입고 DB를 보지 않고 StockPosted 이벤트로 반영 수량을 안다
        eventually(lambda: self.buyer("GET", f"/purchase/sites/IC/purchase-orders/{no}")[1]["lines"][0]["posted"] == 3)
        st, err = self.as_("E3001", "POST", "/receiving/sites/IC/receipts", {"order_no": no, "order_line": 1, "qty": 3})
        self.assertEqual(st, 409, f"과입고: {err}")

        # 잔량 세 가지: 미발주 4, 미도착 2, 재고 반영 3
        st, r = self.buyer("GET", f"/purchase/sites/IC/approval-requests/{REQ}")
        self.assertEqual(r["lines"][0]["remaining"], 4)
        st, s = self.as_("E3001", "GET", f"/receiving/sites/IC/orders/{no}/lines/1/status")
        self.assertEqual((s["not_arrived"], s["posted"], s["rejected"], s["inspection_required"]), (2, 3, 1, True))

        # 입고가 있는 발주는 취소할 수 없다(취소하면 같은 수량을 또 발주할 수 있게 됨) → 종결로 끝낸다
        self.assertEqual(self.buyer("POST", f"/purchase/sites/IC/purchase-orders/{no}/cancel", {})[0], 409)
        # 발주 종결 뒤 입고 불가, 이력에는 남음
        self.assertEqual(self.buyer("POST", f"/purchase/sites/IC/purchase-orders/{no}/close", {"reason": "잔량 2개 다음 달 재발주"})[0], 200)
        self.assertEqual(self.as_("E3001", "POST", "/receiving/sites/IC/receipts", {"order_no": no, "order_line": 1, "qty": 1})[0], 409)
        st, hist = self.buyer("GET", "/purchase/sites/IC/purchase-history?item=SV-50")
        self.assertEqual((hist[0]["unit_price_minor"], hist[0]["price_basis"]), (95000, "vendor"))
        self.assertEqual((hist[0]["received"], hist[0]["last_received_at"] is not None), (3, True), "재고 반영된 3개가 납기 실적에")

    def test_4_pr_interface_key(self):
        """응답을 못 받은 Ven:Fit 이 같은 interface_key 로 다시 보내도 청구품의는 하나만 생긴다."""
        path = "/purchase/sites/IC/approval-requests"
        body = {"reason": "연계 키", "interface_key": "vf-pr-1", "lines": [{"item_code": "CL-50", "qty": 1}]}
        st, r = self.vf("E1001", "POST", path, body)
        self.assertEqual(st, 201, r)
        st, err = self.vf("E1001", "POST", path, body)
        self.assertEqual((st, err["error"]["request_no"]), (409, r["request_no"]), "재전송은 새 품의 없이 처음 번호")
        st, found = self.vf("E2001", "GET", f"{path}?interface_key=vf-pr-1")
        self.assertEqual((st, [x["request_no"] for x in found]), (200, [r["request_no"]]), "응답을 못 받으면 연계 키로 먼저 찾는다(E.6)")
        self.assertEqual(self.vf("E2001", "GET", f"{path}?interface_key=vf-none")[1], [])
        st, s = self.vf("E1001", "POST", f"{path}/{r['request_no']}/submit", {})
        self.assertEqual((st, s["approval_state"]), (200, "submitted"), "Ven:Fit 이 요청자 사번으로 상신")
        body.pop("interface_key")
        a, b = (self.vf("E1001", "POST", path, body)[1]["request_no"] for _ in range(2))
        self.assertNotEqual(a, b, "키 없이 보내면 예전처럼 따로 등록")

    def test_5_venfit_reads(self):
        """Ven:Fit 이 PR 등록 전·업체 추천 때 읽는 기준정보와 거래 실적(수행계획서 v1.0 §3.4)."""
        st, items = self.vf_buyer("GET", "/master/sites/IC/items")
        pack = {i["item_code"]: (i["pack_uom_code"], i["pack_qty_milli"]) for i in items}
        self.assertEqual((st, pack["FG-50"], pack["SV-50"]), (200, ("BX", 50000), (None, None)), "입수량 50, 포장 정보 없으면 낱개")
        found = self.vf_buyer("GET", "/master/sites/IC/items?q=" + quote("클램프 SUS304"))[1]
        self.assertEqual([i["item_code"] for i in found], ["CL-50"], "품목명·규격으로 찾기(낱말 모두 포함)")
        self.assertEqual(self.vf_buyer("GET", "/master/sites/IC/items?q=" + quote("없는품목"))[1], [])
        use = {v["vendor_code"]: v["use_yn"] for v in self.vf_buyer("GET", "/master/sites/IC/vendors")[1]}
        self.assertEqual((use["V100"], use["V470"]), ("Y", "N"), "거래를 멈춘 거래처도 목록에 남고 사용여부로 구분")
        rows = lambda item: [(h["order_no"], h["ordered"], h["received"], h["last_received_at"])
                             for h in self.vf_buyer("GET", f"/purchase/sites/IC/purchase-history?item={item}")[1]]
        self.assertEqual(rows("BOX-A4"), [("PO20261117001", 15, 7.5, "2026-11-21 09:00:00")], "일부 입고")
        self.assertEqual(rows("HOSE-FD-25"), [("PO20261110001", 7.5, 0, None)], "아직 입고 없음")


if __name__ == "__main__":
    unittest.main()
