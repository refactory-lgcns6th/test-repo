import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import legal


class LegalTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        self.cache = self.path / 'cache' / 'embeddings.json'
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
        settings = {
            'GEMINI_API_KEY': 'unit-test',
            'GEMINI_EMBEDDING_MODEL': 'gemini-embedding-001',
            'GEMINI_EMBEDDING_DIMENSIONS': '128',
            'GEMINI_LEGAL_CACHE_PATH': str(self.cache),
        }
        environment = patch.dict('os.environ', settings, clear=True)
        environment.start()
        self.addCleanup(environment.stop)
        corpus = patch.object(legal, 'CORPUS_PATH', self.path)
        corpus.start()
        self.addCleanup(corpus.stop)

    @staticmethod
    def generation(citations):
        reply = {'status': 'answered', 'answer': '근거가 있는 설명이에요.', 'citations': citations}
        return {'candidates': [{'finishReason': 'STOP', 'content': {'parts': [{'text': json.dumps(reply)}]}}]}

    def test_unknown_trade_and_price_do_not_call_model_or_propose_draft(self):
        with patch.object(legal, '_post') as post:
            reply = legal.negotiate({'item': '스위치', 'price': 12000, 'quantity': 1, 'days': 3}, {})
        post.assert_not_called()
        self.assertEqual(reply['status'], 'needs_info')
        self.assertGreaterEqual(len(reply['questions']), 2)
        self.assertFalse(reply.get('suggested_draft'))

    def test_model_citations_all_return_and_links_use_corpus(self):
        citations = [{'id': key, 'paragraph': 1, 'url': 'https://example.test'} for key, *_ in self.corpus]
        with patch.object(legal, '_vectors', return_value={}), patch.object(legal, '_post', return_value=self.generation(citations)):
            reply = legal.ask('하도급법의 적용 범위, 서면, 단가 인하와 감액을 알려줘')
        self.assertEqual(reply['status'], 'answered')
        self.assertEqual(len(reply['sources']), 4)
        self.assertTrue(all(source['url'].startswith('https://www.law.go.kr/') for source in reply['sources']))
        self.assertEqual(reply['sources'][0]['excerpt'], self.corpus[0][2])

    def test_hallucinated_reference_invalidates_generated_answer(self):
        citations = [{'id': 'deducted', 'paragraph': 101}]
        with patch.object(legal, '_vectors', return_value={}), patch.object(legal, '_post', return_value=self.generation(citations)):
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
        with patch.dict('os.environ', {'GEMINI_API_KEY': ''}):
            reply = legal.negotiate({'item': '스위치', 'price': 12000, 'quantity': 1, 'days': 3}, facts)
        self.assertEqual(reply['status'], 'unavailable')
        self.assertEqual(reply['sources'][0]['id'], 'deducted')
        self.assertTrue(reply.get('issues'))
        self.assertFalse(reply.get('suggested_draft'))

    def test_embedding_cache_reuses_index_and_uses_requested_dimensions(self):
        calls = []
        embedding = {'values': [1.0] * 128}

        def api(config, model, method, payload, deadline, *, cap=None):
            calls.append((model, method, payload))
            if method == 'batchEmbedContents':
                return {'embeddings': [embedding for _ in payload['requests']]}
            if method == 'embedContent':
                return {'embedding': embedding}
            return self.generation([{'id': 'written', 'paragraph': 1}])

        with patch.object(legal, '_post', side_effect=api):
            for _ in range(2):
                reply = legal.ask('하도급법 서면 발급')
                self.assertEqual(reply['status'], 'answered')
        self.assertEqual([call[1] for call in calls].count('batchEmbedContents'), 1)
        self.assertEqual([call[1] for call in calls].count('embedContent'), 2)
        self.assertTrue(self.cache.is_file())
        for _, method, payload in calls:
            if method == 'embedContent':
                self.assertEqual(payload['outputDimensionality'], 128)
