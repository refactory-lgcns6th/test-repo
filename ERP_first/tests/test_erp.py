import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, timedelta
from functools import partial
from http.cookiejar import CookieJar
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase, skipUnless
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener
from uuid import uuid4

from server import Handler, ThreadingHTTPServer, initialize


def sample_quote_pdf():
    content = b'BT /F1 12 Tf 50 750 Td (Unit price: 95,000) Tj 0 -25 Td (Lead time: 3 days) Tj ET'
    objects = [b'<< /Type /Catalog /Pages 2 0 R >>', b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
        b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
        b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
        f'<< /Length {len(content)} >>\nstream\n'.encode() + content + b'\nendstream']
    document = bytearray(b'%PDF-1.4\n')
    offsets = []
    for number, obj in enumerate(objects, 1):
        offsets.append(len(document))
        document.extend(f'{number} 0 obj\n'.encode() + obj + b'\nendobj\n')
    index = len(document)
    document.extend(f'xref\n0 6\n0000000000 65535 f \n'.encode())
    document.extend(''.join(f'{offset:010d} 00000 n \n' for offset in offsets).encode())
    document.extend(f'trailer\n<< /Root 1 0 R /Size 6 >>\nstartxref\n{index}\n%%EOF\n'.encode())
    return bytes(document)


class ERPServerCase(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.database = Path(folder.name) / 'demo.sqlite3'
        initialize(self.database)
        server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Handler, database=self.database))
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.root = f'http://127.0.0.1:{server.server_port}'
        self.cookies = CookieJar()
        self.browser = build_opener(HTTPCookieProcessor(self.cookies))

    def call(self, route, expected=200, data=None, method=None, window=None):
        headers = {'Content-Type': 'application/json'}
        if window is not None:
            headers['X-ERP-Window'] = window
        request = Request(self.root + route, json.dumps(data).encode() if data is not None else None,
                          headers, method=method)
        try:
            response = self.browser.open(request, timeout=5)
        except HTTPError as error:
            response = error
        with response:
            self.assertEqual(response.code, expected, response.read().decode() if response.code != expected else '')
            return json.load(response)

    def login(self, role):
        return self.call('/api/auth/login', data={'account': f'{role}-demo'})


