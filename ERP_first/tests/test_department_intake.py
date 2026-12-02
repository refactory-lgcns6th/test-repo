import json
import sqlite3
from unittest.mock import patch
from uuid import uuid4

from intake_agent import next_turn
from test_erp import ERPServerCase


class DepartmentIntakeTests(ERPServerCase):
    def test_intake_keeps_partial_values_and_requires_valid_corrected_spec(self):
        jobs = [{'item': '밸브', 'job': spec, 'spec': spec, 'site': '설비팀'} for spec in ('DN30', 'DN50')]
        draft = {'kind': 'purchase', 'quantity': 2, 'schedule': 'urgent', 'reason': '고장 교체'}
        with patch('intake_agent.understand', return_value={'action': 'update', 'job': 'DN30', 'kind': ''}):
            _, _, _, request = next_turn('설비팀', 'DN30 밸브야', draft, jobs)
        self.assertEqual((request['job'], request['quantity'], request['reason']), ('DN30', 2, '고장 교체'))

        with patch('intake_agent.understand', return_value={'action': 'update', 'unmatched': 'job', 'quantity': 3}):
            draft, _, options, request = next_turn('설비팀', 'DN60 세 개로 바꿔 줘', draft, jobs)
        self.assertIsNone(request)
        self.assertIsNone(draft['job'])
        self.assertEqual(options, ['DN30', 'DN50'])

    def test_equipment_chat_creates_one_pr_visible_to_buyer_with_stored_performance(self):
        operator, buyer = uuid4().hex, uuid4().hex
        equipment = self.call('/api/auth/login', data={'account': 'equipment-demo'}, window=operator)
        self.assertEqual(equipment['department'], '설비팀')
        self.call('/api/auth/login', data={'account': 'buyer-demo'}, window=buyer)
        conversation = uuid4().hex
        endpoint = '/api/intake/chat'

        def turn(message, fields):
            data = {'conversation': conversation, 'message_id': uuid4().hex, 'message': message}
            generated = json.dumps({'action': 'update', **fields})
            response = {'stop_reason': 'end_turn', 'content': [{'type': 'text', 'text': generated}]}
            with patch('intake_agent.post_message', return_value=response) as provider:
                reply = self.call(endpoint, data=data, window=operator)
                provider.assert_called_once()
            return reply, data

        first, _ = turn('버터 플라이 벨브가 고장나서 구매요청 하고 싶어', {'kind': 'purchase', 'item': '버터플라이 밸브'})
        self.assertEqual(first['options'], ['DN30', 'DN40', 'DN50'])
        second, _ = turn('DN30', {'job': 'WO-VALVE-DN30'})
        self.assertIn('몇 개', second['answer'])
        self.assertFalse(self.call('/api/erp', window=operator)['requests'])
        final, data = turn('2개 ASAP으로 필요해', {'quantity': 2, 'schedule': 'urgent'})
        number = final['draft']['request']
        self.assertEqual(self.call(endpoint, data=data, window=operator), final)
        self.assertEqual(len(self.call('/api/erp', window=operator)['requests']), 1)
        request = self.call('/api/requests/' + number, window=buyer)
        self.assertEqual((request['department'], request['requester'], request['quantity'], request['urgent']),
                         ('설비팀', '홍길동', 2, 1))
        self.call('/api/requests/' + number + '/sourcing', 403, window=operator)
        sourcing = self.call('/api/requests/' + number + '/sourcing', window=buyer)
        self.assertEqual(sourcing['existing_state'], 'complete')
        self.assertTrue(sourcing['existing_suppliers'][0]['performance']['orders'])
        self.assertIsNone(sourcing['new_checked_at'])
        self.assertEqual(sourcing['candidates'], [])
        with sqlite3.connect(self.database) as db:
            db.execute("UPDATE supplier_items SET price=1 WHERE code='MAT-VALVE-DN30'")
        self.assertEqual(self.call('/api/requests/' + number + '/sourcing', window=buyer), sourcing)
        self.call('/api/suppliers/A', data={'name': '한결제어', 'email': 'revised@example.test'}, method='PATCH', window=buyer)
        recent = self.call('/api/requests/' + number + '/sourcing', window=buyer)['existing_suppliers'][0]
        self.assertEqual(recent['email'], 'revised@example.test')
        self.assertEqual(recent['performance'], sourcing['existing_suppliers'][0]['performance'])
        changed = self.call('/api/requests/' + number, data={'quantity': 2, 'date': '2027-01-10',
                            'reason': '현장 작업 일정 확정'}, method='PATCH', window=operator)
        self.assertEqual((changed['date'], changed['urgent']), ('2027-01-10', 0))
        self.call('/api/auth/login', data={'account': 'materials-demo'}, window=operator)
        self.assertFalse(self.call('/api/erp', window=operator)['requests'])
        self.call('/api/requests/' + number, 403, window=operator)
        self.call('/api/receiving', 403, window=operator)
        self.call('/api/orders/PO-0002/receipts', 403, {'quantity': 1}, window=operator)

    def test_failed_performance_lookup_preserves_pr_and_can_be_retried(self):
        self.login('operator')
        with patch('details.existing_supplier_performance', side_effect=sqlite3.OperationalError('test failure')):
            request = self.call('/api/requests', 201, {'job': 'WO-VALVE-DN30', 'quantity': 2,
                                'reason': '시연', 'date': '2026-12-07', 'kind': 'repair'})
        self.login('buyer')
        route = '/api/requests/' + request['id']
        self.assertEqual(self.call(route)['kind'], 'repair')
        self.assertEqual(self.call(route + '/sourcing')['existing_state'], 'failed')
        result = self.call(route + '/existing-suppliers', data={})
        self.assertEqual(result['existing_state'], 'complete')
        self.assertIsNone(result['new_checked_at'])
