import json
import secrets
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
from urllib.request import HTTPCookieProcessor, Request, build_opener

from ERP_second import purchasing as erp
from ERP_second import mail_reintegration, server, venfit


class QuietHandler(server.Handler):
    def log_message(self, *args):
        pass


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
        self.integration = "/venfit/v1/purchase-requests"
        self.token = secrets.token_urlsafe(32)
        config = venfit.Config.from_env({"VENFIT_ERP_TOKEN": self.token, "VENFIT_ERP_ACCOUNT": "C01/IC/park"})
        http = self.start_http(QuietHandler, database=self.database, venfit_config=config)
        self.root = f"http://127.0.0.1:{http.server_port}/api"
        self.request = "/requests/MR-1042"
        self.kim = self.client("C01/IC/kim")
        self.park = self.client("C01/IC/park")
        self.choi = self.client("C01/IC/choi")
        self.today = date.today()
        self.valid_till = (self.today + timedelta(days=20)).isoformat()
        self.suppliers = {
            "suppliers": [{"vendor": "V01", "contact_code": "SALES"}, {"vendor": "V02", "contact_code": "SALES"}]
        }

    def client(self, account=None):
        opener = build_opener(HTTPCookieProcessor(CookieJar()))
        if account:
            self.call(opener, "/auth/login", {"account": account})
        return opener

    def call(self, client, path, data=None, expected=200, *, method=None, token=None):
        body = json.dumps(data).encode() if data is not None else None
        headers = {"Content-Type": "application/json"}
        if token is not None:
            headers["Authorization"] = "Bearer " + token
        request = Request(self.root + path, body, headers, method=method)
        try:
            response = client.open(request, timeout=10)
        except HTTPError as error:
            response = error
        with response:
            payload = json.load(response)
            self.assertEqual(response.status, expected, payload)
            return payload

    def request_data(self):
        return {
            "transaction_date": self.today.isoformat(), "schedule_date": self.valid_till,
            "reason": "설비 예방정비", "lines": [
                {"item_code": "VALVE", "qty_milli": 10000},
                {"item_code": "GASKET", "qty_milli": 20000},
            ],
        }

    def quote_data(self, vendor, attachment, price, gasket_price, lead_days, offered=10000):
        delivery = (self.today + timedelta(days=lead_days)).isoformat()
        return {"vendor": vendor, "external_number": f"EXT-{vendor}", "valid_till": self.valid_till,
                "attachment_id": attachment, "lines": [
                    {"rfq_idx": 1, "offered_milli": offered, "unit_minor": price,
                     "tax_bp": 1000, "delivery_on": delivery},
                    {"rfq_idx": 2, "offered_milli": 20000, "unit_minor": gasket_price,
                     "tax_bp": 1000, "delivery_on": delivery},
                ]}

    def open_rfq(self, request):
        self.call(self.park, request + "/review", {})
        self.call(self.choi, request + "/approve", {})
        return self.call(self.park, request + "/rfqs", self.suppliers, 201)

    def test_request_registration_scope_and_rollback(self):
        self.call(self.client(), "/requests", expected=401)
        before = self.call(self.kim, "/requests")
        data = self.request_data()
        data["lines"][1]["item_code"] = "PRIVATE"
        self.call(self.kim, "/requests", data, 400)
        self.assertEqual(self.call(self.kim, "/requests"), before)
        data["lines"][1]["item_code"] = "GASKET"
        data.update(company_id="C02", plant_code="CJ", owner="lee")
        created = self.call(self.kim, "/requests", data, 201)
        key = "/requests/" + created["name"]
        self.assertEqual((created["company_id"], created["plant_code"], created["owner"]), ("C01", "IC", "kim"))
        self.assertEqual([line["remaining_milli"] for line in created["lines"]], [10000, 20000])
        self.assertEqual(self.call(self.park, key), created)
        for account in ("C01/IC/lee", "C01/CJ/han", "C02/IC/yoon"):
            with self.subTest(account=account):
                outsider = self.client(account)
                visible = self.call(outsider, "/requests")
                self.assertNotIn(created["name"], {row["name"] for row in visible})
                company, plant, owner = account.split("/")
                for row in visible:
                    self.assertEqual((row["company_id"], row["plant_code"], row["owner"]), (company, plant, owner))
                self.call(outsider, key, expected=404)
                self.call(outsider, key + "/review", {}, 404)
        self.call(self.kim, "/auth/logout", {})
        self.call(self.kim, key, expected=401)

    def test_demo_worklist_and_partial_order_fixture(self):
        rows = [row for row in self.call(self.park, "/requests") if row["name"].startswith("MR-DEMO-")]
        self.assertEqual(len(rows), 6)
        self.assertEqual({row["status"] for row in rows}, {"submitted", "reviewed", "approved", "cancelled"})
        request = self.call(self.park, "/requests/MR-DEMO-006")
        self.assertEqual([line["remaining_milli"] for line in request["lines"]], [8000, 24000])
        quotes = self.call(self.park, "/rfqs/RFQ-DEMO-006/quotes")
        self.assertEqual({quote["vendor"] for quote in quotes}, {"V01", "V02"})
        orders = self.call(self.park, "/requests/MR-DEMO-006/orders")
        self.assertEqual(orders[0]["lines"][0]["gross_minor"], 1056000)

    def test_document_catalog_scope_and_linked_samples(self):
        worklist = self.call(self.park, "/requests")
        self.assertEqual(sum(row["name"].startswith("MR-SAMPLE-") for row in worklist), 20)
        catalogs = {}
        for category, prefix in (("rfqs","RFQ"),("quotes","SQ"),("orders","PO")):
            with self.subTest(category=category):
                path = "/documents/" + category
                self.call(self.client(), path, expected=401)
                rows = self.call(self.park, path)
                catalogs[category] = {row["name"]: row for row in rows if row["name"].startswith(prefix+"-SAMPLE-")}
                self.assertEqual(len(catalogs[category]), 20)
                self.assertEqual(self.call(self.client("C01/CJ/han"), path), [])
                self.assertEqual(self.call(self.client("C02/IC/yoon"), path), [])
                visible_keys = {row["name"] for row in self.call(self.kim, "/requests")}
                self.assertTrue(all(row["request_name"] in visible_keys for row in self.call(self.kim, path)))
        self.call(self.park, "/documents/invalid", expected=404)
        for order in catalogs["orders"].values():
            quote = catalogs["quotes"][order["quote"]]
            rfq = catalogs["rfqs"][order["rfq"]]
            self.assertEqual((quote["rfq"],quote["request_name"]), (rfq["name"],rfq["request_name"]))
            self.assertEqual(order["request_name"], rfq["request_name"])
            self.assertGreater(order["total_minor"], 0)
        with closing(erp.connect(self.database)) as db:
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertFalse(db.execute("""SELECT 1 FROM order_usage u JOIN material_request_item l
                ON (l.company_id,l.parent,l.idx)=(u.company_id,u.request_key,u.request_idx)
                WHERE u.ordered_milli > l.qty_milli""").fetchall())

    def test_venfit_auth_scope_paging_and_projection(self):
        anonymous = self.client()
        self.call(self.park, self.integration, expected=401)
        self.call(anonymous, self.integration, token="x" * 32, expected=401)
        self.call(anonymous, "/requests", token=self.token, expected=401)
        self.call(anonymous, self.integration, token=self.token, method="POST", expected=405)
        for query in ("?limit=101", "?offset=-1", "?limit=1&limit=2", "?requestId=", "?companyId=C02"):
            with self.subTest(query=query):
                self.call(anonymous, self.integration + query, token=self.token, expected=400)

        with closing(erp.connect(self.database)) as db, erp.transaction(db):
            db.executemany("INSERT INTO material_request VALUES (?,?,?,?,?,?,?,?)", [
                ("C01", "MR-CJ", "CJ", "han", "2026-12-04", "2026-12-14", "다른 사업장", "submitted"),
                ("C02", "MR-C02", "IC", "yoon", "2026-12-04", "2026-12-14", "다른 법인", "submitted"),
            ])
        for key in ("MR-CJ", "MR-C02", "missing"):
            self.call(anonymous, self.integration + "?requestId=" + key, token=self.token, expected=404)

        unpaged = self.call(anonymous, self.integration, token=self.token)
        self.assertEqual((unpaged["companyId"], unpaged["plantId"]), ("C01", "IC"))
        self.assertEqual({row["requestId"] for row in unpaged["requests"]},
                         {row["name"] for row in self.call(self.park, "/requests")})
        self.assertIsNone(unpaged["nextOffset"])
        first = self.call(anonymous, self.integration + "?limit=1", token=self.token)
        second = self.call(anonymous, self.integration + "?limit=1&offset=1", token=self.token)
        self.assertEqual(first["nextOffset"], 1)
        self.assertEqual(second["requests"], unpaged["requests"][1:2])
        self.assertEqual(first["requests"], unpaged["requests"][:1])
        detail = self.call(anonymous, self.integration + "?requestId=MR-DEMO-006", token=self.token)
        self.assertEqual(detail["request"]["externalKey"], "narugyeol-local/C01/IC/MR-DEMO-006")
        self.assertEqual([line["remainingQtyMilli"] for line in detail["lines"]], [8000, 24000])
        self.assertEqual(detail["orders"][0]["totalMinor"], 1056000)
        self.assertEqual(detail["rfqs"][0]["supplierCodes"], ["V01", "V02"])

    def test_venfit_is_disabled_without_configuration(self):
        http = self.start_http(QuietHandler, database=self.database)
        self.root = f"http://127.0.0.1:{http.server_port}/api"
        self.call(self.client(), self.integration, token=self.token, expected=404)

    def test_approval_order_roles_and_replays(self):
        self.call(self.kim, self.request + "/review", {}, 403)
        self.call(self.choi, self.request + "/approve", {}, 409)
        self.call(self.park, self.request + "/rfqs", self.suppliers, 409)
        checked = self.call(self.park, self.request + "/review", {})
        self.assertEqual(checked["status"], "reviewed")
        self.assertEqual(checked, self.call(self.park, self.request + "/review", {}))
        self.call(self.park, self.request + "/approve", {}, 403)
        approved = self.call(self.choi, self.request + "/approve", {})
        self.assertEqual(approved["status"], "approved")
        self.assertEqual(approved, self.call(self.choi, self.request + "/approve", {}))
        with closing(erp.connect(self.database)) as db:
            result = db.execute("SELECT after_state FROM audit_event WHERE record_id=? ORDER BY id", ("MR-1042",))
            self.assertEqual([row[0] for row in result], ["reviewed", "approved"])
        wrong_vendor = {"suppliers": [self.suppliers["suppliers"][0], {"vendor": "V99", "contact_code": "SALES"}]}
        self.call(self.park, self.request + "/rfqs", wrong_vendor, 400)
        self.assertEqual(self.call(self.park, self.request + "/rfqs"), [])

    def test_seed_quote_to_partial_order_and_idempotent_handoff(self):
        erp.initialize(self.database)
        rfq = self.open_rfq(self.request)
        self.assertEqual([line["request_idx"] for line in rfq["lines"]], [1, 2])
        self.assertEqual([row["vendor"] for row in rfq["suppliers"]], ["V01", "V02"])
        quotes_path = "/rfqs/" + rfq["name"] + "/quotes"
        vendor1 = self.quote_data("V01", "V01-OFFER", 120000, 4000, 5)
        vendor2 = self.quote_data("V02", "V02-OFFER", 125000, 3700, 3)
        del vendor2["attachment_id"]
        vendor2["attachment"] = {"filename": "quote.txt", "mime_type": "text/plain", "content_base64": "YTI="}
        offer1 = self.call(self.park, quotes_path, vendor1, 201)
        offer2 = self.call(self.park, quotes_path, vendor2, 201)
        self.call(self.park, quotes_path, vendor1, 409)
        self.assertEqual(self.call(self.park, quotes_path), [offer1, offer2])
        self.assertEqual([offer["lines"][0]["unit_minor"] for offer in (offer1, offer2)], [120000, 125000])
        self.call(self.client("C01/CJ/han"), quotes_path, expected=404)
        other_request = self.call(self.kim, "/requests", self.request_data(), 201)
        other_path = "/requests/" + other_request["name"]
        self.open_rfq(other_path)
        handoffs = self.request + "/handoffs"
        orders = self.request + "/orders"
        payload = {"approval_key": "handoff-1", "offers": [offer1["name"], offer2["name"]],
                   "selection_reason": "V01 단가, V02 대안 납기"}
        self.call(self.park, other_path + "/handoffs", payload, 400)
        receipt = self.call(self.park, handoffs, payload)
        self.assertEqual(receipt, self.call(self.park, handoffs, payload))
        self.call(self.park, handoffs, {**payload, "offers": payload["offers"][::-1]}, 409)
        self.call(self.park, handoffs, {**payload, "selection_reason": "다른 사유"}, 409)
        self.assertEqual(self.call(self.park, handoffs), [receipt])
        self.assertEqual(self.call(self.park, orders), [])
        venfit_path = self.integration + "?requestId=MR-1042"
        before_order = self.call(self.client(), venfit_path, token=self.token)
        self.assertEqual(before_order["orders"], [])
        self.assertEqual(before_order["handoffs"][0]["recommendedQuoteIds"], payload["offers"])

        order = {"quote": offer1["name"], "lines": [{"quote_idx": 1, "qty_milli": 6000}]}
        self.call(self.park, other_path + "/orders", order, 409)
        self.call(self.choi, orders, order, 403)
        bad = {**order, "lines": [order["lines"][0], {"quote_idx": 2, "qty_milli": 21000}]}
        self.call(self.park, orders, bad, 409)
        self.assertEqual(self.call(self.park, orders), [])
        created = self.call(self.park, orders, order, 201)
        line = created["lines"][0]
        self.assertEqual((line["quote_idx"], line["request_name"], line["request_idx"]), (1, "MR-1042", 1))
        self.assertEqual((line["net_minor"], line["tax_minor"], line["gross_minor"]), (720000, 72000, 792000))
        self.call(self.park, orders, order, 409)
        request = self.call(self.kim, self.request)
        self.assertEqual([line["remaining_milli"] for line in request["lines"]], [4000, 20000])
        self.assertEqual(self.call(self.park, orders), [created])
        after_order = self.call(self.client(), venfit_path, token=self.token)
        self.assertEqual([row["remainingQtyMilli"] for row in after_order["lines"]], [4000, 20000])
        self.assertEqual(after_order["orders"][0]["totalMinor"], 792000)
        order_line = after_order["orders"][0]["lines"][0]
        quote_line = after_order["rfqs"][0]["quotes"][0]["lines"][0]
        self.assertEqual(order_line["quoteLineId"], quote_line["quoteLineId"])
        self.assertEqual((order_line["requestId"], order_line["requestLineId"]), ("MR-1042", 1))
        erp.initialize(self.database)
        with closing(erp.connect(self.database)) as db:
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(db.execute("SELECT COUNT(*) FROM audit_event WHERE entity='quote_handoff'").fetchone()[0], 1)
        self.assertEqual(self.call(self.park, orders), [created])

    def test_new_request_mock_mail_to_venfit_partial_order(self):
        created = self.call(self.kim, "/requests", self.request_data(), 201)
        request_path = "/requests/" + created["name"]
        read_path = self.integration + "?requestId=" + created["name"]
        rfq = self.open_rfq(request_path)
        mailbox = "/rfqs/" + rfq["name"] + "/mail"
        quote_ids = []
        for vendor in ("V01", "V02"):
            delivery = mailbox + "/" + vendor
            draft = self.call(self.park, delivery + "/draft", {})
            edited = self.call(self.park, delivery + "/draft", {
                "revision": draft["revision"], "subject": f"{vendor} DN30 견적 요청", "body": "단가와 납기를 보내 주세요.",
            })
            self.call(self.park, delivery + "/approve", {
                "revision": edited["revision"], "approval_key": f"send-{vendor}",
            })
            self.call(self.park, delivery + "/process", {"attempt": 1, "outcome": "accepted"})
            quote_ids.append(self.call(self.park, delivery + "/reply", {})["name"])

        self.call(self.park, request_path + "/handoffs", {
            "approval_key": "mock-demo-handoff", "offers": quote_ids, "selection_reason": "단가와 납기 비교",
        })
        client = self.client()
        transferred = self.call(client, read_path, token=self.token)
        self.assertEqual(transferred["orders"], [])
        self.assertEqual(transferred["handoffs"][0]["recommendedQuoteIds"], quote_ids)
        self.assertEqual([row["replyQuoteId"] for row in transferred["rfqs"][0]["mail"]], quote_ids)

        self.call(self.park, request_path + "/orders", {
            "quote": quote_ids[0], "lines": [{"quote_idx": 1, "qty_milli": 6000}],
        }, 201)
        result = self.call(client, read_path, token=self.token)
        self.assertEqual([row["remainingQtyMilli"] for row in result["lines"]], [4000, 20000])
        self.assertEqual(result["orders"][0]["totalMinor"], 792000)

    def test_concurrent_orders_cannot_exceed_remaining_request(self):
        rfq = self.open_rfq(self.request)
        quote = self.call(self.park, "/rfqs/" + rfq["name"] + "/quotes",
                          self.quote_data("V01", "V01-OFFER", 120000, 4000, 5), 201)
        payload = {"quote": quote["name"], "lines": [{"quote_idx": 1, "qty_milli": 6000}]}
        clients = [self.park, self.client("C01/IC/park")]

        def submit(client):
            req = Request(self.root + self.request + "/orders", json.dumps(payload).encode(),
                          {"Content-Type": "application/json"})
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
        expired_offer["valid_till"] = (self.today - timedelta(days=1)).isoformat()
        active = self.call(self.park, quotes, short_offer, 201)
        expired = self.call(self.park, quotes, expired_offer, 201)
        orders = self.request + "/orders"
        self.call(self.park, orders, {"quote": expired["name"], "lines": [{"quote_idx": 1, "qty_milli": 1000}]}, 409)
        self.call(self.park, orders, {"quote": active["name"], "lines": [{"quote_idx": 1, "qty_milli": 3000}]}, 201)
        self.call(self.park, orders, {"quote": active["name"], "lines": [{"quote_idx": 1, "qty_milli": 3000}]}, 409)

    def test_setup_refuses_other_database(self):
        existing = self.database.parent / "existing.sqlite3"
        with closing(sqlite3.connect(existing)) as db:
            db.execute("CREATE TABLE existing (id INTEGER PRIMARY KEY)")
        with self.assertRaises(RuntimeError):
            erp.initialize(existing)
        with closing(sqlite3.connect(existing)) as db:
            self.assertEqual(db.execute("SELECT name FROM sqlite_schema").fetchall(), [("existing",)])


    def test_rfq_mail_revision_queue_retry_and_mock_reply(self):
        rfq = self.open_rfq(self.request)
        mailbox = "/rfqs/" + rfq["name"] + "/mail"
        first, second = mailbox + "/V01", mailbox + "/V02"
        self.call(self.choi, mailbox, expected=403)
        self.call(self.client("C01/CJ/han"), mailbox, expected=404)
        draft = self.call(self.park, first + "/draft", {})
        self.assertEqual(self.call(self.park, first + "/draft", {}), draft)
        self.assertIn("10 EA", draft["body"])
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
        self.assertEqual([line["unit_minor"] for line in registered["lines"]], [120000, 4000])
        erp.initialize(self.database)
        result, waiting = self.call(self.park, mailbox)
        self.assertEqual((result["subject"], result["body"], result["revision"]), ("견적 요청", "변경한 본문", 2))
        self.assertEqual([attempt["outcome"] for attempt in result["attempts"]], ["failed", "accepted"])
        self.assertEqual(result["reply_quote"], registered["name"])
        self.assertEqual(waiting["state"], "draft")
        view = self.call(self.client(), self.integration + "?requestId=MR-1042", token=self.token)
        self.assertEqual(view["rfqs"][0]["mail"], [
            {"supplierCode": "V01", "status": "accepted", "replyQuoteId": registered["name"]},
            {"supplierCode": "V02", "status": "draft", "replyQuoteId": None},
        ])
        with closing(erp.connect(self.database)) as db:
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])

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
            erp.audit(db, user, "material_request", "MR-1042", "approved", "approved", "purchase event")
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

    def test_ea_requires_whole_units_and_metres_allow_fractional_quantities(self):
        with closing(erp.connect(self.database)) as db:
            db.execute("INSERT INTO item VALUES ('C01','CABLE','케이블','시연','M')")
        payload = self.request_data()
        payload["lines"] = [
            {"item_code": "VALVE", "qty_milli": 1500},
            {"item_code": "CABLE", "qty_milli": 2250},
        ]
        result = self.call(self.kim, "/requests", payload, 400)
        self.assertIn("정수", result["error"])
        payload["lines"][0]["qty_milli"] = 2000
        raised = self.call(self.kim, "/requests", payload, 201)
        request = "/requests/" + raised["name"]
        rfq = self.open_rfq(request)
        quote_path = "/rfqs/" + rfq["name"] + "/quotes"
        terms = self.quote_data("V01", "V01-OFFER", 120000, 4000, 5, offered=1500)
        terms["lines"][1]["offered_milli"] = 2250
        self.assertIn("정수", self.call(self.park, quote_path, terms, 400)["error"])
        self.assertEqual(self.call(self.park, quote_path), [])
        terms["lines"][0]["offered_milli"] = 2000
        quote = self.call(self.park, quote_path, terms, 201)
        order_path = request + "/orders"
        order = {"quote": quote["name"], "lines": [
            {"quote_idx": 1, "qty_milli": 1500}, {"quote_idx": 2, "qty_milli": 1250},
        ]}
        self.assertIn("정수", self.call(self.park, order_path, order, 400)["error"])
        self.assertEqual(self.call(self.park, order_path), [])
        order["lines"][0]["qty_milli"] = 1000
        posted = self.call(self.park, order_path, order, 201)
        self.assertEqual([line["qty_milli"] for line in posted["lines"]], [1000, 1250])
        remaining = self.call(self.kim, request)["lines"]
        self.assertEqual([line["remaining_milli"] for line in remaining], [1000, 1000])


    def test_request_crud_is_scoped_to_the_owner_and_submitted_state(self):
        created = self.call(self.kim, "/requests", self.request_data(), 201)
        path = "/requests/" + created["name"]
        edit = {**self.request_data(), "version": created["version"], "reason": "납기와 수량 조정"}
        edit["lines"][0]["qty_milli"] = 9000
        self.call(self.park, path, edit, 403, method="PATCH")
        self.call(self.park, path, expected=403, method="DELETE")
        colleague = self.client("C01/IC/lee")
        self.call(colleague, path, edit, 404, method="PATCH")
        self.call(colleague, path, expected=404, method="DELETE")

        invalid = {**edit, "lines": [edit["lines"][0], {"item_code": "PRIVATE", "qty_milli": 1000}]}
        self.call(self.kim, path, invalid, 400, method="PATCH")
        self.assertEqual(self.call(self.kim, path), created)
        updated = self.call(self.kim, path, edit, method="PATCH")
        self.assertEqual(updated["reason"], "납기와 수량 조정")
        self.assertEqual(updated["lines"][0]["qty_milli"], 9000)
        self.assertGreater(updated["version"], created["version"])
        self.call(self.kim, path, edit, 409, method="PATCH")

        cancelled = self.call(self.kim, path, method="DELETE")
        self.assertEqual(cancelled["status"], "cancelled")
        self.assertEqual(self.call(self.kim, path, method="DELETE"), cancelled)
        self.assertEqual(self.call(self.kim, path)["lines"], updated["lines"])
        self.call(self.park, path + "/review", {}, 409)
        self.call(self.kim, path, {**edit, "version": cancelled["version"]}, 409, method="PATCH")
        self.call(self.park, self.request + "/review", {})
        self.call(self.kim, self.request, edit, 409, method="PATCH")
        self.call(self.kim, self.request, expected=409, method="DELETE")
        with closing(erp.connect(self.database)) as db:
            events = db.execute("SELECT reason FROM audit_event WHERE record_id=? ORDER BY id", (created["name"],))
            self.assertEqual([row[0] for row in events], ["registered", "edited", "cancel"])
