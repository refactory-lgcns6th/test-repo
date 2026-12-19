"""VDF: 구매요청 양식(문서유형·품목별 납기·미등록 자재·첨부·단계 승인)과 RFQ 작성 정책(구매요청↔RFQ 다대다, 공급사 회신, 부분·대체 견적).

아산 제1공장(AS) 시연 데이터 위에서 돈다: 요청 M12345 김민준, 1단계 승인 M10021 이성민(설비보전팀 팀장),
2단계 승인 P10007 박지현(구매팀), 구매 담당 P10031 박민수.
"""
import base64
import unittest

from tests.support import Client, later, start


class VdfRfqTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        env = start()
        cls.api = Client(env["vdf"], {"X-Api-Key": "vdf-demo-M12345"})  # 외부 API: 요청자 김민준의 API 키
        cls.web = Client(env["vdf_web"], {})

    def as_(self, login, m, p, b=None, plant="AS"): return self.web(m, p, b, X_Erp_User=f"C01/{plant}/{login}")
    def buyer(self, *a): return self.as_("P10031", *a)

    def new_pr(self, lines, **extra):
        st, pr = self.api("POST", "/purchase/purchase-requests", {"need_by": later(), "reason": "시험 요청", "lines": lines, **extra})
        self.assertEqual(st, 201, pr)
        return pr

    def approved_pr(self, lines):
        key = self.new_pr(lines)["request_key"]
        self.assertEqual(self.api("POST", f"/purchase/purchase-requests/{key}/request-approval", {})[0], 200)
        self.assertEqual(self.as_("M10021", "POST", f"/purchase/purchase-requests/{key}/validate", {"comment": "확인"})[0], 200)
        self.assertEqual(self.as_("P10007", "POST", f"/purchase/purchase-requests/{key}/validate", {})[0], 200)
        return key

    def rfq(self, body):
        st, r = self.buyer("POST", "/purchase/purchase-orders", {"title": "시험 견적", "due_at": f"{later(3)} 18:00", **body})
        self.assertEqual(st, 201, r)
        return r

    def test_demo_pr_and_rfq_from_policy_example(self):
        st, pr = self.buyer("GET", "/purchase/purchase-requests/PR-1043")
        self.assertEqual(st, 200, pr)
        self.assertEqual((pr["title"], pr["doc_type"]["label"], pr["dept"], pr["purchasing_dept"], pr["state"]["code"]),
                         ("TFE 증착기 정기 보전 부품 구매", "설비 유지보수 자재", "MNT", "P100", "approved"))
        self.assertEqual([(ln["line_no"], ln["item_code"], ln["need_by"]) for ln in pr["lines"]],
                         [(10, "MAT-100110", "2026-12-24"), (20, "MAT-300106", "2026-12-24"), (30, None, "2026-12-28")])
        self.assertEqual(pr["lines"][2]["item_name"], "피라니 진공 게이지", "미등록 자재는 적힌 품목명")
        self.assertEqual([(r["name"], r["reviewer_dept"], r["done_by"], r["comment"]) for r in pr["reviews"]],
                         [("요청 부서 팀장 승인", "MNT", "M10021", "요청 내용 확인, 승인합니다."), ("구매팀 승인", "P100", "P10007", "구매 진행 가능")])
        self.assertEqual([f["filename"] for f in pr["attachments"]], ["TFE증착기_PM부품사양서.pdf", "TFE라인A_설비배치도.png"])
        self.assertEqual([(d["order_id"], d["name"], d["supplier"], d["alternative_group"], d["state"]) for d in pr["documents"]],
                         [(1, "P00001", "V14", "P00001", "draft"), (2, "P00002", "V16", "P00001", "draft"), (3, "P00003", "V07", "P00001", "draft")])
        st, r = self.buyer("GET", "/purchase/purchase-orders/1")
        self.assertEqual((r["type_label"], r["partial_ok"], r["valid_days"], r["request_keys"]), ("일반 물품 견적", True, 30, ["PR-1043"]))
        self.assertEqual([a["supplier"] for a in r["alternatives"]], ["V16", "V07"])
        self.assertEqual([(ln["line_no"], ln["model_no"], ln["requested"], ln["quoted"]) for ln in r["lines"]],
                         [(10, "LP-A6120", 20, False), (20, "QC-6G", 10, False), (30, "", 5, False)])
        st, f = self.buyer("GET", f"/purchase/attachments/{pr['attachments'][0]['id']}")
        self.assertTrue(base64.b64decode(f["content_base64"]).startswith(b"%PDF"))
        self.assertEqual(self.web("GET", f"/purchase/attachments/{pr['attachments'][0]['id']}", X_Erp_User="C01/IC/park")[0], 404, "다른 사업장은 못 연다")

    def test_pr_form_fields_and_tier_validation(self):
        pr = self.new_pr([{"item_code": "MAT-100110", "qty": 2, "line_no": 10, "need_by": later(10), "equipment": "TFE 증착기 A"},
                          {"item_name": "피라니 진공 게이지", "specification": "5×10⁻⁴~1,000 Torr, DC 24V", "uom": "EA", "qty": 1, "line_no": 20}],
                         title="증착기 PM 부품", doc_type="ZCON", remark="급하지 않음",
                         attachments=[{"filename": "사양.txt", "mime_type": "text/plain", "content_base64": base64.b64encode(b"spec").decode()}])
        key = pr["request_key"]
        self.assertEqual((pr["doc_type"]["code"], pr["lines"][1]["item_code"], pr["lines"][0]["equipment"], pr["reviews"]), ("ZCON", None, "TFE 증착기 A", []))
        big = base64.b64encode(b"0" * (4 * 1024 * 1024 + 1)).decode()
        for body, status in (({"attachments": [{"filename": "큰.bin", "mime_type": "application/octet-stream", "content_base64": big}]}, 413),
                             ({"doc_type": "ZZZZ"}, 400)):
            st, _ = self.api("POST", "/purchase/purchase-requests", {"need_by": later(), "reason": "x", "lines": [{"item_code": "MAT-100110", "qty": 1}], **body})
            self.assertEqual(st, status, body)
        self.assertEqual(self.api("POST", "/purchase/purchase-requests", {"need_by": later(), "reason": "x", "lines": [{"item_name": "규격 없음", "qty": 1}]})[0],
                         400, "미등록 자재는 규격·단위가 있어야 한다")
        # 승인 요청을 하면 단계 승인 두 개가 생긴다: 요청 부서 팀장 → 구매 담당 조직(P100)
        st, got = self.api("POST", f"/purchase/purchase-requests/{key}/request-approval", {})
        self.assertEqual([(r["reviewer_dept"], r["status"]) for r in got["reviews"]], [("MNT", "pending"), ("P100", "waiting")])
        self.assertEqual(self.api("POST", f"/purchase/purchase-requests/{key}/request-approval", {})[0], 409, "두 번 요청 불가")
        self.assertEqual(self.as_("P10007", "POST", f"/purchase/purchase-requests/{key}/validate", {})[0], 403, "순서대로만")
        st, got = self.as_("M10021", "POST", f"/purchase/purchase-requests/{key}/validate", {"comment": "확인했습니다"})
        self.assertEqual((st, got["state"]["code"]), (200, "to_approve"))
        self.assertEqual(self.as_("M10021", "POST", f"/purchase/purchase-requests/{key}/validate", {})[0], 403)
        st, got = self.as_("P10007", "POST", f"/purchase/purchase-requests/{key}/validate", {})
        self.assertEqual(([r["comment"] for r in got["reviews"]], got["state"]["code"]), (["확인했습니다", "구매팀 승인"], "approved"))

    def test_pr_and_rfq_are_many_to_many(self):
        a = self.approved_pr([{"item_code": "MAT-100110", "qty": 4, "line_no": 10}, {"item_code": "MAT-300106", "qty": 2, "line_no": 20}])
        b = self.approved_pr([{"item_code": "MAT-100110", "qty": 3, "line_no": 10}])
        x = self.rfq({"supplier": "V14", "lines": [{"request_key": a, "request_line": 10}, {"request_key": b, "request_line": 10}]})  # 두 구매요청 → RFQ 하나
        y = self.rfq({"supplier": "V16", "lines": [{"request_key": a, "request_line": 20}]})  # 구매요청 하나 → RFQ 둘
        self.assertEqual(x["request_keys"], sorted([a, b]))
        st, pa = self.buyer("GET", f"/purchase/purchase-requests/{a}")
        self.assertEqual(sorted(d["name"] for d in pa["documents"]), sorted([x["name"], y["name"]]))
        self.assertEqual(self.buyer("POST", "/purchase/purchase-orders", {"supplier": "V14", "title": "t", "due_at": later(3),
                                                                           "lines": [{"request_key": a, "request_line": 10, "qty": 5}]})[0], 409, "구매요청 잔량보다 많이 요청 불가")
        self.assertEqual(self.buyer("POST", "/purchase/purchase-orders", {"supplier": "V14", "title": "t", "due_at": later(3),
                                                                           "lines": [{"request_key": self.new_pr([{"item_code": "MAT-100110", "qty": 1}])["request_key"],
                                                                                      "request_line": 1}]})[0], 409, "승인 전 요청 불가")
        st, o = self.buyer("PUT", f"/purchase/purchase-orders/{x['order_id']}", {"partner_ref": "Q", "lines": [
            {"line_no": n, "unit_minor": 80000, "delivery_on": later(14)} for n in (10, 20)]})
        self.assertEqual((st, o["total"]["net_minor"]), (200, 560000), o)
        self.assertEqual([ln["request_line"] for ln in o["lines"]], [f"{a}/10", f"{b}/10"])
        # 묶인 RFQ 로 발주하면 두 구매요청 잔량이 같이 준다
        self.assertEqual(self.buyer("POST", f"/purchase/purchase-orders/{x['order_id']}/confirm", {})[0], 200)
        rem = lambda k: [ln["remaining"] for ln in self.buyer("GET", f"/purchase/purchase-requests/{k}")[1]["lines"]]
        self.assertEqual((rem(a), rem(b)), ([0, 2], [0]))
        self.assertEqual(self.buyer("GET", f"/purchase/purchase-requests/{b}")[1]["state"]["code"], "done")

    def test_responses_partial_substitute_and_unregistered(self):
        key = self.approved_pr([{"item_code": "MAT-100110", "qty": 2, "line_no": 10},
                                {"item_name": "피라니 진공 게이지", "specification": "5×10⁻⁴~1,000 Torr, DC 24V, 0~10V", "uom": "EA", "qty": 1, "line_no": 20}])
        r = self.rfq({"rfq_type": "STANDARD", "partial_ok": False, "supplier": "V07",
                      "lines": [{"request_key": key, "request_line": 10, "substitute_ok": False}, {"request_key": key, "request_line": 20}]})
        doc = r["order_id"]
        ln10 = {"line_no": 10, "qty": 2, "unit_minor": 110000, "delivery_on": later(14)}
        ln20 = {"line_no": 20, "qty": 1, "unit_minor": 55000, "delivery_on": later(14), "is_substitute": True, "offered_product": "피라니 게이지 PG-100", "maker": "가상센서"}
        put = lambda body: self.buyer("PUT", f"/purchase/purchase-orders/{doc}", {"partner_ref": "Q-7", "valid_till": later(30), **body})
        self.assertEqual(put({"lines": [ln20]})[0], 409, "부분 견적 불가")
        self.assertEqual(put({"lines": [{**ln10, "is_substitute": True, "offered_product": "다른 실린더"}, ln20]})[0], 409, "대체품 불가 품목")
        self.assertEqual(put({"lines": [ln10, ln20], "meets": False})[0], 400, "미충족이면 예외사항 필수")
        st, o = put({"lines": [ln10, ln20], "tax_included": True, "shipping_minor": 5000, "payment_terms": "월말 마감 30일"})
        self.assertEqual(st, 200, o)
        self.assertEqual(([ln["unit_minor"] for ln in o["lines"]], o["total"]["charges_minor"], o["lines"][1]["is_substitute"]), ([100000, 50000], 5000, True))
        # 미등록 자재는 기준정보에 등록한 자재코드를 지정해야 발주된다
        confirm = lambda body: self.buyer("POST", f"/purchase/purchase-orders/{doc}/confirm", body)
        st, err = confirm({})
        self.assertEqual(st, 409, err)
        self.assertIn("미등록 자재", err["error"]["message"])
        self.assertEqual(self.web("PUT", "/master/admin/items", {"code": "MAT-500110", "name": "피라니 진공 게이지", "specification": "5×10⁻⁴~1,000 Torr, DC 24V, 0~10V", "uom_code": "EA"},
                                  X_Erp_User="C01/HQ/admin")[0], 200)
        st, po = confirm({"lines": [{"line_no": 20, "item_code": "MAT-500110"}]})
        self.assertEqual((st, [ln["item_code"] for ln in po.get("lines", [])]), (200, ["MAT-100110", "MAT-500110"]), po)
        self.assertIn("MAT-500110", [h["item_code"] for h in self.api("GET", "/purchase/purchase-history?supplier=V07", X_Api_Key="vdf-demo-P10031")[1]])

    def test_capex_requirements_and_responses(self):
        key = self.approved_pr([{"item_code": "MAT-100110", "qty": 1, "line_no": 10}])
        line = {"request_key": key, "request_line": 10, "attrs": {"tech_spec": "사양서 참조"}, "applies": ["install"]}
        head = {"rfq_type": "CAPEX", "supplier": "V14", "attrs": {"warranty": "2년", "acceptance": "시운전 후 검수", "cost_breakdown": True}}
        st, err = self.buyer("POST", "/purchase/purchase-orders", {**head, "title": "t", "due_at": later(3), "attrs": {"warranty": "2년"}, "lines": [line]})
        self.assertEqual((st, err["error"].get("missing")), (400, ["검수 기준", "세부 비용 명세 요청"]))
        st, err = self.buyer("POST", "/purchase/purchase-orders", {**head, "title": "t", "due_at": later(3), "lines": [line]})
        self.assertEqual((st, err["error"].get("missing")), (400, ["설치 및 시운전 요구사항"]), "설치가 해당 있으면 필수")
        r = self.rfq({**head, "lines": [{**line, "attrs": {"tech_spec": "사양서 참조", "install": "현장 설치·시운전 포함"}}]})
        self.assertEqual(r["unit_label"], "장비 가격")
        base = {"line_no": 10, "qty": 1, "unit_minor": 9000000, "delivery_on": later(30)}
        put = lambda attrs: self.buyer("PUT", f"/purchase/purchase-orders/{r['order_id']}", {"partner_ref": "C-1", "lines": [{**base, "attrs": attrs}]})
        st, err = put({"performance_ok": True, "warranty_period": "2년"})
        self.assertEqual((st, err["error"].get("missing")), (400, ["설치비", "시운전 비용"]))
        st, o = put({"performance_ok": True, "warranty_period": "2년", "install_minor": 300000, "commissioning_minor": 200000})
        self.assertEqual((st, o["total"]["charges_minor"]), (200, 500000), o)
        st, po = self.buyer("POST", f"/purchase/purchase-orders/{r['order_id']}/confirm", {})
        self.assertEqual((st, po["state"]), (200, "to approve"), "기준 금액 이상이라 구매팀 승인 대기")
        self.assertEqual(self.as_("M10021", "POST", f"/purchase/purchase-orders/{r['order_id']}/approve", {})[0], 403)
        self.assertEqual(self.as_("P10007", "POST", f"/purchase/purchase-orders/{r['order_id']}/approve", {})[1]["state"], "purchase")

    def test_rfq_mail_body_follows_policy_and_hides_pr_link(self):
        st, mail = self.api("POST", "/mail/documents", {"order_id": 1}, X_Api_Key="vdf-demo-P10031")
        self.assertEqual(st, 201, mail)
        for text in ("P00001 (일반 물품 견적)", "견적 제출 기한: 2026-12-10 18:00", "구매기업: VDF디스플레이", "30. 피라니 진공 게이지",
                     "[회신 항목]", "- 배송비 및 부가가치세 포함 여부 명시"):
            self.assertIn(text, mail["body"])
        self.assertNotIn("PR-", mail["body"], "구매요청 연결은 공급사에게 보이지 않는다")
        self.assertEqual(mail["recipient"], "sales@v14.example")


if __name__ == "__main__":
    unittest.main()
