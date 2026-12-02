import json
from contextlib import closing
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import legal
import server


class LegalTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        self.corpus = [
            ('scope', '하도급법 제2조', '하도급거래의 범위와 원사업자 요건을 정한다.', ['하도급법', '거래의 범위', '수리위탁']),
            ('written', '하도급법 제3조', '위탁할 때 서면을 발급한다.', ['하도급법', '서면', '계약서']),
            ('pricing', '하도급법 제4조', '부당한 방법으로 하도급대금을 결정해서는 안 된다.', ['하도급법', '단가 인하', '협상']),
            ('deducted', '하도급법 제11조', '제조 등의 위탁을 할 때 정한 하도급대금을 감액하여서는 아니 된다.', ['하도급법', '감액', '협상']),
        ]
        sources = []
        for key, title, body, keywords in self.corpus:
            name = key + '.md'
            (self.path / name).write_text(body, encoding='utf-8')
            sources.append({
                'id': key, 'title': title, 'kind': '법률', 'date': '2026-10-02',
                'url': f'https://www.law.go.kr/lsInfoP.do?joNo={key}',
                'file': name, 'keywords': keywords,
            })
        (self.path / 'index.json').write_text(json.dumps(sources, ensure_ascii=False), encoding='utf-8')
        settings = {'ANTHROPIC_API_KEY': 'unit-test'}
        environment = patch.dict('os.environ', settings, clear=True)
        environment.start()
        self.addCleanup(environment.stop)
        corpus = patch.object(legal, 'CORPUS_PATH', self.path)
        corpus.start()
        self.addCleanup(corpus.stop)

    @staticmethod
    def generation(citations):
        reply = {'status': 'answered', 'answer': '근거가 있는 설명이에요.', 'citations': citations}
        return {'stop_reason': 'end_turn', 'content': [{'type': 'text', 'text': json.dumps(reply)}]}

    def test_unknown_trade_and_price_do_not_call_model_or_propose_draft(self):
        with patch.object(legal, '_post') as post:
            reply = legal.negotiate({'item': '스위치', 'price': 12000, 'quantity': 1, 'days': 3}, {})
        post.assert_not_called()
        self.assertEqual(reply['status'], 'needs_info')
        self.assertGreaterEqual(len(reply['questions']), 2)
        self.assertFalse(reply.get('suggested_draft'))

    def test_model_citations_all_return_and_links_use_corpus(self):
        citations = [{'id': key, 'paragraph': 1, 'url': 'https://example.test'} for key, *_ in self.corpus]
        with patch.object(legal, '_post', return_value=self.generation(citations)):
            reply = legal.ask('하도급법의 적용 범위, 서면, 단가 인하와 감액을 알려줘')
        self.assertEqual(reply['status'], 'answered')
        self.assertEqual(len(reply['sources']), 4)
        self.assertTrue(all(source['url'].startswith('https://www.law.go.kr/') for source in reply['sources']))
        self.assertEqual(reply['sources'][0]['excerpt'], self.corpus[0][2])

    def test_hallucinated_reference_invalidates_generated_answer(self):
        citations = [{'id': 'deducted', 'paragraph': 101}]
        with patch.object(legal, '_post', return_value=self.generation(citations)):
            reply = legal.ask('하도급법 제11조 감액')
        self.assertEqual(reply['status'], 'insufficient')
        self.assertNotIn('근거가 있는 설명이에요.', reply['answer'])
        self.assertEqual(reply['sources'][0]['id'], 'deducted')

    def test_past_contract_does_not_use_current_extract_as_its_evidence(self):
        with patch.object(legal, '_post') as post:
            reply = legal.ask('2024년에 체결한 제조 계약에 적용되던 하도급법 감액 조항은?')
        post.assert_not_called()
        self.assertEqual(reply['status'], 'insufficient')
        self.assertEqual(reply['sources'], [])

    def test_unavailable_service_returns_local_evidence_for_quote(self):
        facts = {'trade_type': 'manufacturing', 'price_status': 'agreed', 'reason': '조정 제안'}
        with patch.dict('os.environ', {'ANTHROPIC_API_KEY': ''}):
            reply = legal.negotiate({'item': '스위치', 'price': 12000, 'quantity': 1, 'days': 3}, facts)
        self.assertEqual(reply['status'], 'unavailable')
        self.assertEqual(reply['sources'][0]['id'], 'deducted')
        self.assertTrue(reply.get('issues'))
        self.assertFalse(reply.get('suggested_draft'))

    def test_claude_messages_request_includes_ranked_evidence_and_schema(self):
        response = self.generation([{'id': 'written', 'paragraph': 1}])
        with patch.object(legal, 'urlopen', return_value=BytesIO(json.dumps(response).encode())) as post:
            reply = legal.ask('하도급법 서면 발급')
        self.assertEqual(reply['status'], 'answered')
        post.assert_called_once()
        request = post.call_args.args[0]
        self.assertEqual(request.full_url, 'https://api.anthropic.com/v1/messages')
        self.assertEqual(request.get_header('Authorization'), 'Bearer unit-test')
        payload = json.loads(request.data)
        self.assertEqual(payload['model'], 'claude-haiku-5-5')
        self.assertEqual(payload['output_config']['format']['type'], 'json_schema')
        evidence = json.loads(payload['messages'][0]['content'])['evidence']
        self.assertEqual(evidence[0]['id'], 'written')
        self.assertEqual(evidence[0]['paragraphs'][0]['text'], self.corpus[1][2])

    def test_truncated_claude_response_does_not_display_answer(self):
        response = self.generation([{'id': 'written', 'paragraph': 1}])
        response['stop_reason'] = 'max_tokens'
        with patch.object(legal, '_post', return_value=response):
            reply = legal.ask('하도급법 서면 발급')
        self.assertEqual(reply['status'], 'insufficient')

    def test_setup_prepares_demo_and_reuses_existing_data(self):
        database = self.path / 'demo.sqlite3'

        with patch('sys.argv', ['server.py', '--setup', '--db', str(database)]), \
                patch.dict('os.environ', {'ANTHROPIC_API_KEY': ''}), \
                patch.object(server, 'ThreadingHTTPServer') as http, patch.object(legal, 'urlopen') as post:
            server.main()
            with closing(server.db_connect(database)) as db, db:
                self.assertEqual(db.execute('SELECT count(*) FROM erp_users').fetchone()[0], 5)
                self.assertGreater(db.execute('SELECT count(*) FROM quotes').fetchone()[0], 0)
                db.execute("UPDATE requests SET reason='보존할 편집 내용' WHERE id=1")
            server.main()
            with closing(server.db_connect(database)) as db:
                self.assertEqual(db.execute('SELECT reason FROM requests WHERE id=1').fetchone()[0], '보존할 편집 내용')
            http.assert_not_called()
            post.assert_not_called()
