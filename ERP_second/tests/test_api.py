import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, timedelta
from functools import partial
from http.cookiejar import CookieJar
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener

from ERP_second import purchasing as erp
from ERP_second import mail_reintegration, server

PER_USER = ("transitions", "can_edit")


class QuietHandler(server.Handler):
    def log_message(self, *args):
        pass


def token(login):
    return f"token nrg-{login}:narugyeol-demo-{login}"


def shared(document):
    return {key: value for key, value in document.items() if key not in PER_USER}


class PurchasingAPI(TestCase):
    def start_http(self, handler, *, port=0, **options):
        http = self.enterContext(ThreadingHTTPServer(("127.0.0.1", port), partial(handler, **options)))
        thread = Thread(target=http.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(http.shutdown)
        return http

    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.database = Path(folder) / "test.sqlite3"
        erp.initialize(self.database)
        http = self.start_http(QuietHandler, database=self.database)
        self.root = f"http://127.0.0.1:{http.server_port}/api"
        self.request = "/requests/MR-1042"
        self.kim = self.client("C01/IC/kim")
        self.park = self.client("C01/IC/park")
        self.choi = self.client("C01/IC/choi")
        self.anonymous = self.client()
        self.today = date.today()
        self.valid_till = (self.today + timedelta(days=20)).isoformat()
        self.suppliers = {
            "suppliers": [{"supplier": "V01", "contact": "SALES"}, {"supplier": "V02", "contact": "SALES"}]
        }

    def client(self, account=None):
        opener = build_opener(HTTPCookieProcessor(CookieJar()))
        if account:
            self.call(opener, "/auth/login", {"account": account})
        return opener

    def call(self, client, path, data=None, expected=200, *, method=None, auth=None):
        body = json.dumps(data).encode() if data is not None else None
        headers = {"Content-Type": "application/json"}
        if auth is not None:
            headers["Authorization"] = auth
        request = Request(self.root + path, body, headers, method=method)
        try:
            response = client.open(request, timeout=10)
        except HTTPError as error:
            response = error
        with response:
            payload = json.load(response)
            self.assertEqual(response.status, expected, payload)
            return payload

    def api(self, login, path, data=None, expected=200, *, method=None):
        return self.call(self.anonymous, path, data, expected, method=method, auth=token(login))

    def resource(self, doctype, name=None, **query):
        path = "/resource/" + quote(doctype) + ("/" + quote(name) if name else "")
        if query:
            path += "?" + urlencode({key: json.dumps(value) if not isinstance(value, (str, int)) else value
                                     for key, value in query.items()})
        return path

    def request_data(self):
        return {
            "transaction_date": self.today.isoformat(), "schedule_date": self.valid_till,
            "reason": "설비 예방정비", "items": [
                {"item_code": "VALVE", "qty_milli": 10000},
                {"item_code": "GASKET", "qty_milli": 20000},
            ],
        }

    def quote_data(self, supplier, attachment, price, gasket_price, lead_days, offered=10000):
        delivery = (self.today + timedelta(days=lead_days)).isoformat()
        return {"supplier": supplier, "external_number": f"EXT-{supplier}", "valid_till": self.valid_till,
                "attachment_id": attachment, "items": [
                    {"request_for_quotation_item": 1, "qty_milli": offered, "unit_minor": price,
                     "tax_bp": 1000, "delivery_on": delivery},
                    {"request_for_quotation_item": 2, "qty_milli": 20000, "unit_minor": gasket_price,
                     "tax_bp": 1000, "delivery_on": delivery},
                ]}

    def workflow(self, client, request, action, expected=200):
        return self.call(client, request + "/workflow", {"action": action}, expected)

    def approve(self, request):
        state = self.call(self.choi, request)["workflow_state"]
        if state == "Draft":
            self.workflow(self.kim, request, "Submit for Review")
            state = "Pending Review"
        if state == "Pending Review":
            self.workflow(self.park, request, "Review")
        return self.workflow(self.choi, request, "Approve")

    def open_rfq(self, request):
        self.approve(request)
        return self.call(self.park, request + "/rfqs", self.suppliers, 201)

    def order(self, quote, *lines):
        return {"supplier_quotation": quote,
                "items": [{"supplier_quotation_item": idx, "qty_milli": qty} for idx, qty in lines]}

    def assert_consistent(self):
        with closing(erp.connect(self.database)) as db:
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertFalse(db.execute("""SELECT 1 FROM order_usage u JOIN material_request_item l
                ON (l.company_id,l.parent,l.idx)=(u.company_id,u.material_request,u.material_request_item)
                WHERE u.ordered_milli > l.qty_milli""").fetchall())

    # ------------------------------------------------------------ material request and workflow

    def test_request_registration_scope_and_rollback(self):
        self.call(self.client(), "/requests", expected=401)
        before = self.call(self.kim, "/requests")
        data = self.request_data()
        data["items"][1]["item_code"] = "PRIVATE"
        self.call(self.kim, "/requests", data, 400)
        self.assertEqual(self.call(self.kim, "/requests"), before)
        data["items"][1]["item_code"] = "GASKET"
        data.update(company_id="C02", plant_code="CJ", owner="lee", docstatus=1, workflow_state="Approved")
        created = self.call(self.kim, "/requests", data, 201)
        key = "/requests/" + created["name"]
        self.assertRegex(created["name"], rf"^MAT-MR-{self.today.year}-\d{{5}}$")
        self.assertEqual((created["company_id"], created["plant_code"], created["owner"]), ("C01", "IC", "kim"))
        self.assertEqual((created["docstatus"], created["workflow_state"], created["status"]), (0, "Draft", "Draft"))
        self.assertEqual(created["material_request_type"], "Purchase")
        self.assertEqual([line["remaining_milli"] for line in created["items"]], [10000, 20000])
        self.assertEqual([row["action"] for row in created["transitions"]], ["Submit for Review"])
        self.assertEqual(shared(self.call(self.park, key)), shared(created))
        self.assertEqual(self.call(self.park, key)["transitions"], [])
        for account in ("C01/IC/lee", "C01/CJ/han", "C02/IC/yoon"):
            with self.subTest(account=account):
                outsider = self.client(account)
                visible = self.call(outsider, "/requests")
                self.assertNotIn(created["name"], {row["name"] for row in visible})
                company, plant, owner = account.split("/")
                for row in visible:
                    self.assertEqual((row["company_id"], row["plant_code"], row["owner"]), (company, plant, owner))
                self.call(outsider, key, expected=404)
                self.workflow(outsider, key, "Submit for Review", 404)
        self.call(self.kim, "/auth/logout", {})
        self.call(self.kim, key, expected=401)

    def test_workflow_states_roles_and_docstatus(self):
        self.workflow(self.kim, self.request, "Review", 403)
        self.workflow(self.choi, self.request, "Approve", 409)
        self.call(self.park, self.request + "/rfqs", self.suppliers, 409)
        reviewed = self.workflow(self.park, self.request, "Review")
        self.assertEqual((reviewed["workflow_state"], reviewed["docstatus"]), ("Reviewed", 0))
        self.workflow(self.park, self.request, "Review", 409)
        self.workflow(self.park, self.request, "Approve", 403)
        rejected = self.workflow(self.choi, self.request, "Reject")
        self.assertEqual((rejected["workflow_state"], rejected["status"]), ("Rejected", "Draft"))
        self.workflow(self.client("C01/IC/lee"), self.request, "Revise", 404)
        draft = self.workflow(self.kim, self.request, "Revise")
        self.assertTrue(draft["can_edit"])
        self.approve(self.request)
        approved = self.call(self.choi, self.request)
        self.assertEqual((approved["workflow_state"], approved["docstatus"], approved["status"]),
                         ("Approved", 1, "Pending"))
        self.assertEqual([row["action"] for row in approved["transitions"]], ["Cancel"])
        self.assertFalse(approved["can_edit"])
        self.call(self.kim, self.request, {**self.request_data(), "version": approved["version"]}, 409, method="PATCH")
        with closing(erp.connect(self.database)) as db:
            result = db.execute("SELECT after_state FROM audit_event WHERE record_id=? ORDER BY id", ("MR-1042",))
            self.assertEqual([row[0] for row in result],
                             ["Reviewed", "Rejected", "Draft", "Pending Review", "Reviewed", "Approved"])
        wrong = {"suppliers": [self.suppliers["suppliers"][0], {"supplier": "V99", "contact": "SALES"}]}
        self.call(self.park, self.request + "/rfqs", wrong, 400)
        self.assertEqual(self.call(self.park, self.request + "/rfqs"), [])
        rfq = self.call(self.park, self.request + "/rfqs", self.suppliers, 201)
        self.workflow(self.choi, self.request, "Cancel", 409)
        self.call(self.park, self.resource("Request for Quotation", rfq["name"]), {"docstatus": 2}, method="PUT")
        cancelled = self.workflow(self.choi, self.request, "Cancel")
        self.assertEqual((cancelled["workflow_state"], cancelled["docstatus"], cancelled["status"]),
                         ("Cancelled", 2, "Cancelled"))
        self.assertEqual(cancelled["transitions"], [])

    def test_stop_and_reopen_material_request(self):
        self.approve(self.request)
        self.call(self.kim, self.request + "/status", {"status": "Stopped"}, 403)
        stopped = self.call(self.park, self.request + "/status", {"status": "Stopped"})
        self.assertEqual(stopped["status"], "Stopped")
        self.call(self.park, self.request + "/rfqs", self.suppliers, 409)
        reopened = self.call(self.choi, self.request + "/status", {"status": "Submitted"})
        self.assertEqual(reopened["status"], "Pending")
        self.call(self.park, self.request + "/rfqs", self.suppliers, 201)

    def test_request_crud_follows_workflow_edit_rights(self):
        created = self.call(self.kim, "/requests", self.request_data(), 201)
        path = "/requests/" + created["name"]
        edit = {**self.request_data(), "version": created["version"], "reason": "납기와 수량 조정"}
        edit["items"][0]["qty_milli"] = 9000
        self.call(self.park, path, edit, 409, method="PATCH")
        self.call(self.park, path, expected=409, method="DELETE")
        colleague = self.client("C01/IC/lee")
        self.call(colleague, path, edit, 404, method="PATCH")
        self.call(colleague, path, expected=404, method="DELETE")
        invalid = {**edit, "items": [edit["items"][0], {"item_code": "PRIVATE", "qty_milli": 1000}]}
        self.call(self.kim, path, invalid, 400, method="PATCH")
        self.assertEqual(self.call(self.kim, path), created)
        updated = self.call(self.kim, path, edit, method="PATCH")
        self.assertEqual(updated["reason"], "납기와 수량 조정")
        self.assertEqual(updated["items"][0]["qty_milli"], 9000)
        self.assertGreater(updated["version"], created["version"])
        self.call(self.kim, path, edit, 409, method="PATCH")
        pending = self.workflow(self.kim, path, "Submit for Review")
        self.assertFalse(pending["can_edit"])
        self.call(self.kim, path, {**edit, "version": pending["version"]}, 409, method="PATCH")
        self.call(self.kim, path, expected=409, method="DELETE")
        self.workflow(self.park, path, "Reject")
        self.workflow(self.kim, path, "Revise")
        self.assertEqual(self.call(self.kim, path, method="DELETE"), {"name": created["name"], "deleted": True})
        self.call(self.kim, path, expected=404)
        with closing(erp.connect(self.database)) as db:
            events = db.execute("SELECT reason FROM audit_event WHERE record_id=? ORDER BY id", (created["name"],))
            self.assertEqual([row[0] for row in events],
                             ["registered", "edited", "Submit for Review", "Reject", "Revise", "deleted"])

    # ------------------------------------------------------------ fixtures and lists

    def test_demo_fixture_covers_every_state(self):
        rows = {row["name"]: row for row in self.call(self.park, "/requests") if row["name"].startswith("MR-DEMO-")}
        self.assertEqual(len(rows), 8)
        self.assertEqual({row["workflow_state"] for row in rows.values()},
                         {"Draft", "Pending Review", "Reviewed", "Rejected", "Approved"})
        request = self.call(self.park, "/requests/MR-DEMO-006")
        self.assertEqual([line["remaining_milli"] for line in request["items"]], [8000, 24000])
        self.assertEqual((request["status"], request["per_ordered"]), ("Partially Ordered", 20.0))
        joint = self.call(self.park, "/rfqs/RFQ-DEMO-004")
        self.assertEqual(joint["material_requests"], ["MR-DEMO-004", "MR-DEMO-008"])
        self.assertEqual([row["quote_status"] for row in joint["suppliers"]], ["Pending", "Pending"])
        quotes = {quote["name"]: quote for quote in self.call(self.park, "/rfqs/RFQ-DEMO-006/quotes")}
        self.assertEqual(set(quotes), {"SQ-DEMO-061", "SQ-DEMO-062", "SQ-DEMO-062-1"})
        self.assertEqual((quotes["SQ-DEMO-062"]["docstatus"], quotes["SQ-DEMO-062"]["amended_to"]), (2, "SQ-DEMO-062-1"))
        self.assertEqual(quotes["SQ-DEMO-062-1"]["amended_from"], "SQ-DEMO-062")
        orders = self.call(self.park, "/requests/MR-DEMO-006/orders")
        self.assertEqual((orders[0]["status"], orders[0]["items"][0]["gross_minor"]), ("To Receive and Bill", 1056000))

    def test_document_catalog_scope_and_linked_samples(self):
        worklist = self.call(self.park, "/requests")
        self.assertEqual(sum(row["name"].startswith("MR-SAMPLE-") for row in worklist), 20)
        catalogs = {}
        for category, prefix in (("rfqs", "RFQ"), ("quotes", "SQ"), ("orders", "PO")):
            with self.subTest(category=category):
                path = "/documents/" + category
                self.call(self.client(), path, expected=401)
                rows = self.call(self.park, path)
                catalogs[category] = {row["name"]: row for row in rows if row["name"].startswith(prefix + "-SAMPLE-")}
                self.assertEqual(len(catalogs[category]), 20)
                self.assertEqual(self.call(self.client("C01/CJ/han"), path), [])
                self.assertEqual(self.call(self.client("C02/IC/yoon"), path), [])
                visible = {row["name"] for row in self.call(self.kim, "/requests")}
                mine = self.call(self.kim, path)
                self.assertTrue(mine)
                self.assertTrue(all(row["request_name"] in visible for row in mine))
        self.call(self.park, "/documents/invalid", expected=404)
        for order in catalogs["orders"].values():
            quote_row = catalogs["quotes"][order["quote"]]
            rfq = catalogs["rfqs"][order["rfq"]]
            self.assertEqual((quote_row["rfq"], quote_row["request_name"]), (rfq["name"], rfq["request_name"]))
            self.assertEqual(order["request_name"], rfq["request_name"])
            self.assertGreater(order["total_minor"], 0)
        self.assertEqual({row["status"] for row in catalogs["orders"].values()}, {"To Receive and Bill", "Cancelled"})
        self.assert_consistent()

    # ------------------------------------------------------------ quotations and orders

    def test_quote_cancel_amend_and_partial_order(self):
        rfq = self.open_rfq(self.request)
        self.assertEqual([line["material_request_item"] for line in rfq["items"]], [1, 2])
        self.assertEqual([row["supplier"] for row in rfq["suppliers"]], ["V01", "V02"])
        self.assertEqual(rfq["docstatus"], 1)
        quotes_path = "/rfqs/" + rfq["name"] + "/quotes"
        vendor1 = self.quote_data("V01", "V01-OFFER", 120000, 4000, 5)
        vendor2 = self.quote_data("V02", "V02-OFFER", 125000, 3700, 3)
        del vendor2["attachment_id"]
        vendor2["attachment"] = {"filename": "quote.txt", "mime_type": "text/plain", "content_base64": "YTI="}
        offer1 = self.call(self.park, quotes_path, vendor1, 201)
        offer2 = self.call(self.park, quotes_path, vendor2, 201)
        self.call(self.park, quotes_path, vendor1, 409)
        self.call(self.park, quotes_path, {**vendor1, "supplier": "V99", "external_number": "X"}, 400)
        self.assertEqual(self.call(self.park, quotes_path), [offer1, offer2])
        self.assertEqual([offer["items"][0]["unit_minor"] for offer in (offer1, offer2)], [120000, 125000])
        self.assertEqual([line["material_request"] for line in offer1["items"]], ["MR-1042", "MR-1042"])
        self.call(self.client("C01/CJ/han"), quotes_path, expected=404)
        received = self.call(self.park, "/rfqs/" + rfq["name"])
        self.assertEqual([row["quote_status"] for row in received["suppliers"]], ["Received", "Received"])

        amended_terms = {**self.quote_data("V02", "V02-OFFER", 119000, 3600, 4), "external_number": "EXT-V02"}
        self.call(self.choi, f"/quotes/{offer2['name']}/amend", amended_terms, 403)
        amended = self.call(self.park, f"/quotes/{offer2['name']}/amend", amended_terms, 201)
        self.assertEqual((amended["name"], amended["amended_from"], amended["docstatus"]),
                         (offer2["name"] + "-1", offer2["name"], 1))
        self.assertEqual(self.call(self.park, "/quotes/" + offer2["name"])["docstatus"], 2)
        self.call(self.park, f"/quotes/{offer2['name']}/amend", amended_terms, 409)
        again = self.call(self.park, f"/quotes/{amended['name']}/amend", {**amended_terms, "valid_till": self.valid_till}, 201)
        self.assertEqual(again["name"], offer2["name"] + "-2")

        orders = self.request + "/orders"
        payload = self.order(offer1["name"], (1, 6000))
        self.call(self.choi, "/orders", payload, 403)
        self.call(self.park, "/orders", self.order(offer1["name"], (1, 6000), (2, 21000)), 409)
        self.call(self.park, "/orders", self.order(amended["name"], (1, 1000)), 409)
        self.assertEqual(self.call(self.park, orders), [])
        created = self.call(self.park, "/orders", payload, 201)
        line = created["items"][0]
        self.assertEqual((line["supplier_quotation"], line["supplier_quotation_item"], line["material_request"],
                          line["material_request_item"]), (offer1["name"], 1, "MR-1042", 1))
        self.assertEqual((line["net_minor"], line["tax_minor"], line["gross_minor"]), (720000, 72000, 792000))
        self.assertRegex(created["name"], rf"^PUR-ORD-{self.today.year}-\d{{5}}$")
        self.call(self.park, "/orders", payload, 409)
        request = self.call(self.kim, self.request)
        self.assertEqual([line["remaining_milli"] for line in request["items"]], [4000, 20000])
        self.assertEqual(request["status"], "Partially Ordered")
        self.assertEqual(self.call(self.park, orders), [created])
        self.call(self.park, f"/quotes/{offer1['name']}/cancel", {}, 409)
        cancelled = self.call(self.park, f"/orders/{created['name']}/cancel", {})
        self.assertEqual((cancelled["docstatus"], cancelled["status"]), (2, "Cancelled"))
        request = self.call(self.kim, self.request)
        self.assertEqual(([line["remaining_milli"] for line in request["items"]], request["status"]),
                         ([10000, 20000], "Pending"))
        self.call(self.park, f"/quotes/{offer1['name']}/cancel", {})
        erp.initialize(self.database)
        with closing(erp.connect(self.database)) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.assert_consistent()

    def test_concurrent_orders_cannot_exceed_remaining_request(self):
        rfq = self.open_rfq(self.request)
        offer = self.call(self.park, "/rfqs/" + rfq["name"] + "/quotes",
                          self.quote_data("V01", "V01-OFFER", 120000, 4000, 5), 201)
        payload = self.order(offer["name"], (1, 6000))
        clients = [self.park, self.client("C01/IC/park")]

        def submit(client):
            req = Request(self.root + "/orders", json.dumps(payload).encode(), {"Content-Type": "application/json"})
            try:
                with client.open(req, timeout=10) as response:
                    return response.status
            except HTTPError as error:
                with error:
                    return error.status

        with ThreadPoolExecutor(max_workers=2) as executor:
            self.assertEqual(sorted(executor.map(submit, clients)), [201, 409])
        self.assertEqual(len(self.call(self.park, self.request + "/orders")), 1)

    def test_quote_quantity_and_expiry_limit_orders(self):
        rfq = self.open_rfq(self.request)
        quotes = "/rfqs/" + rfq["name"] + "/quotes"
        short_offer = self.quote_data("V01", "V01-OFFER", 120000, 4000, 5, offered=5000)
        expired_offer = self.quote_data("V02", "V02-OFFER", 125000, 3700, 3)
        expired_offer.update(transaction_date=(self.today - timedelta(days=10)).isoformat(),
                             valid_till=(self.today - timedelta(days=1)).isoformat())
        active = self.call(self.park, quotes, short_offer, 201)
        expired = self.call(self.park, quotes, expired_offer, 201)
        self.call(self.park, "/orders", self.order(expired["name"], (1, 1000)), 409)
        self.call(self.park, "/orders", self.order(active["name"], (1, 3000)), 201)
        self.call(self.park, "/orders", self.order(active["name"], (1, 3000)), 409)

    def test_purchase_order_hold_close_and_resume(self):
        order = self.call(self.park, "/orders/PO-DEMO-006")
        method = "/method/erpnext.buying.doctype.purchase_order.purchase_order.update_status"
        self.api("park", method, {"name": order["name"], "status": "Closed"})
        self.api("park", method, {"name": order["name"], "status": "On Hold"}, 409)
        resumed = self.api("park", method, {"name": order["name"], "status": "To Receive and Bill"})["message"]
        self.assertEqual(resumed["status"], "To Receive and Bill")
        self.api("choi", method, {"name": order["name"], "status": "On Hold"}, 403)

    def test_ea_requires_whole_units_and_metres_allow_fractional_quantities(self):
        with closing(erp.connect(self.database)) as db:
            db.execute("INSERT INTO item VALUES ('C01','CABLE','케이블','시연','M')")
        payload = self.request_data()
        payload["items"] = [{"item_code": "VALVE", "qty_milli": 1500}, {"item_code": "CABLE", "qty_milli": 2250}]
        self.assertIn("정수", self.call(self.kim, "/requests", payload, 400)["error"])
        payload["items"][0]["qty_milli"] = 2000
        raised = self.call(self.kim, "/requests", payload, 201)
        request = "/requests/" + raised["name"]
        rfq = self.open_rfq(request)
        quote_path = "/rfqs/" + rfq["name"] + "/quotes"
        terms = self.quote_data("V01", "V01-OFFER", 120000, 4000, 5, offered=1500)
        terms["items"][1]["qty_milli"] = 2250
        self.assertIn("정수", self.call(self.park, quote_path, terms, 400)["error"])
        self.assertEqual(self.call(self.park, quote_path), [])
        terms["items"][0]["qty_milli"] = 2000
        offer = self.call(self.park, quote_path, terms, 201)
        order = self.order(offer["name"], (1, 1500), (2, 1250))
        self.assertIn("정수", self.call(self.park, "/orders", order, 400)["error"])
        self.assertEqual(self.call(self.park, request + "/orders"), [])
        order["items"][0]["qty_milli"] = 1000
        posted = self.call(self.park, "/orders", order, 201)
        self.assertEqual([line["qty_milli"] for line in posted["items"]], [1000, 1250])
        remaining = self.call(self.kim, request)["items"]
        self.assertEqual([line["remaining_milli"] for line in remaining], [1000, 1000])

    # ------------------------------------------------------------ Frappe-style REST API

    def test_resource_api_token_auth_and_scope(self):
        path = self.resource("Material Request")
        self.call(self.anonymous, path, expected=401)
        self.call(self.anonymous, path, expected=401, auth="Bearer something")
        self.call(self.anonymous, path, expected=401, auth="token nrg-park:wrong")
        self.call(self.anonymous, path, expected=401, auth="token missing:narugyeol-demo-park")
        self.assertEqual(self.api("park", "/method/frappe.auth.get_logged_user"), {"message": "park"})
        self.assertEqual(self.api("han", path), {"data": []})
        mine = self.api("kim", self.resource("Material Request", fields=["name", "owner"], limit_page_length=0))
        self.assertTrue(mine["data"])
        self.assertEqual({row["owner"] for row in mine["data"]}, {"kim"})
        self.api("yoon", self.resource("Material Request", "MR-1042"), expected=404)
        self.api("park", self.resource("Unknown Doc"), expected=404)
        self.api("park", self.resource("Supplier"), {"name": "V77"}, 403)
        self.api("park", "/requests", self.request_data(), 403)
        self.call(self.anonymous, "/requests", expected=200, auth=token("park"))

    def test_resource_api_list_filters_fields_and_documents(self):
        approved = self.api("park", self.resource(
            "Material Request", fields=["name", "workflow_state", "status"],
            filters=[["workflow_state", "=", "Approved"], ["name", "like", "MR-DEMO-%"]], order_by="name asc"))
        self.assertEqual([row["name"] for row in approved["data"]], ["MR-DEMO-004", "MR-DEMO-006", "MR-DEMO-008"])
        self.assertEqual(set(approved["data"][0]), {"name", "workflow_state", "status"})
        by_dict = self.api("park", self.resource("Material Request", filters={"status": "Partially Ordered"},
                                                 limit_page_length=500))
        self.assertIn({"name": "MR-DEMO-006"}, by_dict["data"])
        page = self.api("park", self.resource("Material Request", order_by="name asc", limit_start=1,
                                              limit_page_length=2))
        everything = self.api("park", self.resource("Material Request", order_by="name asc", limit_page_length=0))
        self.assertEqual(page["data"], everything["data"][1:3])
        orders = self.api("park", self.resource(
            "Purchase Order", fields=["name", "status"],
            filters=[["Purchase Order Item", "material_request", "=", "MR-DEMO-006"]]))
        self.assertEqual(orders["data"], [{"name": "PO-DEMO-006", "status": "To Receive and Bill"}])
        rfqs = self.api("park", self.resource(
            "Request for Quotation", filters=[["Request for Quotation Item", "material_request", "in",
                                               ["MR-DEMO-008"]]]))
        self.assertEqual(rfqs["data"], [{"name": "RFQ-DEMO-004"}])
        for bad in ({"fields": ["nope"]}, {"filters": [["nope", "=", 1]]}, {"filters": [["name", "~", 1]]},
                    {"filters": "x"}, {"limit_page_length": 501}, {"group_by": "name"}):
            with self.subTest(query=bad):
                self.api("park", self.resource("Material Request", **bad), expected=400)

        document = self.api("park", self.resource("Supplier Quotation", "SQ-DEMO-062-1"))["data"]
        self.assertEqual((document["doctype"], document["docstatus"], document["amended_from"]),
                         ("Supplier Quotation", 1, "SQ-DEMO-062"))
        line = document["items"][0]
        self.assertEqual((line["doctype"], line["parenttype"], line["parentfield"], line["parent"]),
                         ("Supplier Quotation Item", "Supplier Quotation", "items", "SQ-DEMO-062-1"))
        self.assertEqual((line["request_for_quotation"], line["material_request"]), ("RFQ-DEMO-006", "MR-DEMO-006"))
        suppliers = self.api("park", self.resource("Supplier", fields=["name", "supplier_name"]))
        self.assertEqual([row["name"] for row in suppliers["data"]], ["V01", "V02"])
        self.assertEqual(self.api("park", self.resource("Item", "VALVE"))["data"]["stock_uom"], "EA")

    def test_resource_api_workflow_methods(self):
        doc = {"doctype": "Material Request", "name": "MR-1042"}
        transitions = "/method/frappe.model.workflow.get_transitions?" + urlencode({"doc": json.dumps(doc)})
        self.assertEqual(self.api("park", transitions)["message"],
                         [{"action": "Review", "next_state": "Reviewed"},
                          {"action": "Reject", "next_state": "Rejected"}])
        self.assertEqual(self.api("kim", transitions)["message"], [])
        apply = "/method/frappe.model.workflow.apply_workflow"
        self.api("park", apply + "?" + urlencode({"doc": json.dumps(doc), "action": "Review"}), expected=405)
        self.api("kim", apply, {"doc": doc, "action": "Review"}, 403)
        reviewed = self.api("park", apply, {"doc": doc, "action": "Review"})["message"]
        self.assertEqual(reviewed["workflow_state"], "Reviewed")
        approved = self.api("choi", apply, {"doc": json.dumps(doc), "action": "Approve"})["message"]
        self.assertEqual((approved["docstatus"], approved["status"]), (1, "Pending"))
        self.api("park", self.resource("Material Request", "MR-1042"), {"docstatus": 2}, 409, method="PUT")
        self.api("kim", self.resource("Material Request"), {**self.request_data(), "docstatus": 1}, 409)
        stop = "/method/erpnext.stock.doctype.material_request.material_request.update_status"
        self.assertEqual(self.api("park", stop, {"name": "MR-1042", "status": "Stopped"})["message"]["status"], "Stopped")
        self.api("park", self.resource("Material Request", fields=["name"], filters={"status": "Stopped"}))
        self.api("park", "/method/frappe.nope", {}, 404)

    def test_resource_api_multi_request_rfq_to_completed_orders(self):
        mapped = self.api("park", "/method/erpnext.stock.doctype.material_request.material_request."
                                  "make_request_for_quotation?source_name=MR-DEMO-004")["message"]
        self.assertEqual((mapped["doctype"], mapped["docstatus"]), ("Request for Quotation", 0))
        items = [{"material_request": "MR-DEMO-004", "material_request_item": 1},
                 {"material_request": "MR-DEMO-008", "material_request_item": 1}]
        draft = self.api("park", self.resource("Request for Quotation"),
                         {"suppliers": [{"supplier": "V01", "contact": "SALES"}], "items": items[:1]})["data"]
        rfq_path = self.resource("Request for Quotation", draft["name"])
        self.assertEqual(draft["docstatus"], 0)
        self.api("park", self.resource("Request for Quotation"),
                 {"suppliers": [{"supplier": "V01", "contact": "SALES"}],
                  "items": [{"material_request": "MR-DEMO-003", "material_request_item": 1}]}, 409)
        edited = self.api("park", rfq_path, {"items": items}, method="PUT")["data"]
        self.assertEqual(edited["material_requests"], ["MR-DEMO-004", "MR-DEMO-008"])
        self.assertEqual([line["qty_milli"] for line in edited["items"]], [24000, 6000])
        submitted = self.api("park", rfq_path, {"docstatus": 1}, method="PUT")["data"]
        self.assertEqual(submitted["docstatus"], 1)
        self.api("park", rfq_path, {"message_for_supplier": "변경"}, 409, method="PUT")
        self.api("park", rfq_path, expected=409, method="DELETE")

        delivery = (self.today + timedelta(days=4)).isoformat()
        quote = self.api("park", self.resource("Supplier Quotation"), {
            "supplier": "V01", "external_number": "V01-JOINT", "valid_till": self.valid_till,
            "attachment_id": "V01-OFFER", "docstatus": 1, "items": [
                {"request_for_quotation": draft["name"], "request_for_quotation_item": 1, "qty_milli": 24000,
                 "unit_minor": 3900, "tax_bp": 1000, "delivery_on": delivery},
                {"request_for_quotation": draft["name"], "request_for_quotation_item": 2, "qty_milli": 6000,
                 "unit_minor": 118000, "tax_bp": 1000, "delivery_on": delivery}]})["data"]
        self.api("park", self.resource("Supplier Quotation"), {
            "supplier": "V02", "external_number": "V02-JOINT", "valid_till": self.valid_till,
            "attachment_id": "V02-OFFER", "items": [
                {"request_for_quotation": draft["name"], "request_for_quotation_item": 1, "qty_milli": 1000,
                 "unit_minor": 1, "tax_bp": 0, "delivery_on": delivery}]}, 400)
        order = self.api("park", "/method/erpnext.buying.doctype.supplier_quotation.supplier_quotation."
                                 "make_purchase_order?source_name=" + quote["name"])["message"]
        self.assertEqual([line["qty_milli"] for line in order["items"]], [24000, 6000])
        placed = self.api("park", self.resource("Purchase Order"), {**order, "docstatus": 1})["data"]
        self.assertEqual((placed["status"], placed["material_requests"]),
                         ("To Receive and Bill", ["MR-DEMO-004", "MR-DEMO-008"]))
        for name in ("MR-DEMO-004", "MR-DEMO-008"):
            request = self.api("park", self.resource("Material Request", name))["data"]
            self.assertEqual((request["status"], request["per_ordered"]), ("Ordered", 100.0))
        changed = self.api("park", self.resource("Material Request", fields=["name"],
                                                 filters=[["modified", ">", "2000-01-01"], ["status", "=", "Ordered"]]))
        self.assertTrue({"name": "MR-DEMO-008"} in changed["data"])
        self.assert_consistent()

    # ------------------------------------------------------------ setup and mail

    def test_setup_refuses_other_database(self):
        existing = self.database.parent / "existing.sqlite3"
        with closing(sqlite3.connect(existing)) as db:
            db.execute("CREATE TABLE existing (id INTEGER PRIMARY KEY)")
        with self.assertRaises(RuntimeError):
            erp.initialize(existing)
        with closing(sqlite3.connect(existing)) as db:
            self.assertEqual(db.execute("SELECT name FROM sqlite_schema").fetchall(), [("existing",)])
        old = self.database.parent / "old.sqlite3"
        with closing(sqlite3.connect(old)) as db:
            db.execute(f"PRAGMA application_id={erp.APPLICATION_ID}")
            db.execute("PRAGMA user_version=1")
        with self.assertRaisesRegex(RuntimeError, "이전 구조"):
            erp.initialize(old)

    def test_rfq_mail_revision_queue_retry_and_mock_reply(self):
        rfq = self.open_rfq(self.request)
        mailbox = "/rfqs/" + rfq["name"] + "/mail"
        first, second = mailbox + "/V01", mailbox + "/V02"
        self.call(self.choi, mailbox, expected=403)
        self.call(self.client("C01/CJ/han"), mailbox, expected=404)
        draft = self.call(self.park, first + "/draft", {})
        self.assertEqual(self.call(self.park, first + "/draft", {}), draft)
        self.assertIn("10 EA", draft["body"])
        self.assertIn("MR-1042", draft["body"])
        self.assertEqual(draft["recipient"], "sales@v01.example")
        edited = {"revision": 1, "subject": "견적 요청", "body": "변경한 본문"}
        saved = self.call(self.park, first + "/draft", edited)
        self.assertEqual(saved["revision"], 2)
        self.call(self.park, first + "/draft", edited, 409)
        approval = {"revision": 2, "approval_key": "mail-v01"}
        self.call(self.park, first + "/approve", {**approval, "revision": 1}, 409)
        queued = self.call(self.park, first + "/approve", approval)
        self.assertEqual(queued["delivery_status"], "queued")
        self.assertEqual(self.call(self.park, first + "/approve", approval), queued)
        self.call(self.park, second + "/draft", {})
        self.call(self.park, second + "/approve", {**approval, "revision": 1}, 409)
        self.call(self.park, first + "/reply", {}, 409)
        self.call(self.park, first + "/draft", {**edited, "revision": 2}, 409)
        failed = {"attempt": 1, "outcome": "failed"}
        result = self.call(self.park, first + "/process", failed)
        self.assertEqual(self.call(self.park, first + "/process", failed), result)
        self.call(self.park, first + "/process", {"attempt": 2, "outcome": "accepted"})
        registered = self.call(self.park, first + "/reply", {})
        self.assertEqual(self.call(self.park, first + "/reply", {}), registered)
        self.assertEqual([line["unit_minor"] for line in registered["items"]], [120000, 4000])
        self.assertEqual(registered["docstatus"], 1)
        erp.initialize(self.database)
        result, waiting = self.call(self.park, mailbox)
        self.assertEqual((result["subject"], result["body"], result["revision"]), ("견적 요청", "변경한 본문", 2))
        self.assertEqual([attempt["outcome"] for attempt in result["attempts"]], ["failed", "accepted"])
        self.assertEqual(result["reply_quote"], registered["name"])
        self.assertEqual(waiting["state"], "draft")
        self.assert_consistent()

    def split_mail_snapshot(self, message):
        source = self.database.with_name("split.sqlite3")
        with closing(erp.connect(source)) as mail:
            mail.execute("ATTACH DATABASE ? AS purchase", (str(self.database),))
            mail.execute(f"PRAGMA application_id={mail_reintegration.MAIL_APPLICATION_ID}")
            mail.execute("""CREATE TABLE attachment AS SELECT * FROM purchase.attachment
                WHERE company_id=? AND id=?""", (message["company_id"], message["attachment_id"]))
            mail.execute("CREATE TABLE mail_document AS SELECT * FROM purchase.mail_document WHERE id=?",
                         (message["id"],))
            for table in ("mail_delivery", "mail_attempt"):
                mail.execute(f"CREATE TABLE {table} AS SELECT * FROM purchase.{table} WHERE message_id=?",
                             (message["id"],))
            mail.execute("""CREATE TABLE audit_event AS SELECT * FROM purchase.audit_event
                WHERE entity='mail_document' AND record_id=?""", (str(message["id"]),))
        return source

    def test_reintegrate_split_mail_preserves_history_and_is_repeatable(self):
        rfq = self.open_rfq(self.request)
        mailbox = "/rfqs/" + rfq["name"] + "/mail"
        entry = mailbox + "/V01"
        draft = self.call(self.park, entry + "/draft", {})
        source = self.split_mail_snapshot(draft)
        identity = (draft["company_id"], draft["id"], draft["recipient"])
        with closing(erp.connect(source)) as split:
            split.execute("UPDATE mail_document SET revision=2,body='Moved draft',state='queued'")
            split.execute("INSERT INTO mail_delivery VALUES (?,?,?,'split-approval','failed')", identity)
            split.execute("INSERT INTO mail_attempt VALUES (?,?,?,1,'failed','2026-12-07 00:00:00')", identity)
            split.execute("""INSERT INTO audit_event SELECT id+1,company_id,plant_code,actor,
                entity,record_id,'draft','queued','approved in mail service',happened_at
                FROM audit_event WHERE entity='mail_document'""")
        user = {"company_id": "C01", "plant_code": "IC", "login": "park"}
        with closing(erp.connect(self.database)) as db:
            erp.audit(db, user, "material_request", "MR-1042", "Approved", "Approved", "purchase event")
        mail_reintegration.merge(self.database, source)
        [moved] = self.call(self.park, mailbox)
        self.assertEqual((moved["id"], moved["revision"], moved["body"]), (draft["id"], 2, "Moved draft"))
        self.assertEqual((moved["approval_key"], moved["delivery_status"]), ("split-approval", "failed"))
        self.assertEqual(moved["attempts"][0]["happened_at"], "2026-12-07 00:00:00")
        self.call(self.park, entry + "/process", {"attempt": 2, "outcome": "accepted"})
        reply = self.call(self.park, entry + "/reply", {})
        mail_reintegration.merge(self.database, source)
        [updated] = self.call(self.park, mailbox)
        self.assertEqual(updated["reply_quote"], reply["name"])
        self.assertEqual([row["outcome"] for row in updated["attempts"]], ["failed", "accepted"])
        with closing(erp.connect(self.database)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM audit_event WHERE entity='mail_document'").fetchone()[0], 2)
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
        with closing(erp.connect(source)) as split:
            self.assertEqual(split.execute("SELECT COUNT(*) FROM mail_attempt").fetchone()[0], 1)

    def test_conflicting_mail_import_rolls_back(self):
        rfq = self.open_rfq(self.request)
        mailbox = "/rfqs/" + rfq["name"] + "/mail"
        draft = self.call(self.park, mailbox + "/V01/draft", {})
        source = self.split_mail_snapshot(draft)
        with closing(erp.connect(source)) as split:
            split.execute("INSERT INTO attachment VALUES ('C01','extra','x.txt','text/plain',X'01')")
            split.execute("UPDATE mail_document SET body='Conflicting edit'")
        with self.assertRaises(RuntimeError):
            mail_reintegration.merge(self.database, source)
        self.assertEqual(self.call(self.park, mailbox), [draft])
        with closing(erp.connect(self.database)) as db:
            self.assertIsNone(db.execute("SELECT 1 FROM attachment WHERE id='extra'").fetchone())
            self.assertIsNone(db.execute("SELECT 1 FROM sqlite_schema WHERE name='mail_reintegration'").fetchone())

    def test_initialize_restores_mail_tables_for_purchasing_only_database(self):
        with closing(erp.connect(self.database)) as db:
            for table in ("mail_attempt", "mail_delivery", "mail_document"):
                db.execute(f"DROP TABLE {table}")
        erp.initialize(self.database)
        rfq = self.open_rfq(self.request)
        message = self.call(self.park, "/rfqs/" + rfq["name"] + "/mail/V01/draft", {})
        self.assertEqual(message["state"], "draft")
