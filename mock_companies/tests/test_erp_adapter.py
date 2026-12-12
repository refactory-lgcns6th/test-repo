"""Purchase-history contracts for the demo gateways and external ERP metadata."""

import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

from erp_adapter import (AdapterError, PurchaseHistoryAdapter, mock_route,
                         odata_entities, odata_route, openapi_reads, openapi_route)
from tests.support import start


FIELDS = {
    "order_id": "PurchaseOrder", "supplier_id": "Supplier", "item_code": "Material",
    "ordered_at": "OrderDate", "quantity_milli": "OrderQuantity",
    "unit_price_minor": "NetPrice", "currency": "Currency",
}
METADATA = """
<edmx:Edmx xmlns:edmx="http://docs.oasis-open.org/odata/ns/edmx">
 <edmx:DataServices><Schema Namespace="Demo" xmlns="http://docs.oasis-open.org/odata/ns/edm">
  <EntityType Name="Item">
    <Property Name="PurchaseOrder"/><Property Name="Supplier"/><Property Name="Material"/>
    <Property Name="OrderDate"/><Property Name="OrderQuantity"/><Property Name="NetPrice"/>
    <Property Name="Currency"/>
  </EntityType>
  <EntityContainer Name="Service"><EntitySet Name="PurchaseItems" EntityType="Demo.Item"/></EntityContainer>
 </Schema></edmx:DataServices>
</edmx:Edmx>
"""
SPEC = {"paths": {
    "/sites/{site}/history": {"get": {"operationId": "purchaseHistory", "summary": "Purchase history"}},
    "/orders": {"post": {"operationId": "createPurchaseOrder"}},
}}
ROW = {"PurchaseOrder": "450001", "Supplier": "V100", "Material": "A'1",
       "OrderDate": "2026-12-01", "OrderQuantity": "1.250", "NetPrice": "27.50", "Currency": "USD"}


class AdapterTests(unittest.TestCase):
    def test_same_call_against_vdf_and_dodam_gateways(self):
        env = start()
        vdf = PurchaseHistoryAdapter(env["vdf"], mock_route("vdf"),
                                     {"X-Api-Key": "vdf-demo-key", "X-Erp-User": "C01/IC/park"})
        dodam = PurchaseHistoryAdapter(env["dodam"], mock_route("dodam", "IC"),
                                       {"Authorization": "Bearer dodam-demo-token", "X-Emp-No": "E2001"})
        vdf_rows = vdf.purchase_history("MAT-100142")
        self.assertTrue(any(row.supplier_id == "V12" and row.quantity_milli == 6000
                            and row.promised_on == "2026-11-25" and row.last_received_at is None
                            for row in vdf_rows))
        (dodam_row,) = dodam.purchase_history("BOX-A4")
        self.assertEqual((dodam_row.order_id, dodam_row.quantity_milli, dodam_row.promised_on,
                          dodam_row.last_received_at), ("PO20261117001", 15000, None, "2026-11-21 09:00:00"))

    def test_openapi_candidates_and_explicit_mapping(self):
        self.assertEqual(openapi_reads(SPEC, "purchase"), [("/sites/{site}/history", "purchaseHistory")])
        with self.assertRaises(AdapterError):
            openapi_route(SPEC, "createPurchaseOrder", FIELDS)
        with self.assertRaises(AdapterError):
            openapi_route(SPEC, "purchaseHistory", FIELDS)
        route = openapi_route(SPEC, "purchaseHistory", FIELDS, path_params={"site": "IC"},
                              item_filter="sku", quantity_scale=1000, price_scale=100, rows_key="rows")
        adapter = PurchaseHistoryAdapter("https://erp.example/api", route)
        with patch("erp_adapter._http_json", return_value={"rows": [ROW]}) as get:
            (line,) = adapter.purchase_history("A'1")
        self.assertEqual(urlsplit(get.call_args.args[0]).path, "/api/sites/IC/history")
        self.assertEqual(parse_qs(urlsplit(get.call_args.args[0]).query), {"sku": ["A'1"]})
        self.assertEqual((line.quantity_milli, line.unit_price_minor), (1250, 2750))

    def test_odata_metadata_filter_projection_and_pagination(self):
        self.assertEqual(odata_entities(METADATA)["PurchaseItems"], frozenset(FIELDS.values()))
        with self.assertRaises(AdapterError):
            odata_route(METADATA, "PurchaseItems", FIELDS | {"currency": "Absent"},
                        item_filter="Material", quantity_scale=1000, price_scale=100)
        route = odata_route(METADATA, "PurchaseItems", FIELDS, item_filter="Material",
                            quantity_scale=1000, price_scale=100)
        adapter = PurchaseHistoryAdapter("https://erp.example/odata", route)
        with patch("erp_adapter._http_json", side_effect=[
            {"value": [ROW], "@odata.nextLink": "?%24skiptoken=next"},
            {"value": [ROW | {"PurchaseOrder": "450002"}]},
        ]) as get:
            rows = adapter.purchase_history("A'1")
        self.assertEqual([row.order_id for row in rows], ["450001", "450002"])
        first, second = [parse_qs(urlsplit(call.args[0]).query) for call in get.call_args_list]
        self.assertEqual(first["$filter"], ["Material eq 'A''1'"])
        self.assertEqual(set(first["$select"][0].split(",")), set(FIELDS.values()))
        self.assertEqual(second, first | {"$skiptoken": ["next"]})

    def test_odata_does_not_follow_unapproved_link(self):
        route = odata_route(METADATA, "PurchaseItems", FIELDS, item_filter="Material",
                            quantity_scale=1000, price_scale=100)
        adapter = PurchaseHistoryAdapter("https://erp.example/odata", route)
        for link in ("https://different.example/odata/PurchaseItems", "?%24filter=changed", "/odata/Other"):
            with self.subTest(link=link):
                with patch("erp_adapter._http_json", return_value={"value": [], "@odata.nextLink": link}) as get:
                    with self.assertRaises(AdapterError):
                        adapter.purchase_history("A'1")
                    get.assert_called_once()

    def test_missing_or_mismatched_fields_fail_without_partial_data(self):
        route = openapi_route(SPEC, "purchaseHistory", FIELDS, path_params={"site": "IC"},
                              quantity_scale=1000, price_scale=100)
        adapter = PurchaseHistoryAdapter("https://erp.example", route)
        rows = [ROW | {"Supplier": None}, ROW | {"Material": "wrong"}, ROW | {"NetPrice": "0.001"}]
        for invalid in rows:
            with patch("erp_adapter._http_json", return_value=[ROW, invalid]):
                with self.assertRaises(AdapterError):
                    adapter.purchase_history("A'1")

    def test_http_does_not_follow_redirect(self):
        paths = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                paths.append(self.path)
                self.send_response(302 if len(paths) == 1 else 200)
                self.send_header("Location", "/elsewhere")
                self.end_headers()
                self.wfile.write(json.dumps([]).encode())

        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                adapter = PurchaseHistoryAdapter(f"http://127.0.0.1:{server.server_port}", mock_route("vdf"))
                with self.assertRaises(AdapterError):
                    adapter.purchase_history("MAT-100142")
                self.assertEqual(paths, ["/purchase/purchase-history?item=MAT-100142"])
            finally:
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    unittest.main()
