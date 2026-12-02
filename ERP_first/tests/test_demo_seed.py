from contextlib import closing
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import details
import server


class DemoSeedTests(TestCase):
    def test_valve_supplier_history_and_migration_preserve_existing_data(self):
        code = 'MAT-VALVE-DN30'
        with TemporaryDirectory() as folder:
            for upgrade in (False, True):
                with self.subTest(upgrade=upgrade):
                    path = Path(folder) / f'{upgrade}.sqlite3'
                    if upgrade:
                        with (patch('site_data.migrate_v8'), patch('venfit_work.migrate_sourcing'),
                              patch('server.migrate_intake')):
                            server.initialize(path)
                        with closing(server.db_connect(path)) as db, db:
                            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 7)
                            db.execute("UPDATE suppliers SET name='현장 업체명', email='field@example.test', contact='현장팀', terms='선결제' WHERE id='A'")
                            db.execute("UPDATE supplier_items SET price=110000 WHERE supplier='A' AND code=?", (code,))
                            db.execute("""UPDATE supplier_catalog SET name='현장 후보명', reason='지정 부품 사이트 · 제품 규격 일치'
                                          WHERE material=? AND id='EXT-GAON'""", (code,))
                            db.execute("UPDATE inventory SET stock=11 WHERE code=? AND warehouse='설비 자재창고'", (code,))
                            switch = details.order_documents(db, 'buyer', key=3)
                            stock = [tuple(row) for row in db.execute('SELECT * FROM inventory ORDER BY code,warehouse')]
                    server.initialize(path)
                    with closing(server.db_connect(path)) as db:
                        a = details.supplier_detail(db, 'A', material=code)
                        e = details.supplier_detail(db, 'E', material=code)
                        never = details.supplier_detail(db, 'A', material='MAT-VALVE-DN50')
                        for doc, expected in ((a, (1, 1, 1, 0, 100000)), (e, (2, 1, 2, 1, 102000)),
                                              (never, (0, 0, 0, 0, None))):
                            perf = doc['performance']
                            self.assertEqual(tuple(perf[key] for key in
                                ('orders', 'on_time', 'assessed', 'rejected', 'last_price')), expected)
                            self.assertEqual(perf['last_trade'], doc['orders'][0]['created'] if doc['orders'] else None)
                            self.assertEqual(len(doc['materials']), 1)
                        self.assertTrue(all(order['owner'] for order in a['orders'] + e['orders']))
                        self.assertEqual(set(a['metadata']), {'region', 'website', 'source_kind', 'source_label', 'observed_at'})
                        self.assertEqual(a['metadata']['source_label'], 'ERP 시연 데이터')
                        catalog = db.execute("SELECT name,metadata,reason FROM supplier_catalog WHERE material=? AND id='EXT-GAON'", (code,)).fetchone()
                        self.assertEqual(json.loads(catalog['metadata'])['sales_status'], '영업 중')
                        material = details.material_detail(db, code)
                        self.assertEqual([job['id'] for job in material['jobs']], ['WO-VALVE-DN30'])
                        self.assertEqual(len(material['receipts']), 4)
                        self.assertEqual(next(w['stock'] for w in material['warehouses'] if w['warehouse'] == '밸브 과거실적 창고'), 6)
                        self.assertEqual(a['materials'][0]['reference_price'], 110000 if upgrade else 100000)
                        if upgrade:
                            self.assertEqual((a['name'], a['email'], a['contact'], a['terms']),
                                             ('현장 업체명', 'field@example.test', '현장팀', '선결제'))
                            self.assertEqual(catalog['name'], '현장 후보명')
                            self.assertEqual(catalog['reason'], '지정 부품 사이트 · 제품 규격 일치')
                            self.assertEqual(details.order_documents(db, 'buyer', key=3), switch)
                            for sku, warehouse, quantity in stock:
                                self.assertEqual(db.execute('SELECT stock FROM inventory WHERE code=? AND warehouse=?',
                                                            (sku, warehouse)).fetchone()[0], quantity)
                        else:
                            self.assertEqual(db.execute("SELECT stock FROM inventory WHERE code=? AND warehouse='설비 자재창고'", (code,)).fetchone()[0], 0)
                        self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(), [])
                        counts = {table: db.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
                                  for table in ('orders', 'rfqs', 'receipts', 'inspections', 'stock_movements')}
                    server.initialize(path)
                    with closing(server.db_connect(path)) as db:
                        for table, count in counts.items():
                            self.assertEqual(db.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0], count)