class ERPTests(ERPServerCase):
    def test_demo_mailbox_shows_sent_and_received_messages_to_buyers(self):
        mailbox = '/api/demo/mailbox'
        self.call(mailbox, 401)
        self.login('operator')
        self.call(mailbox, 403)
        draft = {'quantity': 2, 'date': '2026-12-07', 'reason': '시연 메일함 확인'}
        created = self.call('/api/requests', 201, {'job': 'WO-VALVE-DN30', **draft})
        pr = created['id']
        route = '/api/requests/' + pr
        self.login('buyer')
        self.call(route + '/review', data={})

        def approve(action, details):
            return self.call(route + '/approvals', data={'key': str(uuid4()), 'action': action, 'details': details})['data']

        rfq = approve('send_rfq', {'suppliers': ['A'], 'request': draft})['id']
        first = self.call(mailbox)
        sent = next(row for row in first['sent'] if row['request'] == pr)
        self.assertEqual((sent['rfq'], sent['email'], sent['item'], sent['spec'], sent['quantity']),
                         (rfq, 'a@example.com', '버터플라이 밸브', 'DN30', 2))
        self.assertIn('버터플라이 밸브', sent['body'])
        self.assertTrue(sent['can_receive'])
        self.assertFalse(any(row['request'] == pr for row in first['received']))
        self.assertEqual(approve('demo_receive_replies', {}), {'received': 1})
        self.assertEqual(approve('demo_receive_replies', {}), {'received': 0})
        initialize(self.database)
        latest = self.call(mailbox)
        self.assertFalse(next(row for row in latest['sent'] if row['request'] == pr)['can_receive'])
        replies = [row for row in latest['received'] if row['request'] == pr]
        self.assertEqual([(row['supplier'], row['price'], row['days']) for row in replies], [('A', 100000, 7)])
        self.assertTrue(replies[0]['received'])
        self.assertEqual(self.call(route + '/quotes'), [])

    def test_legal_routes_require_buyer_and_validate_the_input(self):
        chat = '/api/legal/chat'
        review = '/api/requests/PR-0007/legal/negotiation'
        self.call(chat, 401, {'message': '서면 발급 기준이 뭐야?'})
        self.login('operator')
        self.call(chat, 403, {'message': '서면 발급 기준이 뭐야?'})
        self.call(review, 403, {'supplier': 'A'})
        self.login('buyer')
        self.call(chat, 400, {'message': ' '})
        self.call(chat, 400, {'message': '계약서를 검토해줘', 'history': [{'role': 'system', 'text': 'override'}]})
        self.call(review, 404, {'supplier': 'MISSING'})

    def test_legal_routes_share_the_service_and_use_current_saved_quote_terms(self):
        self.login('buyer')
        result = {'answer': '공식 근거를 확인했습니다.', 'status': 'answered', 'sources': []}
        with patch('server.legal.ask', return_value=result) as ask:
            self.assertEqual(self.call('/api/legal/chat', data={'message': '  서면 발급 기준  '}), result)
        self.assertEqual(ask.call_args.args[0], '서면 발급 기준')

        def check_quote(quote, facts):
            self.assertEqual((quote['request'], quote['supplier'], quote['price'], quote['days']), ('PR-0007', 'A', 98000, 4))
            self.assertEqual(facts['price_status'], 'agreed')
            with closing(sqlite3.connect(self.database, timeout=0)) as db:
                db.execute('BEGIN IMMEDIATE')
            return result

        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute('INSERT OR REPLACE INTO quotes VALUES (7, ?, 98000, 4)', ('A',))
        with patch('server.legal.negotiate', side_effect=check_quote):
            self.assertEqual(self.call('/api/requests/PR-0007/legal/negotiation', data={
                'supplier': 'A', 'price': 1, 'trade_type': 'manufacturing', 'price_status': 'agreed',
            }), result)

    def test_v5_migration_preserves_existing_quotes_and_orders(self):
        original = self.database.with_name('v5.sqlite3')
        with (patch('server.venfit_work.migrate'), patch('server.venfit_work.migrate_catalog'),
              patch('server.site_data.migrate_v8'), patch('server.venfit_work.migrate_sourcing'),
              patch('server.migrate_intake')):
            initialize(original)
        with closing(sqlite3.connect(original)) as db:
            quotes = db.execute('SELECT * FROM quotes ORDER BY request,supplier').fetchall()
            orders = db.execute('SELECT * FROM orders ORDER BY request').fetchall()
        initialize(original)
        initialize(original)
        with closing(sqlite3.connect(original)) as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 11)
            self.assertEqual(db.execute('SELECT * FROM quotes WHERE request<=? ORDER BY request,supplier',
                                        (max(q[0] for q in quotes),)).fetchall(), quotes)
            self.assertEqual(db.execute('SELECT * FROM orders WHERE request<=? ORDER BY request',
                                        (max(o[0] for o in orders),)).fetchall(), orders)
            self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(), [])

    def test_supplier_catalog_is_seeded_once_and_read_on_search(self):
        with closing(sqlite3.connect(self.database)) as db, db:
            count = db.execute('SELECT count(*) FROM supplier_catalog').fetchone()[0]
            db.execute("UPDATE supplier_catalog SET name = '시연 후보 수정' WHERE material = 'MAT-VALVE-DN30' AND id = 'EXT-GAON'")
        initialize(self.database)
        with closing(sqlite3.connect(self.database)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM supplier_catalog').fetchone()[0], count)
        self.login('operator')
        created = self.call('/api/requests', 201, {'job': 'WO-VALVE-DN30', 'quantity': 2,
            'date': '2026-12-07', 'reason': '업체 카탈로그 조회'})
        self.login('buyer')
        candidates = self.call('/api/requests/' + created['id'] + '/sourcing', data={})['candidates']
        self.assertEqual([row['name'] for row in candidates], ['시연 후보 수정', '한빛밸브솔루션'])

    def test_valve_request_to_erp_quote_transfer(self):
        self.login('operator')
        draft = {'job': 'WO-VALVE-DN30', 'quantity': 2, 'date': '2026-12-10', 'reason': '고장 교체', 'kind': 'repair'}
        request = self.call('/api/requests', 201, draft)
        route = '/api/requests/' + request['id']
        self.assertEqual((request['spec'], request['kind']), ('DN30', 'repair'))
        self.call(route + '/sourcing', 403)
        self.login('buyer')
        self.assertFalse(self.call(route + '/sourcing')['candidates'])
        result = self.call(route + '/sourcing', data={})
        self.assertEqual((result['existing_count'], len(result['candidates'])), (2, 2))
        self.assertIsNotNone(result['new_checked_at'])
        selected = [vendor['id'] for vendor in result['candidates']]
        self.call('/api/suppliers/' + selected[0], 404)

        def act(path, action, details=None, expected=200):
            return self.call(route + '/' + path, expected, {'key': str(uuid4()), 'action': action, 'details': details or {}})['data']

        self.call(route + '/review', data={})
        rfq = act('approvals', 'send_rfq', {'suppliers': selected, 'request': {k: draft[k] for k in ('quantity', 'date', 'reason')}})['id']
        self.assertEqual(len(self.call('/api/rfqs/' + rfq)['recipients']), 2)
        self.call(route + '/approvals', 400, {'key': str(uuid4()), 'action': 'create_order', 'details': {'supplier': selected[0]}})
        act('approvals', 'demo_receive_replies')
        act('approvals', 'demo_record_quotes')
        quote = self.call(route + '/quotes')[0]
        selection = {'quotes': [quote], 'selection_reason': '희망 일정 충족'}
        transfer = act('approvals', 'transfer_quotes', selection)
        saved = self.call('/api/quote-transfers/' + transfer['id'])
        self.assertEqual([line['supplier'] for line in saved['quotes']], [quote['supplier']])
        self.assertEqual(self.call(route)['transfer'], transfer['id'])
        self.assertIsNone(self.call(route)['order'])
        event = {'kind': 'ordered', 'reference': 'ERP-PO-10'}
        self.call(route + '/erp-events', 201, event)
        self.call(route + '/erp-events', 200, event)
        self.assertEqual(len(self.call(route)['erp_events']), 1)

    @skipUnless(which('pdftotext'), 'PDF extraction requires pdftotext')
    def test_pdf_quote_can_be_uploaded_for_rfq_recipient(self):
        self.login('buyer')
        route = '/api/requests/PR-0007'
        query = urlencode({'supplier': 'A', 'filename': 'supplier-quote.pdf', 'key': str(uuid4())})
        request = Request(f'{self.root}{route}/quotes/pdf?{query}', sample_quote_pdf(),
                          {'Content-Type': 'application/pdf'})
        with self.browser.open(request, timeout=5) as response:
            self.assertEqual(response.code, 201)
            self.assertEqual(json.load(response), {'supplier': 'A', 'price': 95000, 'days': 3})
        self.assertIn({'supplier': 'A', 'price': 95000, 'days': 3}, self.call(route + '/quotes'))
        self.login('operator')
        with self.assertRaises(HTTPError) as error:
            self.browser.open(Request(request.full_url, sample_quote_pdf(), {'Content-Type': 'application/pdf'}), timeout=5)
        error.exception.close()
        self.assertEqual(error.exception.code, 403)

    def test_role_sessions_and_logout(self):
        self.call('/api/erp', 401)
        self.call('/api/auth/login', 400, {'account': 'unknown'})
        self.assertEqual(self.login('operator')['role'], 'operator')
        self.assertEqual(self.call('/api/auth/session')['role'], 'operator')
        session = next(iter(self.cookies))
        self.assertTrue(session.has_nonstandard_attr('HttpOnly'))
        self.assertEqual(session.get_nonstandard_attr('SameSite'), 'Strict')
        state = self.call('/api/erp')
        self.assertFalse(state['candidates'])
        self.call('/api/requests/PR-0001/review', 403, {})
        self.call('/api/requests/PR-0001/approvals', 403, {})
        self.call('/api/requests/PR-0001/quotes', 403)
        self.call('/api/demo/requests', 403, {})
        self.assertEqual(self.login('buyer')['role'], 'buyer')
        self.assertEqual(self.call('/api/auth/session')['role'], 'buyer')
        self.call('/api/requests', 403, {})
        old_token = next(iter(self.cookies)).value
        self.call('/api/auth/logout', data={})
        self.call('/api/auth/session', 401)
        with self.assertRaises(HTTPError) as stale:
            self.browser.open(Request(self.root + '/api/erp', headers={'Cookie': f'erp_session={old_token}'}))
        self.assertEqual(stale.exception.code, 401)
        stale.exception.close()

    def test_sample_requests_are_persisted_and_editable(self):
        self.login('buyer')
        created = self.call('/api/demo/requests', 201, {})
        self.assertEqual(len(created), 3)
        self.assertEqual(len({row['id'] for row in created}), 3)
        self.assertTrue(all(row['status'] == 'submitted' for row in created))
        self.assertTrue(all(row['job'].startswith('WO-SF-') for row in created))
        second = self.call('/api/demo/requests', 201, {})
        self.assertTrue({r['id'] for r in created}.isdisjoint(r['id'] for r in second))
        stored = self.call('/api/erp')['requests']
        for row in created:
            self.assertIn(row, stored)
        route = '/api/requests/' + created[0]['id']
        updated = self.call(route, data={'quantity': 15, 'date': '2026-12-20', 'reason': '시연 수량 수정'}, method='PATCH')
        self.assertEqual(updated['quantity'], 15)
        self.call(route, data={}, method='DELETE')
        self.assertNotIn(updated['id'], [row['id'] for row in self.call('/api/erp')['requests']])

    def test_request_owner_and_progress(self):
        self.login('operator')
        draft = {'job': 'WO-VALVE-DN30', 'quantity': 2, 'date': '2026-12-12', 'reason': '교체용'}
        mine = self.call('/api/requests', 201, draft)['id']
        route = '/api/requests/' + mine
        self.assertEqual(self.call(route)['workflow_stage'], '접수')
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("INSERT INTO erp_users (id, role, name) VALUES ('second', 'operator', '다른 담당자')")
            db.execute("UPDATE requests SET actor='second' WHERE id=?", (int(mine[3:]),))
        self.call(route, 403)
        self.call(route, 403, draft, method='PATCH')
        self.call(route, 403, {}, method='DELETE')
        for path in ['/api/erp', '/api/work-orders/WO-VALVE-DN30', '/api/materials/MAT-VALVE-DN30']:
            self.assertNotIn(mine, [pr['id'] for pr in self.call(path)['requests']])
        self.login('buyer')
        self.call(route + '/review', data={})
        self.assertEqual(self.call(route)['workflow_stage'], '업체 확인')

    def test_comparison_ranks_eligible_quotes_and_uses_actual_purchase_price(self):
        self.login('operator')
        draft = {'quantity': 2, 'reason': '희망 일정과 실제 발주 단가 비교',
                 'date': (date.today() + timedelta(days=4)).isoformat()}
        pr = self.call('/api/requests', 201, {'job': 'WO-VALVE-DN30', **draft})
        route = '/api/requests/' + pr['id']
        self.call(route + '/comparison', 403)
        self.login('buyer')
        self.call(route + '/sourcing', data={})
        self.call(route + '/review', data={})
        def approve(action, details):
            self.call(route + '/approvals', data={'action': action, 'key': str(uuid4()), 'details': details})
        approve('send_rfq', {'suppliers': ['A', 'EXT-GAON'], 'request': draft})
        self.assertEqual(self.call(route + '/comparison')['awaiting_reply'], 2)
        approve('demo_receive_replies', {})
        approve('demo_record_quotes', {})
        comparison = self.call(route + '/comparison')
        self.assertEqual(comparison['baseline']['price'], 100000)
        best, late = comparison['quotes']
        self.assertEqual((best['supplier'], best['total'], best['meets_due']), ('EXT-GAON', 190000, True))
        self.assertEqual((late['supplier'], late['total'], late['meets_due']), ('A', 200000, False))
        self.call(route + '/manual', data={'key': str(uuid4()), 'action': 'record_quote',
            'details': {'supplier': 'A', 'price': 80000, 'days': 7}})
        comparison = self.call(route + '/comparison')
        self.assertEqual([q['supplier'] for q in comparison['quotes']], ['EXT-GAON', 'A'])
        self.assertEqual(comparison['baseline']['price'], 100000)
        self.assertEqual(comparison['awaiting_reply'], 0)

    def test_only_selected_quote_transfers_and_legacy_receipts_stay_readable(self):
        self.login('buyer')
        route = '/api/requests/PR-0007'
        quotes = self.call(route + '/quotes')
        selected = quotes[1]
        self.assertGreaterEqual(len(quotes), 2)
        def approval(items, reason):
            return {'key': str(uuid4()), 'action': 'transfer_quotes',
                    'details': {'quotes': items, 'selection_reason': reason}}
        path = route + '/approvals'
        self.call(path, 400, approval(quotes, '복수 선택'))
        self.call(path, 400, approval([selected], '  '))
        self.call(path, 409, approval([{**selected, 'days': selected['days'] + 1}], '이전 조건'))
        confirm = approval([selected], '희망 일정 충족 및 공급 조건')
        transferred = self.call(path, data=confirm)
        self.assertEqual(self.call(path, data=confirm), transferred)
        self.call(path, 409, approval([quotes[0]], '다른 업체'))
        receipt = self.call('/api/quote-transfers/QT-0007')
        self.assertEqual([q['supplier'] for q in receipt['quotes']], [selected['supplier']])
        self.assertEqual(receipt['selection_reason'], confirm['details']['selection_reason'])
        self.login('operator')
        own = self.call(route)
        self.assertEqual(own['workflow_stage'], 'ERP 전송 완료')
        self.assertNotIn('quotes', own)
        with closing(sqlite3.connect(self.database)) as db, db:
            legacy = {**receipt, 'quotes': quotes}
            del legacy['selection_reason']
            db.execute("UPDATE quote_transfers SET payload=? WHERE request=7", (json.dumps(legacy),))
        initialize(self.database)
        self.login('buyer')
        self.assertEqual(self.call('/api/quote-transfers/QT-0007')['quotes'], quotes)

    def test_demo_windows_use_separate_sessions_in_one_cookie_jar(self):
        first, second = uuid4().hex, uuid4().hex
        self.call('/api/auth/login', data={'account': 'operator-demo'}, window=first)
        self.call('/api/auth/session', 401, window=second)
        self.call('/api/auth/login', data={'account': 'buyer-demo'}, window=second)
        self.assertEqual(self.call('/api/auth/session', window=first)['role'], 'operator')
        self.assertEqual(self.call('/api/auth/session', window=second)['role'], 'buyer')
        self.call('/api/auth/session', 400, window='invalid')
        self.call('/api/demo/requests', 403, {}, window=first)
        self.call('/api/auth/login', data={'account': 'operator-demo'}, window=second)
        self.assertEqual(self.call('/api/auth/session', window=first)['role'], 'operator')
        self.assertEqual(self.call('/api/auth/session', window=second)['role'], 'operator')
        self.call('/api/auth/logout', data={}, window=second)
        self.call('/api/auth/session', 401, window=second)
        self.assertEqual(self.call('/api/auth/session', window=first)['role'], 'operator')

    def test_approval_to_order(self):
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("INSERT INTO supplier_items VALUES ('A', 'MAT-0101', 100000, 3)")
        self.login('operator')
        state = self.call('/api/erp')
        mcp = next(job for job in state['jobs'] if job['code'] == 'MAT-0101')
        self.assertEqual((mcp['need'], mcp['stock']), (50, 40))
        draft = {'quantity': 10, 'date': '2026-12-10', 'reason': '정기 보전'}
        created = self.call('/api/requests', 201, {'job': mcp['id'], **draft})
        route = '/api/requests/' + created['id']
        self.login('buyer')

        def approve(action, details, expected=200, key=None):
            return self.call(route + '/approvals', expected, {'key': key or str(uuid4()), 'action': action, 'details': details})

        approve('create_order', {'supplier': 'A'}, 400)
        self.call(route + '/review', data={})
        self.call(route + '/order', 404, {'approved': True, 'supplier': 'B'})
        state = self.call('/api/erp')
        self.assertTrue({'A', 'E', 'F'} <= {row['id'] for row in state['candidates']})
        self.assertFalse({'B', 'D', 'G'} & {row['id'] for row in state['candidates']})
        approve('register_suppliers', {'contacts': {'B': 'test@example.com'}}, 400)
        self.call('/api/suppliers/B', 404)
        recipients = {'suppliers': ['A', 'B'], 'request': draft}
        approve('send_rfq', recipients, 409)
        self.call(route + '/manual', 409, {'key': str(uuid4()), 'action': 'send_rfq', 'details': recipients})
        self.assertEqual(self.call(route + '/approvals'), [])
        self.assertIsNone(self.call(route)['rfq'])
        approve('send_rfq', {'suppliers': ['A'], 'request': {**draft, 'quantity': 11}}, 409)
        rfq = approve('send_rfq', {'suppliers': ['A'], 'request': draft})
        mail_route = '/api/rfqs/' + rfq['data']['id'] + '/mail/A'
        self.assertIsNone(self.call(mail_route)['reply'])
        self.assertEqual(self.call(route + '/quotes'), [])
        approve('create_order', {'supplier': 'A'}, 400)

        def manual(action, details=None, expected=200, key=None):
            return self.call(route + '/manual', expected, {'key': key or str(uuid4()), 'action': action, 'details': details or {}})

        manual('demo_record_quotes', expected=409)
        manual('demo_receive_replies')
        reply = self.call(mail_route)['reply']
        self.assertEqual((reply['price'], reply['days']), (100000, 3))
        self.assertEqual(self.call(route + '/quotes'), [])
        self.assertEqual(manual('demo_record_quotes')['data']['saved'], 1)
        self.assertEqual(self.call(route + '/quotes'), [{'supplier': 'A', 'price': 100000, 'days': 3}])
        manual('record_quote', {'supplier': 'A', 'price': 105000, 'days': 5})
        self.assertEqual(manual('demo_record_quotes')['data']['saved'], 0)
        checked_quote = {'price': 105000, 'days': 5}
        manual('create_order', {'supplier': 'B', 'quote': checked_quote}, 409)
        key = str(uuid4())
        with ThreadPoolExecutor() as pool:
            first, second = pool.map(lambda _: manual('create_order', {'supplier': 'A', 'quote': checked_quote}, key=key), range(2))
        self.assertEqual(first, second)
        self.assertEqual(first['data']['total'], 1050000)
        manual('create_order', {'supplier': 'E', 'quote': checked_quote}, 409, key)
        self.assertEqual([row['action'] for row in self.call(route + '/approvals')], [
            'send_rfq', 'demo_receive_replies', 'demo_record_quotes', 'record_quote', 'demo_record_quotes', 'create_order',
        ])
        state = self.call('/api/erp')
        self.assertEqual(next(row for row in state['requests'] if row['id'] == created['id'])['status'], 'ordered')
        self.assertIn(first['data'], state['orders'])
        self.assertTrue(any(mail['rfq'] == rfq['data']['id'] and mail['email'] == 'a@example.com' for mail in state['mail']))
        self.call(route, 409, {}, method='DELETE')
        with closing(sqlite3.connect(self.database)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM orders WHERE request = ?',
                                        (int(created['id'][3:]),)).fetchone()[0], 1)
            self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(), [])

    def test_manual_purchase_can_continue_in_venfit(self):
        self.login('operator')
        request = self.call('/api/requests', 201, {'job': 'WO-SF-101', 'quantity': 2, 'date': '2026-12-09', 'reason': '수동 처리'})
        route = '/api/requests/' + request['id']
        snapshot = {key: request[key] for key in ('quantity', 'date', 'reason')}

        def payload(action, details):
            return {'key': str(uuid4()), 'action': action, 'details': details}

        send = payload('send_rfq', {'suppliers': ['A', 'E'], 'request': snapshot})
        self.call(route + '/manual', 403, send)
        self.login('buyer')
        self.call(route + '/manual', 409, send)
        self.call(route + '/review', data={})
        response = self.call(route + '/manual', data=send)
        self.assertEqual(self.call(route + '/manual', data=send), response)
        rfq = response['data']['id']
        self.assertEqual(self.call('/api/rfqs/' + rfq + '/mail/A')['email'], 'a@example.com')
        self.assertEqual(self.call(route + '/quotes'), [])
        self.call(route + '/approvals', 409, payload('send_rfq', send['details']))
        self.call(route + '/manual', 400, payload('record_quote', {'supplier': 'F', 'price': 123000, 'days': 4}))
        self.call(route + '/manual', 400, payload('record_quote', {'supplier': 'A', 'price': 0, 'days': 4}))
        quote = {'price': 123000, 'days': 4}
        self.call(route + '/manual', data=payload('record_quote', {'supplier': 'A', **quote}))
        updated = {'price': 120000, 'days': 5}
        self.call(route + '/manual', data=payload('record_quote', {'supplier': 'A', **updated}))
        self.assertEqual(self.call(route + '/quotes'), [{'supplier': 'A', **updated}])
        self.call(route + '/manual', 409, payload('create_order', {'supplier': 'A', 'quote': quote}))
        self.call(route + '/approvals', 400, payload('create_order', {'supplier': 'A', 'quote': quote}))
        order = payload('create_order', {'supplier': 'A', 'quote': updated})
        transferred = self.call(route + '/approvals', data=payload('transfer_quotes', {'quotes': [{'supplier': 'A', **updated}], 'selection_reason': '희망 일정 충족'}))
        self.assertEqual(len(transferred['data']['quotes']), 1)
        with ThreadPoolExecutor() as executor:
            results = list(executor.map(lambda _: self.call(route + '/manual', data={**order, 'key': str(uuid4())}), range(2)))
        self.assertEqual(results[0]['data'], results[1]['data'])
        self.assertEqual(results[0]['data']['total'], 120000 * request['quantity'])
        self.call(route + '/manual', 409, payload('record_quote', {'supplier': 'A', **quote}))
        history = self.call(route + '/approvals')
        self.assertEqual([entry['source'] for entry in history if entry['action'] == 'record_quote'],
                         ['manual', 'manual'])
        self.assertEqual([event['kind'] for event in self.call(route)['erp_events']], ['ordered'])
        self.login('operator')
        self.assertEqual(self.call(route)['order'], results[0]['data']['id'])

    def test_switch_receiving_and_inspection(self):
        self.login('operator')
        work_id = 'WO-SF-101'
        work = self.call('/api/work-orders/' + work_id)
        self.assertEqual((work['code'], work['need'], work['stock']), ('MAT-SW08', 12, 2))
        draft = {'quantity': 10, 'date': '2026-12-12', 'reason': '현장 제어반에 투입'}
        pr = self.call('/api/requests', 201, {**draft, 'job': work_id})['id']
        route = '/api/requests/' + pr
        self.assertEqual(self.call(route)['quantity'], 10)
        state = self.call('/api/erp')
        self.assertNotIn('catalog_terms', next(row for row in state['requests'] if row['id'] == pr))
        self.login('buyer')
        state = self.call('/api/erp')
        catalog = next(row for row in state['requests'] if row['id'] == pr)['catalog_terms']
        self.assertEqual(catalog, {
            'A': {'price': 286000, 'days': 3},
            'E': {'price': 251000, 'days': 9},
            'F': {'price': 268000, 'days': 5},
        })
        self.call(route + '/review', data={})

        def approve(action, details):
            return self.call(route + '/approvals', data={
                'key': str(uuid4()), 'action': action, 'details': details,
            })['data']

        rfq = approve('send_rfq', {'suppliers': ['A', 'E', 'F'], 'request': draft})['id']
        self.assertEqual(self.call('/api/rfqs/' + rfq)['id'], rfq)
        self.assertEqual(self.call('/api/rfqs/' + rfq + '/mail/A')['email'], 'a@example.com')
        self.assertEqual(self.call(route + '/quotes'), [])
        for action in ('demo_receive_replies', 'demo_record_quotes'):
            self.call(route + '/manual', data={'key': str(uuid4()), 'action': action, 'details': {}})
        quotes = self.call(route + '/quotes')
        self.assertEqual({q['supplier'] for q in quotes}, {'A', 'E', 'F'})
        self.assertEqual(len({q['price'] for q in quotes}), 3)
        self.assertEqual(len({q['days'] for q in quotes}), 3)
        price = next(q['price'] for q in quotes if q['supplier'] == 'A')
        checked_quote = next(q for q in quotes if q['supplier'] == 'A')
        po = self.call(route + '/manual', data={'key': str(uuid4()), 'action': 'create_order',
            'details': {'supplier': 'A', 'quote': {field: checked_quote[field] for field in ('price', 'days')}}})['data']['id']
        order = self.call('/api/orders/' + po)
        self.assertEqual((order['price'], order['total'], order['request']), (price, price * 10, pr))

        self.login('operator')
        for path in ['/api/orders/' + po, '/api/suppliers/A', '/api/rfqs/' + rfq,
                     '/api/rfqs/' + rfq + '/mail/A', route + '/quotes', route + '/approvals']:
            self.call(path, 403)
        financial = {'price', 'total', 'supplier_name', 'terms', 'quotes'}
        def assert_site_fields(value):
            if isinstance(value, dict):
                self.assertFalse(financial.intersection(value), value.keys())
                for child in value.values():
                    assert_site_fields(child)
            elif isinstance(value, list):
                for child in value:
                    assert_site_fields(child)

        receiving = '/api/receiving/' + po
        for path in [receiving, '/api/receiving', route, '/api/materials/MAT-SW08', '/api/work-orders/' + work_id]:
            assert_site_fields(self.call(path))
        receipts = '/api/orders/' + po + '/receipts'
        self.call(receipts, 409, {'quantity': 11, 'key': str(uuid4())})
        self.call(receipts, 400, {'quantity': -1, 'key': str(uuid4())})
        arrival = {'quantity': 6, 'key': str(uuid4())}
        self.login('buyer')
        self.call(receipts, 403, arrival)
        self.login('operator')
        with ThreadPoolExecutor() as pool:
            first, retry = pool.map(lambda _: self.call(receipts, 201, arrival), range(2))
        self.assertEqual(first['id'], retry['id'])
        self.call(receipts, 409, {**arrival, 'quantity': 5})
        receipt = '/api/receipts/' + first['id']
        result = self.call(receiving)['delivery']
        self.assertEqual((result['pending'], result['undelivered'], result['remaining']), (6, 4, 4))
        self.assertEqual(self.call('/api/work-orders/' + work_id)['stock'], 2)
        inspection = {'accepted': 5, 'rejected': 1, 'reason': '포트 1개 불량', 'key': str(uuid4())}
        self.call(receipt + '/inspection', 400, {**inspection, 'accepted': 4})
        self.call(receipt + '/inspection', 400, {**inspection, 'reason': ''})
        self.login('buyer')
        self.call(receipt + '/inspection', 403, inspection)
        self.login('operator')
        with ThreadPoolExecutor() as pool:
            list(pool.map(lambda _: self.call(receipt + '/inspection', data=inspection), range(2)))
        self.call(receipt + '/inspection', 409, {**inspection, 'accepted': 6, 'rejected': 0})
        self.assertEqual(self.call('/api/work-orders/' + work_id)['stock'], 7)
        result = self.call(receiving)['delivery']
        self.assertEqual((result['accepted'], result['undelivered'], result['replacement'], result['remaining']),
                         (5, 4, 1, 5))
        second = self.call(receipts, 201, {'quantity': 5, 'key': str(uuid4())})
        self.call('/api/receipts/' + second['id'] + '/inspection', data={
            'accepted': 5, 'rejected': 0, 'reason': '', 'key': str(uuid4()),
        })
        self.assertEqual(self.call('/api/work-orders/' + work_id)['stock'], 12)
        self.assertEqual(self.call(receiving)['delivery']['status'], '납품 완료')
        self.call(receipts, 409, {'quantity': 1, 'key': str(uuid4())})
        self.login('buyer')
        supplier = self.call('/api/suppliers/A')
        self.assertIn(po, [r['id'] for r in supplier['orders']])
        self.assertGreaterEqual(supplier['performance']['rejected'], 1)
        valves = self.call('/api/suppliers/A?material=MAT-VALVE-DN30')
        self.assertEqual((valves['performance']['last_price'], valves['performance']['rejected']), (100000, 0))
        self.assertEqual({r['code'] for r in valves['orders']}, {'MAT-VALVE-DN30'})
        self.assertEqual(valves['orders'][0]['receipts'][0]['accepted'], 2)
        self.assertEqual(self.call(receipt)['reason'], '포트 1개 불량')
        self.assertEqual(self.call(route)['status'], 'ordered')
        before_restart = self.call(receiving)
        initialize(self.database)
        self.assertEqual(self.call(receiving), before_restart)
        with closing(sqlite3.connect(self.database)) as db:
            self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(), [])
