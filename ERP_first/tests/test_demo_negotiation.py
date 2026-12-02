from uuid import uuid4

from server import initialize
from test_erp import ERPServerCase


class NegotiationTests(ERPServerCase):
    def setUp(self):
        super().setUp()
        self.login('operator')
        draft = {'quantity': 2, 'date': '2026-12-07', 'reason': '협상 시연'}
        request = self.call('/api/requests', 201, {'job': 'WO-VALVE-DN30', **draft})
        self.pr = request['id']
        self.route = '/api/requests/' + self.pr
        self.login('buyer')
        self.call(self.route + '/review', data={})
        self.approve('send_rfq', {'suppliers': ['A'], 'request': draft})
        self.approve('demo_receive_replies', {})
        self.approve('demo_record_quotes', {})
        self.original = {'price': 100000, 'days': 7}
        self.draft = {'supplier': 'A', 'quote': self.original, 'body': '수량 2개 기준으로 재견적을 요청합니다.'}
        self.reply = {'supplier': 'A', 'round': 1}

    def approve(self, action, details, expected=200, *, key=None, via='approvals'):
        return self.call(self.route + '/' + via, expected, {
            'action': action, 'details': details, 'key': key or str(uuid4()),
        })

    def mailbox(self, folder):
        return [row for row in self.call('/api/demo/mailbox')[folder] if row['request'] == self.pr]

    def test_negotiation_replies_update_comparison_after_approval(self):
        self.assertIsNone(self.call(self.route + '/negotiation'))
        self.assertEqual([row['message_kind'] for row in self.mailbox('sent')], ['rfq'])
        self.approve('demo_receive_revision', self.reply, 409)
        self.approve('send_negotiation', {**self.draft, 'body': ''}, 400)
        self.approve('send_negotiation', {**self.draft, 'quote': {'price': 99000, 'days': 7}}, 409)
        self.approve('send_negotiation', self.draft, 400, via='manual')
        self.login('operator')
        self.call(self.route + '/negotiation', 403)
        self.approve('send_negotiation', self.draft, 403)
        self.login('buyer')
        key = str(uuid4())
        first = self.approve('send_negotiation', self.draft, key=key)
        self.assertEqual(self.approve('send_negotiation', self.draft, key=key), first)
        self.approve('send_negotiation', self.draft, 409)
        sent = self.mailbox('sent')
        self.assertEqual({(m['supplier'], m['message_kind'], m['round']) for m in sent},
                         {('A', 'rfq', 0), ('A', 'negotiation', 1)})
        self.assertEqual(len(sent), 2)
        self.assertEqual(next(m for m in sent if m['message_kind'] == 'negotiation')['body'], self.draft['body'])
        self.assertEqual([m['message_kind'] for m in self.mailbox('received')], ['rfq'])
        self.assertEqual(self.approve('demo_receive_replies', {})['data'], {'received': 0})
        self.assertEqual(self.call(self.route + '/quotes'), [{'supplier': 'A', **self.original}])
        self.assertEqual(self.call(self.route + '/comparison')['quotes'][0]['total'], 200000)
        self.approve('demo_receive_revision', {**self.reply, 'supplier': 'B'}, 409)
        self.approve('demo_receive_revision', {**self.reply, 'round': 0}, 409)
        self.assertEqual(self.approve('demo_receive_revision', self.reply)['data'], {'received': 1})
        self.assertEqual(self.approve('demo_receive_revision', self.reply)['data'], {'received': 0})
        self.approve('demo_record_quotes', {})
        initialize(self.database)
        record = self.call(self.route + '/negotiation')
        self.assertTrue(record['sent'] and record['received'])
        self.assertEqual((record['original_price'], record['original_days']), (100000, 7))
        self.assertEqual((record['revised_price'], record['revised_days']), (97000, 6))
        self.assertEqual(sorted((m['message_kind'], m['price'], m['days']) for m in self.mailbox('received')),
                         [('negotiation', 97000, 6), ('rfq', 100000, 7)])
        self.assertEqual(self.call(self.route + '/quotes'), [{'supplier': 'A', 'price': 97000, 'days': 6}])
        self.assertEqual(self.call(self.route + '/comparison')['quotes'][0]['total'], 194000)
        self.assertFalse(any(m['can_receive'] for m in self.mailbox('sent')))

    def test_revised_reply_preserves_newer_manual_terms(self):
        self.approve('send_negotiation', self.draft)
        update = {'supplier': 'A', 'price': 99000, 'days': 5}
        self.approve('record_quote', update, via='manual')
        self.approve('demo_receive_revision', self.reply, 409)
        self.assertIsNone(self.call(self.route + '/negotiation')['received'])
        self.assertEqual(self.call(self.route + '/quotes'), [update])
