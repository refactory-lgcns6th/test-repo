"""VDF디스플레이(B형): 인수인계서의 첫 공동 작업 확인 기준을 재현한다.

외부 시스템(어댑터)이 하는 일은 직원 API 키로 외부 API(gateway)에, ERP 직원이 하는 일은 직원용 진입점(web)에 부른다.
"""
import unittest

from tests.support import Client, eventually, later, start


class VdfFlowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        env = start()
        cls.raw = Client(env["vdf"], {})  # 외부 API: 직원 한 명의 API 키로 들어온다(Odoo 사용자 API 키)
        cls.web = Client(env["vdf_web"], {})

    def vf(self, who, m, p, b=None): return self.raw(m, p, b, X_Api_Key=f"vdf-demo-{who.split('/')[-1]}")
    def kim(self, *a): return self.vf("C01/IC/kim", *a)
    def vf_park(self, *a): return self.vf("C01/IC/park", *a)
    def park(self, m, p, b=None): return self.web(m, p, b, X_Erp_User="C01/IC/park")
    def choi(self, m, p, b=None): return self.web(m, p, b, X_Erp_User="C01/IC/choi")
    def jung(self, m, p, b=None): return self.web(m, p, b, X_Erp_User="C01/IC/jung")  # 설비팀 팀장(1차 승인)

    def lines(self):
        st, pr = self.vf_park("GET", "/purchase/purchase-requests/PR-1042")
        self.assertEqual(st, 200, pr)
        return {ln["item_code"]: ln for ln in pr["lines"]}, pr

    def test_1_same_request_two_lines(self):
        lines, pr = self.lines()
        self.assertEqual(pr["request_key"], "PR-1042")
        self.assertEqual((lines["MAT-100101"]["requested"], lines["MAT-100102"]["requested"]), (10, 20))
        self.assertEqual(len(pr["lines"]), 2)
        st, mine = self.kim("GET", "/purchase/purchase-requests/PR-1042")
        self.assertEqual(st, 200, "요청자 본인은 열 수 있다")

    def test_2_scope(self):
        for who in ("C01/PT/lee", "C02/IC/han"):
            st, _ = self.vf(who, "GET", "/purchase/purchase-requests/PR-1042")
            self.assertEqual(st, 404, who)
        self.assertEqual(self.raw("GET", "/purchase/purchase-requests/PR-1042", X_Api_Key="wrong")[0], 401)
        self.assertEqual(self.raw("GET", "/purchase/purchase-requests/PR-1042", X_Erp_User="C01/IC/park")[0], 401, "키 없이 사용자만 적어서는 못 들어온다")
        st, me = self.raw("GET", "/master/me", X_Api_Key="vdf-demo-park", X_Erp_User="C01/IC/choi")
        self.assertEqual((st, me["login"]), (200, "park"), "X-Erp-User 를 적어도 키 주인으로 들어온다")
        st, _ = self.vf_park("GET", "/master/internal/members/C01/IC/park")
        self.assertEqual(st, 404, "내부 API는 게이트웨이 밖으로 안 나간다")
        # 경로 허용 목록 대신 키 주인의 역할로 막는다(Odoo 그룹 권한과 같은 자리)
        self.assertEqual(self.vf_park("GET", "/master/stock")[0], 200, "구매 담당자 키로는 직원 화면에서 하는 조회를 다 할 수 있다")
        self.assertEqual(self.kim("POST", "/purchase/purchase-requests/PR-1042/validate", {})[0], 403, "요청자 키로 승인은 못 한다")

    def test_2b_api_keys(self):
        st, made = self.park("POST", "/master/me/api-keys", {"name": "테스트 연동"})
        self.assertEqual(st, 201, made)
        self.assertEqual(self.raw("GET", "/master/me", X_Api_Key=made["key"])[1]["login"], "park")
        self.assertNotIn("key", self.park("GET", "/master/me/api-keys")[1][-1], "원문은 다시 보여 주지 않는다")
        self.assertEqual(self.park("DELETE", f"/master/me/api-keys/{made['id']}")[0], 200)
        self.assertEqual(self.raw("GET", "/master/me", X_Api_Key=made["key"])[0], 401, "지운 키는 못 쓴다")

    def approve(self, key):
        """구매요청 승인 두 단계(OCA tier validation): 요청 부서 팀장(jung) → 구매팀 승인자(choi)."""
        self.assertEqual(self.kim("POST", f"/purchase/purchase-requests/{key}/request-approval", {})[0], 200)
        self.assertEqual(self.jung("POST", f"/purchase/purchase-requests/{key}/validate", {})[0], 200)
        st, pr = self.choi("POST", f"/purchase/purchase-requests/{key}/validate", {})
        self.assertEqual((st, pr["state"]["code"]), (200, "approved"), pr)
        return pr

    def new_pr(self, lines, reason="테스트 요청"):
        st, pr = self.kim("POST", "/purchase/purchase-requests", {"need_by": later(), "reason": reason, "lines": lines})
        self.assertEqual((st, pr["state"]["code"]), (201, "draft"), pr)
        return pr["request_key"]

    def test_3_full_flow_remaining(self):
        # 단계 승인: 1단계는 요청 부서(설비팀) 팀장, 2단계는 구매팀 승인자. 순서대로만 된다
        self.assertEqual(self.choi("POST", "/purchase/purchase-requests/PR-1042/validate", {})[0], 403, "1단계는 구매팀 승인자가 못 한다")
        self.assertEqual(self.park("POST", "/purchase/purchase-requests/PR-1042/validate", {})[0], 403, "구매 담당자는 승인 불가")
        st, pr = self.jung("POST", "/purchase/purchase-requests/PR-1042/validate", {})
        self.assertEqual((st, pr["state"]["code"], [r["status"] for r in pr["reviews"]]), (200, "to_approve", ["approved", "pending"]))
        self.assertEqual(self.jung("POST", "/purchase/purchase-requests/PR-1042/validate", {})[0], 403, "팀장은 2단계 불가")
        self.assertEqual(self.park("POST", "/purchase/purchase-requests/PR-1042/rfqs", {"suppliers": [{"supplier": "V01"}]})[0], 409, "승인 전에는 RFQ 불가")
        st, pr = self.choi("POST", "/purchase/purchase-requests/PR-1042/validate", {})
        self.assertEqual((pr["state"]["code"], [r["done_by"] for r in pr["reviews"]]), ("approved", ["jung", "choi"]))

        # 공급사마다 RFQ 한 장, 둘째는 대안으로 묶인다(Odoo alternative RFQ)
        st, made = self.park("POST", "/purchase/purchase-requests/PR-1042/rfqs", {"suppliers": [{"supplier": "V01"}, {"supplier": "V02"}]})
        self.assertEqual(st, 201, made)
        docs = {d["supplier"]: d for d in made["documents"]}
        v01, v02 = docs["V01"]["order_id"], docs["V02"]["order_id"]
        self.assertEqual({d["alternative_group"] for d in made["documents"]}, {docs["V01"]["name"]})
        self.assertRegex(docs["V01"]["name"], r"^P\d{5}$")

        # 메일 초안 → 수정 → 낡은 버전 승인 거절 → 승인 → 실패 → 재시도 성공 → 문서 sent
        st, mail = self.vf_park("POST", "/mail/documents", {"order_id": v01})
        self.assertEqual(st, 201, mail)
        self.assertIn("sales@hangyeol.example", mail["recipient"])
        st, mail2 = self.park("PUT", f"/mail/documents/{mail['id']}", {"body": mail["body"] + "\n급건입니다."})
        self.assertEqual(mail2["revision"], 2)
        self.assertEqual(self.park("POST", f"/mail/documents/{mail['id']}/approve", {"approval_key": "m-1", "revision": 1})[0], 409)
        self.assertEqual(self.park("POST", f"/mail/documents/{mail['id']}/approve", {"approval_key": "m-1", "revision": 2})[0], 200)
        st, d = self.park("POST", f"/mail/documents/{mail['id']}/dispatch", {"outcome": "failed"})
        self.assertEqual(d["deliveries"][0]["status"], "failed")
        st, d = self.park("POST", f"/mail/documents/{mail['id']}/dispatch", {"outcome": "accepted"})
        st, d = self.park("POST", f"/mail/documents/{mail['id']}/dispatch", {"outcome": "accepted"})
        self.assertEqual([a["outcome"] for a in d["attempts"]], ["failed", "accepted"], "성공한 수신자는 다시 보내지 않음")
        eventually(lambda: self.park("GET", f"/purchase/purchase-orders/{v01}")[1]["state"] == "sent")  # MailDispatched 이벤트

        # 회신은 RFQ 행에 적는다. V02 는 2번 품목을 안 적었다 → 수량 0, 단가 없음
        st, o1 = self.park("PUT", f"/purchase/purchase-orders/{v01}", {"partner_ref": "Q-V01", "valid_till": "2026-12-31", "lines": [
            {"line_no": 1, "qty": 10, "unit_minor": 110000, "delivery_on": "2026-12-16"}, {"line_no": 2, "qty": 20, "unit_minor": 3000, "delivery_on": "2026-12-16"}]})
        self.assertEqual((st, o1["reply"]["partner_ref"]), (200, "Q-V01"), o1)
        st, o2 = self.vf_park("PUT", f"/purchase/purchase-orders/{v02}", {"partner_ref": "Q-V02", "lines": [{"line_no": 1, "unit_minor": 115000, "delivery_on": "2026-12-14"}]})
        self.assertEqual(st, 200, o2)
        self.assertEqual([(ln["qty"], ln["unit_minor"]) for ln in o2["lines"]], [(10, 115000), (0, None)])

        # 대안 비교: 구매요청 품목별로 묶고 싼 순서
        st, cmp = self.park("GET", f"/purchase/purchase-orders/{v02}/compare")
        rows = {p["request_line"]: [r["supplier"] for r in p["rows"]] for p in cmp["products"]}
        self.assertEqual(rows, {"PR-1042/1": ["V01", "V02"], "PR-1042/2": ["V01", "V02"]})

        # V01 1번 행을 고르면 V02 같은 품목 행은 수량 0
        st, chosen = self.park("POST", f"/purchase/purchase-orders/{v01}/lines/1/choose", {})
        self.assertEqual(st, 200, chosen)
        self.assertEqual(self.park("GET", f"/purchase/purchase-orders/{v02}")[1]["lines"][0]["qty"], 0)
        self.assertEqual(self.park("POST", f"/purchase/purchase-orders/{v02}/lines/2/choose", {})[0], 409, "회신 없는 행은 못 고른다")

        # 확정: 열린 대안이 있으면 취소·유지를 정해야 한다. 도가니 6개만 → 합계 792,000원(기준 미만이라 바로 발주)
        st, err = self.park("POST", f"/purchase/purchase-orders/{v01}/confirm", {"lines": [{"line_no": 1, "qty": 6}]})
        self.assertEqual((st, err["error"]["alternatives"]), (409, [docs["V02"]["name"]]))
        st, po = self.park("POST", f"/purchase/purchase-orders/{v01}/confirm", {"lines": [{"line_no": 1, "qty": 6}], "alternatives": "keep"})
        self.assertEqual((st, po["state"], po["total"]["gross_minor"]), (200, "purchase", 792000), po)
        self.assertEqual(po["lines"][0]["request_line"], "PR-1042/1")
        lines, pr = self.lines()
        self.assertEqual((lines["MAT-100101"]["remaining"], lines["MAT-100102"]["remaining"]), (4, 0))
        self.assertEqual(self.park("GET", f"/purchase/purchase-orders/{v02}")[1]["state"], "draft", "유지한 대안은 열린 채로")

        # 확정된 문서의 RFQ 메일은 닫힌다(PurchaseOrderConfirmed 이벤트) → 더 보낼 수 없음
        eventually(lambda: self.park("GET", f"/mail/documents/{mail['id']}")[1]["state"] == "closed")
        self.assertEqual(self.park("POST", f"/mail/documents/{mail['id']}/dispatch", {"outcome": "accepted"})[0], 409)

        # 잔량 초과 발주는 거절, 취소하면 잔량이 돌아온다
        st, err = self.park("POST", f"/purchase/purchase-orders/{v02}/confirm", {"lines": [{"line_no": 1, "qty": 5}]})
        self.assertEqual(st, 409, err)
        self.assertEqual(self.park("PUT", f"/purchase/purchase-orders/{v01}", {"lines": [{"line_no": 1, "unit_minor": 1, "delivery_on": "2026-12-16"}]})[0], 409, "발주된 문서에는 회신을 못 적는다")
        self.assertEqual(self.park("POST", f"/purchase/purchase-orders/{v01}/cancel", {"reason": "테스트"})[0], 200)
        lines, pr = self.lines()
        self.assertEqual((lines["MAT-100101"]["remaining"], pr["state"]["code"]), (10, "approved"))

        # 회신을 다시 받으면 덮어쓰고 변경 기록에 남는다
        self.park("PUT", f"/purchase/purchase-orders/{v02}", {"partner_ref": "Q-V02-2", "lines": [{"line_no": 1, "unit_minor": 112000, "delivery_on": "2026-12-14"}]})
        st, doc = self.park("GET", f"/purchase/purchase-orders/{v02}")
        self.assertEqual(doc["lines"][0]["unit_minor"], 112000)
        self.assertIn("공급사 회신 수정", doc["history"][-1]["reason"])
        self.assertIn("115000 → 10×112000", doc["history"][-1]["reason"])

    def test_5_confirm_without_quote_and_po_mail(self):
        """Odoo 18 RFQ의 Confirm Order: 회신 없이 거래처 단가표로 바로 발주하고, 발주서를 메일로 보낸다. 잠근 발주는 못 취소한다."""
        key = self.new_pr([{"item_code": "MAT-100101", "qty": 2}, {"item_code": "MAT-100102", "qty": 10}], "단가 계약품 보충")
        self.approve(key)
        st, made = self.park("POST", f"/purchase/purchase-requests/{key}/rfqs", {"suppliers": [{"supplier": "V01"}]})
        oid = made["documents"][0]["order_id"]
        st, rfq_mail = self.park("POST", "/mail/documents", {"order_id": oid})
        self.assertEqual(self.kim("POST", f"/purchase/purchase-orders/{oid}/confirm", {})[0], 403, "요청자 역할은 발주를 확정하지 못한다")

        st, po = self.park("POST", f"/purchase/purchase-orders/{oid}/confirm", {})
        self.assertEqual((st, po["state"]), (200, "purchase"), po)
        self.assertEqual([ln["unit_minor"] for ln in po["lines"]], [120000, 3000], "V01 단가표")
        self.assertEqual(po["total"]["gross_minor"], 297000)
        self.assertTrue(po["confirmed_at"])
        st, pr = self.vf_park("GET", f"/purchase/purchase-requests/{key}")
        self.assertEqual((sum(ln["remaining"] for ln in pr["lines"]), pr["state"]["code"]), (0, "done"), "다 발주되면 구매요청 완료")
        self.assertIn(oid, [h["order_id"] for h in self.vf_park("GET", "/purchase/purchase-history?supplier=V01")[1]])

        # 견적요청 메일은 닫히고, 발주서 메일은 확정된 문서에만 쓸 수 있다
        eventually(lambda: self.park("GET", f"/mail/documents/{rfq_mail['id']}")[1]["state"] == "closed")
        self.assertEqual(self.park("POST", "/mail/documents", {"order_id": oid})[0], 409)
        st, po_mail = self.park("POST", "/mail/documents", {"order_id": oid, "template": "PO"})
        self.assertEqual(st, 201, po_mail)
        self.assertIn("MAT-100101 2EA × 120,000원", po_mail["body"])
        st, sent = self.park("POST", f"/mail/documents/{po_mail['id']}/approve", {"approval_key": f"po-{oid}", "revision": 1})
        self.assertEqual(self.park("POST", f"/mail/documents/{po_mail['id']}/dispatch", {"outcome": "accepted"})[1]["state"], "queued")
        self.assertEqual(self.park("GET", f"/purchase/purchase-orders/{oid}")[1]["state"], "purchase", "발주서 메일은 상태를 되돌리지 않는다")

        # 잠금(Odoo Lock): 잠긴 발주도 발주서는 쓸 수 있고, 취소는 잠금을 풀어야 된다
        self.assertEqual(self.park("POST", f"/purchase/purchase-orders/{oid}/lock", {})[1]["state"], "done")
        self.assertEqual(self.park("POST", "/mail/documents", {"order_id": oid, "template": "PO"})[0], 201)
        self.assertEqual(self.park("POST", f"/purchase/purchase-orders/{oid}/cancel", {})[0], 409)
        self.assertEqual(self.park("POST", f"/purchase/purchase-orders/{oid}/unlock", {})[1]["state"], "purchase")
        # 발주를 취소하면 아직 안 보낸 발주서 메일도 닫히고 구매요청은 다시 승인 완료
        draft = self.park("POST", "/mail/documents", {"order_id": oid, "template": "PO"})[1]
        self.assertEqual(self.park("POST", f"/purchase/purchase-orders/{oid}/cancel", {"reason": "테스트"})[0], 200)
        eventually(lambda: self.park("GET", f"/mail/documents/{draft['id']}")[1]["state"] == "closed")
        self.assertEqual(self.vf_park("GET", f"/purchase/purchase-requests/{key}")[1]["state"]["code"], "approved")

        # 최소 수량을 못 채우면 쓸 단가가 없다 → 공급사 회신을 먼저 적으라는 안내
        key = self.new_pr([{"item_code": "MAT-100102", "qty": 5}], "소량")
        self.approve(key)
        oid = self.park("POST", f"/purchase/purchase-requests/{key}/rfqs", {"suppliers": [{"supplier": "V01"}]})[1]["documents"][0]["order_id"]
        st, err = self.park("POST", f"/purchase/purchase-orders/{oid}/confirm", {})
        self.assertEqual(st, 409, err)
        self.assertIn("공급사 회신", err["error"]["message"])

    def test_4_create_request_and_history(self):
        st, pr = self.kim("POST", "/purchase/purchase-requests", {"need_by": later(), "reason": "예비품", "lines": [{"item_code": "MAT-100102", "qty": 5}]})
        self.assertEqual((st, pr["lines"][0]["requested"]), (201, 5))
        self.assertEqual(self.kim("POST", "/purchase/purchase-requests", {"need_by": later(), "reason": "x", "lines": [{"item_code": "NOPE", "qty": 1}]})[0], 400)
        st, prices = self.vf_park("GET", "/master/prices?item=MAT-100101&on=2026-12-07")
        self.assertEqual([p["supplier"] for p in prices], ["V02", "V01"])

    def test_6_pr_external_id(self):
        """응답을 못 받은 Ven:Fit 이 같은 external_id 로 다시 보내도 PR 은 하나만 생긴다."""
        body = {"need_by": later(), "reason": "외부 키", "external_id": "vf-pr-1", "lines": [{"item_code": "MAT-100102", "qty": 1}]}
        st, pr = self.kim("POST", "/purchase/purchase-requests", body)
        self.assertEqual(st, 201, pr)
        st, err = self.kim("POST", "/purchase/purchase-requests", body)
        self.assertEqual((st, err["error"]["request_key"]), (409, pr["request_key"]), "재전송은 새 PR 없이 처음 번호")
        st, found = self.vf_park("GET", "/purchase/purchase-requests?external_id=vf-pr-1")
        self.assertEqual((st, [p["request_key"] for p in found]), (200, [pr["request_key"]]), "응답을 못 받으면 요청 키로 먼저 찾는다(E.6)")
        self.assertEqual(self.vf_park("GET", "/purchase/purchase-requests?external_id=vf-none")[1], [], "없으면 빈 목록 → 그때만 다시 등록")
        body.pop("external_id")
        a, b = (self.kim("POST", "/purchase/purchase-requests", body)[1]["request_key"] for _ in range(2))
        self.assertNotEqual(a, b, "키 없이 보내면 예전처럼 따로 등록")

    def test_7_adapter_through_api_keys(self):
        """외부 시스템(어댑터)은 직원 키로 직원이 하는 일을 똑같이 한다: 요청자 키로 구매요청, 구매 담당자 키로 RFQ·회신·확정."""
        st, pr = self.kim("POST", "/purchase/purchase-requests", {"need_by": later(), "reason": "외부 연동 요청",
                                                                  "lines": [{"item_code": "MAT-100101", "qty": 4}, {"item_code": "MAT-100102", "qty": 8}]})
        key = pr["request_key"]
        self.assertEqual(self.kim("POST", f"/purchase/purchase-requests/{key}/request-approval", {})[0], 200)
        self.assertEqual(self.vf("C01/IC/jung", "POST", f"/purchase/purchase-requests/{key}/validate", {})[0], 200, "팀장 키로 1단계")
        self.assertEqual(self.vf("C01/IC/choi", "POST", f"/purchase/purchase-requests/{key}/validate", {})[1]["state"]["code"], "approved")
        st, made = self.vf_park("POST", "/purchase/purchase-orders", {
            "supplier": "V02", "title": "외부 연동 RFQ", "due_at": "2026-12-20 18:00", "alternatives": [{"supplier": "V01"}],
            "lines": [{"request_key": key, "request_line": 1}, {"request_key": key, "request_line": 2}]})
        self.assertEqual(st, 201, made)
        first, alt = made["order_id"], made["created_alternatives"][0]["order_id"]
        self.assertEqual([ln["line_no"] for ln in made["lines"]], [10, 20])
        self.vf_park("PUT", f"/purchase/purchase-orders/{first}", {"lines": [{"line_no": 10, "unit_minor": 110000, "delivery_on": "2026-12-16"}]})
        self.vf_park("PUT", f"/purchase/purchase-orders/{alt}", {"lines": [{"line_no": 10, "unit_minor": 120000, "delivery_on": "2026-12-12"},
                                                                         {"line_no": 20, "unit_minor": 3000, "delivery_on": "2026-12-12"}]})
        st, cmp = self.vf_park("GET", f"/purchase/purchase-orders/{first}/compare")
        self.assertEqual([r["supplier"] for r in cmp["products"][0]["rows"]], ["V02", "V01"], "1번 품목은 V02 가 싸다")
        st, po = self.vf_park("POST", f"/purchase/purchase-orders/{first}/confirm", {"alternatives": "keep"})
        self.assertEqual((st, po["total"]["net_minor"]), (200, 440000), po)
        st, po2 = self.vf_park("POST", f"/purchase/purchase-orders/{alt}/confirm", {"lines": [{"line_no": 10, "qty": 0}]})
        self.assertEqual((st, po2["total"]["net_minor"]), (200, 24000), "남은 대안에서 2번 품목만 발주")
        st, pr = self.vf_park("GET", f"/purchase/purchase-requests/{key}")
        self.assertEqual((pr["state"]["code"], [d["state"] for d in pr["documents"]]), ("done", ["purchase", "purchase"]))
        self.assertEqual(self.kim("POST", f"/purchase/purchase-orders/{first}/cancel", {})[0], 403, "요청자 키로는 발주를 못 건드린다")

    def test_10_reject_and_order_approval(self):
        """반려(OCA reject_tier) → 초안으로 되돌림, 기준 금액 이상 발주는 구매팀 승인(Odoo to approve)."""
        key = self.new_pr([{"item_code": "MAT-100101", "qty": 50}], "도가니 대량")
        self.assertEqual(self.jung("POST", f"/purchase/purchase-requests/{key}/validate", {})[0], 409, "초안은 승인 대상이 아니다")
        self.kim("POST", f"/purchase/purchase-requests/{key}/request-approval", {})
        st, pr = self.jung("POST", f"/purchase/purchase-requests/{key}/reject", {"comment": "수량 근거 보완"})
        self.assertEqual((st, pr["state"]["code"], pr["reviews"][0]["comment"]), (200, "rejected", "수량 근거 보완"))
        self.assertEqual(self.kim("POST", f"/purchase/purchase-requests/{key}/reset", {})[1]["state"]["code"], "draft")
        self.approve(key)

        oid = self.park("POST", f"/purchase/purchase-requests/{key}/rfqs", {"suppliers": [{"supplier": "V01"}]})[1]["documents"][0]["order_id"]
        st, po = self.park("POST", f"/purchase/purchase-orders/{oid}/confirm", {})
        self.assertEqual((st, po["state"], po["total"]["gross_minor"]), (200, "to approve", 6600000), po)
        self.assertEqual(self.vf_park("GET", f"/purchase/purchase-requests/{key}")[1]["lines"][0]["remaining"], 0, "승인 대기도 잔량에서 뺀다")
        self.assertEqual(self.park("POST", "/mail/documents", {"order_id": oid, "template": "PO"})[0], 409, "승인 전에는 발주서 메일 불가")
        self.assertEqual(self.park("POST", f"/purchase/purchase-orders/{oid}/approve", {})[0], 403)
        self.assertEqual(self.jung("POST", f"/purchase/purchase-orders/{oid}/approve", {})[0], 403, "구매팀 승인자만")
        st, po = self.choi("POST", f"/purchase/purchase-orders/{oid}/approve", {})
        self.assertEqual((po["state"], po["approved_by"]), ("purchase", "choi"))
        self.assertEqual(self.choi("GET", "/purchase/settings")[1], {"double_validation": True, "double_validation_minor": 5000000})
        self.assertEqual(self.park("PUT", "/purchase/settings", {"double_validation_minor": 1})[0], 403)

    def test_8_venfit_reads(self):
        """Ven:Fit 이 PR 등록 전·업체 추천 때 읽는 기준정보와 거래 실적(수행계획서 v1.0 §3.4)."""
        st, items = self.vf_park("GET", "/master/items?q=MAT-100102")
        self.assertEqual((st, [(i["code"], i["pack_uom_code"], i["pack_qty_milli"]) for i in items]), (200, [("MAT-100102", "BOX", 10000)]), "1 BOX = 10 EA")
        self.assertIsNone(self.vf_park("GET", "/master/items?q=MAT-100101")[1][0]["pack_uom_code"], "포장 정보가 없으면 낱개")
        self.assertEqual(self.vf_park("GET", "/master/me")[1]["role"], "buyer")
        sups = {s["code"]: s for s in self.vf_park("GET", "/master/suppliers")[1]}
        self.assertEqual((sups["V01"]["active"], sups["V01"]["contacts"][0]["code"]), (1, "S1"))
        st, hist = self.vf_park("GET", "/purchase/purchase-history?item=MAT-100142")
        self.assertIn(("V12", 6, 98000, "2026-11-25"), [(r["supplier"], r["qty"], r["unit_minor"], r["delivery_on"]) for r in hist], "시연 데이터의 지난 확정 발주")


    def test_9_inbox(self):
        st, inbox = self.park("GET", "/mail/inbox")
        self.assertEqual(st, 200, inbox)
        self.assertGreater(len(inbox), 30, "시연 데이터의 공급사 회신")
        self.assertEqual(inbox, sorted(inbox, key=lambda m: m["received_at"], reverse=True), "최근 것부터")
        quote = next(m for m in inbox if m["reply_to_template"] == "RFQ" and m["attachment_name"])
        self.assertTrue(quote["subject"].startswith("RE: [VDF디스플레이] 견적 요청"))
        mine = self.park("GET", f"/mail/inbox?order_id={quote['order_id']}")[1]
        self.assertIn(quote["id"], [m["id"] for m in mine])
        self.assertTrue(all(m["order_id"] == quote["order_id"] for m in mine))
        unread = next(m for m in inbox if m["read_at"] is None)
        st, m = self.park("POST", f"/mail/inbox/{unread['id']}/read", {})
        self.assertTrue(m["read_at"])
        self.assertEqual(self.park("POST", f"/mail/inbox/{unread['id']}/read", {})[1]["read_at"], m["read_at"], "처음 읽은 시각 유지")
        self.assertEqual(self.web("GET", f"/mail/inbox/{unread['id']}", X_Erp_User="C01/PT/lee")[0], 404, "다른 사업장 메일은 안 보인다")
        self.assertEqual(self.vf_park("GET", "/mail/inbox")[0], 200, "구매 담당자 키로는 받은 메일도 본다")
        st, sent = self.park("GET", "/mail/documents")
        self.assertEqual(st, 200, sent)
        original = next(m for m in sent if m["id"] == quote["reply_to"])
        self.assertEqual(original["replies"], sum(m["reply_to"] == original["id"] for m in inbox), "보낸 메일의 회신 수")
        self.assertTrue(any(m["replies"] == 0 for m in sent), "회신 없는 보낸 메일도 있다")

if __name__ == "__main__":
    unittest.main()
