from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

import details
import server
import test_erp


class DemoSourcingTests(test_erp.ERPServerCase):

    def test_manual_rfq_can_choose_registered_vendor_when_item_has_no_suppliers(self):
        draft = {'quantity': 1, 'date': '2026-12-10', 'reason': 'MCP 재고 보충'}
        self.login('operator')
        pr = self.call('/api/requests', 201, {'job': 'WO-26021', **draft})
        route = '/api/requests/' + pr['id']
        self.login('buyer')
        vendor = self.call('/api/suppliers', 201, {'name': '현장 거래처', 'email': 'factory@example.test'})
        self.call(route + '/review', data={})
        sourcing = self.call(route + '/sourcing')
        self.assertEqual((sourcing['existing_suppliers'], sourcing['candidates'], sourcing['new_checked_at']), ([], [], None))
        def send(channel, supplier, status):
            return self.call(route + channel, status, {'key': str(uuid4()), 'action': 'send_rfq',
                             'details': {'suppliers': [supplier], 'request': draft}})
        send('/approvals', vendor['id'], 409)
        send('/manual', 'EXT-GAON', 409)
        rfq = send('/manual', vendor['id'], 200)['data']['id']
        self.assertEqual(self.call('/api/rfqs/' + rfq)['recipients'][0]['email'], vendor['email'])
        self.assertIsNone(self.call(route + '/sourcing')['new_checked_at'])

    def test_new_supplier_search_runs_only_on_button_and_preserves_rfq(self):
        draft = {'quantity': 2, 'date': '2026-12-10', 'reason': '밸브 교체'}
        self.login('operator')
        pr = self.call('/api/requests', 201, {'job': 'WO-VALVE-DN30', **draft})
        route = '/api/requests/' + pr['id']
        sourcing = route + '/sourcing'
        self.assertIsNone(pr['sourcing']['new_checked_at'])
        self.call(sourcing, 403, {})
        self.login('buyer')
        for _ in range(2):
            before = self.call(sourcing)
            self.assertEqual((before['existing_count'], before['new_checked_at'], before['candidates']), (2, None, []))
        vendors = {vendor['id']: vendor for vendor in before['existing_suppliers']}
        self.assertEqual(vendors['A']['performance']['last_price'], 100000)
        self.assertEqual(vendors['E']['performance']['rejected'], 1)

        self.call(route + '/review', data={})
        def send(suppliers, status):
            return self.call(route + '/approvals', status, {'action': 'send_rfq', 'key': str(uuid4()),
                             'details': {'suppliers': suppliers, 'request': draft}})
        send(['EXT-GAON'], 409)
        send(['I'], 409)
        with closing(sqlite3.connect(self.database)) as db, db:
            for candidate, metadata in [('EXT-MAPPED', '{"sales_status":"영업 중","erp_supplier_id":"A"}'),
                                        ('EXT-CLOSED', '{"sales_status":"휴업"}')]:
                db.execute('''INSERT INTO supplier_catalog
                    (id, material, name, email, business, reason, price, days, metadata)
                    VALUES (?, 'MAT-VALVE-DN30', '검증 업체', 'test@example.test', '-', '-', 1, 1, ?)''',
                           (candidate, metadata))
        for _ in range(2):
            result = self.call(sourcing, data={})
            self.assertIsNotNone(result['new_checked_at'])
            self.assertEqual([row['id'] for row in result['candidates']], ['EXT-GAON', 'EXT-HANBIT'])
            self.assertTrue(all(row['metadata']['source_label'] for row in result['candidates']))
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("UPDATE supplier_catalog SET name='변경된 카탈로그' WHERE id='EXT-GAON'")
            db.execute("""CREATE TRIGGER failed_candidate BEFORE INSERT ON sourcing_candidates
                          BEGIN SELECT RAISE(ABORT, 'test write failure'); END""")
        self.call(sourcing, 503, {})
        self.assertEqual(self.call(sourcing), result)
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute('DROP TRIGGER failed_candidate')
        self.assertEqual(self.call(sourcing, data={})['candidates'][0]['name'], '변경된 카탈로그')
        send(['A', 'EXT-GAON'], 200)
        self.call(sourcing, 409, {})
        self.assertEqual(self.call(sourcing)['candidates'][0]['name'], '변경된 카탈로그')

        self.login('operator')
        empty_pr = self.call('/api/requests', 201, {'job': 'WO-26021', **draft})
        self.login('buyer')
        empty_route = '/api/requests/' + empty_pr['id'] + '/sourcing'
        self.assertIsNone(self.call(empty_route)['new_checked_at'])
        empty = self.call(empty_route, data={})
        self.assertEqual((empty['existing_suppliers'], empty['candidates']), ([], []))
        self.assertIsNotNone(empty['new_checked_at'])


class LegacySourcingTests(TestCase):
    def test_old_search_timestamp_and_saved_candidate_survive_upgrade(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'old.sqlite3'
            with patch('venfit_work.migrate_sourcing'), patch('server.migrate_intake'):
                server.initialize(path)
            checked = '2026-11-25 10:00:00'
            with closing(server.db_connect(path)) as db, db:
                db.execute('INSERT INTO sourcing_runs (request,existing_count,checked) VALUES (1,0,?)', (checked,))
                db.execute("""INSERT INTO sourcing_candidates (request,id,name,email,business,reason,price,days)
                    VALUES (1,'EXT-OLD','과거 후보','old@example.test','-','이전 조회 기록',80000,4)""")
            server.initialize(path)
            server.initialize(path)
            with closing(server.db_connect(path)) as db:
                old = details.sourcing_result(db, 1)
                untouched = details.sourcing_result(db, 2)
                self.assertEqual((old['new_checked_at'], old['candidates'][0]['name']), (checked, '과거 후보'))
                self.assertEqual((untouched['new_checked_at'], untouched['candidates']), (None, []))
