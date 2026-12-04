import json
from unittest.mock import patch
from uuid import uuid4

from test_erp import ERPServerCase


def response(data):
    return {'stop_reason': 'end_turn', 'content': [{'type': 'text', 'text': json.dumps(data)}]}


class WorkRfqTests(ERPServerCase):
    def setUp(self):
        super().setUp()
        self.equipment, self.buyer = uuid4().hex, uuid4().hex
        self.call('/api/auth/login', data={'account': 'equipment-demo'}, window=self.equipment)
        self.call('/api/auth/login', data={'account': 'buyer-demo'}, window=self.buyer)
        conversation = str(uuid4())
        turns = [
            ('버터플라이 밸브 2개 구매 요청할게요', {'item': '버터플라이 밸브', 'kind': 'purchase', 'quantity': 2}),
            ('DN30, 12월 18일까지요', {'spec': 'DN30', 'schedule': '2026-12-18'}),
        ]
        for index, (message, fields) in enumerate(turns):
            with patch('intake_agent.post_message', return_value=response({'action': 'update', **fields})):
                reply = self.call('/api/intake/chat', data={'conversation': conversation, 'message_id': str(uuid4()),
                                  'message': message}, window=self.equipment)
            if index == 0:
                self.assertIn('규격', reply['answer'])
                self.assertIn('희망', reply['answer'])
        self.pr = reply['draft']['request']
        self.route = '/api/requests/' + self.pr
        self.work('/review', data={})

    def work(self, suffix, expected=200, data=None):
        return self.call(self.route + suffix, expected, data, window=self.buyer)

    def approve(self, action, details, expected=200, key=None):
        return self.work('/approvals', expected, {'key': key or str(uuid4()), 'action': action, 'details': details})

    def mailbox(self):
        return [row for row in self.call('/api/demo/mailbox', window=self.buyer)['sent'] if row['request'] == self.pr]

    def draft(self, suppliers, **fields):
        generated = {'subject': '견적 회신 부탁드립니다', 'body': '안녕하세요. 단가와 예상 납기를 회신해 주세요.'}
        with patch('claude.post_message', return_value=response(generated)) as provider:
            draft = self.work('/rfq-draft', data={'suppliers': suppliers, **fields})
        self.assertEqual(provider.call_count, len(suppliers))
        return draft

    def test_draft_is_buyer_only_and_approval_sends_the_saved_body_once(self):
        self.assertEqual(self.call('/api/erp', window=self.equipment)['requests'][0]['id'], self.pr)
        self.assertEqual(self.work('')['id'], self.pr)
        self.assertEqual(self.work('/sourcing')['existing_suppliers'][0]['name'], '한결제어')
        self.call(self.route + '/rfq-draft', 403, {'suppliers': ['A']}, window=self.equipment)
        self.work('/rfq-draft', 409, {'suppliers': ['EXT-GAON']})
        draft = self.draft(['A'])
        self.assertEqual(self.work('/rfq-draft'), draft)
        self.assertEqual(self.mailbox(), [])
        message = draft['messages'][0]
        for fact in ('버터플라이 밸브', 'DN30', '2개', '2026-12-18'):
            self.assertIn(fact, message['body'])
        key = str(uuid4())
        approved = self.approve('send_rfq', {'draft': draft['id']}, key=key)
        self.assertEqual(self.approve('send_rfq', {'draft': draft['id']}, key=key), approved)
        self.assertEqual(self.approve('send_rfq', {'draft': draft['id']})['data'], approved['data'])
        [sent] = self.mailbox()
        for field in ('email', 'subject', 'body'):
            self.assertEqual(sent[field], message[field])
        self.assertEqual(self.call('/api/rfqs/' + sent['rfq'] + '/mail/A', window=self.buyer)['body'], message['body'])
        for action in ('demo_receive_replies', 'demo_record_quotes'):
            self.approve(action, {})
        quote = self.work('/comparison')['quotes'][0]
        selected = {field: quote[field] for field in ('supplier', 'price', 'days', 'version')}
        self.approve('send_negotiation', {'supplier': 'A', 'body': '납기를 하루 앞당길 수 있을까요?',
                     'quote': {field: quote[field] for field in ('price', 'days')}})
        self.approve('demo_receive_revision', {'supplier': 'A', 'round': 1})
        revised = self.work('/comparison')['quotes'][0]
        self.assertNotEqual(revised['version'], selected['version'])
        transfer = {'quotes': [selected], 'selection_reason': '납기 확인'}
        self.approve('transfer_quotes', transfer, expected=409)
        transfer['quotes'] = [{field: revised[field] for field in selected}]
        key = str(uuid4())
        receipt = self.approve('transfer_quotes', transfer, key=key)
        self.assertEqual(self.approve('transfer_quotes', transfer, key=key), receipt)
        self.assertEqual(receipt['data']['request'], self.pr)
        self.assertTrue(receipt['data']['id'].startswith('QT-'))
        self.assertEqual(len(receipt['data']['quotes']), 1)

    def test_replacing_selection_or_recipient_invalidates_the_previous_draft(self):
        old = self.draft(['A'])
        refreshed = self.draft(['A'], draft=old['id'], regenerate=True)
        self.assertNotEqual(old['id'], refreshed['id'])
        self.approve('send_rfq', {'draft': old['id']}, expected=409)
        replacement = self.draft(['E'])
        self.approve('send_rfq', {'draft': refreshed['id']}, expected=409)
        self.call('/api/suppliers/E', data={'name': '태원테크', 'email': 'new@example.test'}, method='PATCH',
                  window=self.buyer)
        self.approve('send_rfq', {'draft': replacement['id']}, expected=409)
        self.assertEqual(self.mailbox(), [])

    def test_missing_evidence_uses_local_documents_and_unknown_stays_unknown(self):
        result = self.work('/sourcing', data={})
        candidates = {row['id']: row['metadata']['spec_evidence'] for row in result['candidates']}
        self.assertEqual(candidates['EXT-GAON']['status'], '충족')
        self.assertEqual(candidates['EXT-GAON']['scope'], 'MAT-VALVE-DN30')
        self.assertEqual(candidates['EXT-HANBIT']['status'], '미확인')

    def test_ambiguous_chat_and_failed_generation_do_not_send(self):
        path = '/api/work/chat'
        payload = {'request': self.pr, 'message': '네'}
        self.call(path, 403, payload, window=self.equipment)
        with patch('claude.post_message', return_value=response({
            'intent': 'draft', 'request': self.pr, 'suppliers': ['A'], 'answer': '',
        })):
            reply = self.call(path, data=payload, window=self.buyer)
        self.assertEqual(reply['action'], 'clarify')
        self.assertIn('한결제어', reply['answer'])
        self.assertIn('태원테크', reply['answer'])
        with patch('claude.post_message', return_value={'stop_reason': 'max_tokens'}):
            self.work('/rfq-draft', 503, {'suppliers': ['A']})
        saved = self.work('/rfq-draft')
        self.assertEqual(saved['state'], 'selected')
        self.assertEqual(self.draft(['A'], draft=saved['id'])['id'], saved['id'])
        self.assertEqual(self.mailbox(), [])
