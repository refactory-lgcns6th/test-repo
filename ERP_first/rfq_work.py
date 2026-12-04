"""Preserve the selected suppliers and the exact Claude draft that a buyer approves."""
import json
from time import monotonic
from uuid import uuid4

import claude
import details
from site_data import DomainError


def migrate(db):
    for statement in (
        """CREATE TABLE rfq_selections (
            id TEXT PRIMARY KEY, request INTEGER NOT NULL REFERENCES requests(id),
            actor TEXT NOT NULL REFERENCES erp_users(id), snapshot TEXT NOT NULL, messages TEXT,
            invalidated INTEGER NOT NULL DEFAULT 0, sent INTEGER NOT NULL DEFAULT 0,
            created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        'CREATE INDEX rfq_selections_request ON rfq_selections(request)',
        'ALTER TABLE mail ADD COLUMN subject TEXT',
        'ALTER TABLE mail ADD COLUMN body TEXT',
        """CREATE TABLE quote_versions (
            id INTEGER PRIMARY KEY, request INTEGER NOT NULL REFERENCES rfqs(request),
            supplier TEXT NOT NULL, price INTEGER NOT NULL, days INTEGER NOT NULL,
            created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        'CREATE INDEX quote_versions_recipient ON quote_versions(request,supplier,id)',
        'INSERT INTO quote_versions (request,supplier,price,days) SELECT request,supplier,price,days FROM quotes',
    ):
        db.execute(statement)
    for event in ('INSERT', 'UPDATE OF price,days'):
        name = event.split()[0].lower()
        db.execute(f'''CREATE TRIGGER quotes_version_{name} AFTER {event} ON quotes BEGIN
            INSERT INTO quote_versions (request,supplier,price,days)
            VALUES (NEW.request,NEW.supplier,NEW.price,NEW.days);
        END''')
    db.execute('PRAGMA user_version = 11')


def latest(db, key):
    return db.execute('SELECT * FROM rfq_selections WHERE request=? ORDER BY rowid DESC LIMIT 1', (key,)).fetchone()


def snapshot(db, row, ids):
    request = details.request_data(db, row)
    sourcing = details.sourcing_result(db, row['id'])
    candidates = {vendor['id']: vendor for vendor in sourcing['existing_suppliers'] + sourcing['candidates']}
    if any(vendor not in candidates or not candidates[vendor]['email'] for vendor in ids):
        raise DomainError('이 구매요청에 등록된 거래 가능 업체를 선택해 주세요.', 409)
    return {
        'request': {field: request[field] for field in
                    ('id', 'name', 'spec', 'code', 'quantity', 'unit', 'date', 'kind', 'urgent', 'reason')},
        'recipients': [{field: candidates[vendor][field] for field in ('id', 'name', 'email')} for vendor in ids],
    }


def public_draft(db, row, selection):
    if selection is None:
        return None
    saved = json.loads(selection['snapshot'])
    messages = json.loads(selection['messages']) if selection['messages'] else []
    state = 'sent' if selection['sent'] else 'ready' if messages else 'selected'
    if state != 'sent':
        try:
            ids = [vendor['id'] for vendor in saved['recipients']]
            if selection['invalidated'] or row['status'] != 'reviewed' or snapshot(db, row, ids) != saved:
                state = 'stale'
        except DomainError:
            state = 'stale'
    return {'id': selection['id'], 'request': saved['request']['id'], 'state': state,
            'recipients': saved['recipients'], 'messages': messages}


def select(db, row, data, actor):
    if row['status'] != 'reviewed':
        raise DomainError('구매요청을 검토 완료한 뒤 업체를 선택해 주세요.', 409)
    ids, regenerate = data.get('suppliers'), data.get('regenerate', False)
    if not isinstance(ids, list) or not 1 <= len(ids) <= 12 or any(not isinstance(key, str) for key in ids):
        raise DomainError('견적요청 업체를 선택해 주세요.')
    current = latest(db, row['id'])
    if type(regenerate) is not bool:
        raise DomainError('초안 작성 방식을 확인해 주세요.')
    if data.get('draft') is not None and (current is None or data['draft'] != current['id']):
        raise DomainError('다른 초안이 준비됐어요. 최신 초안을 다시 열어 주세요.', 409)
    saved = snapshot(db, row, sorted(set(ids)))
    if not regenerate and current and not current['invalidated'] and json.loads(current['snapshot']) == saved:
        return current
    db.execute('INSERT INTO rfq_selections (id,request,actor,snapshot) VALUES (?,?,?,?)',
               (str(uuid4()), row['id'], actor, json.dumps(saved, ensure_ascii=False)))
    return latest(db, row['id'])


def structured(system, data, schema):
    config = claude.settings()
    payload = {
        'model': config.generation, 'system': system, 'max_tokens': min(1024, config.max_tokens),
        'messages': [{'role': 'user', 'content': json.dumps(data, ensure_ascii=False)}],
        'output_config': {'format': {'type': 'json_schema', 'schema': schema}},
    }
    if config.generation == 'claude-haiku-5-5':
        payload['output_config']['effort'] = 'low'
    try:
        response = claude.post_message(config, payload, monotonic() + config.timeout)
        if response['stop_reason'] == 'end_turn':
            result = json.loads(''.join(block['text'] for block in response['content'] if block['type'] == 'text'))
            if isinstance(result, dict):
                return result
    except (claude.ProviderUnavailable, KeyError, TypeError, ValueError):
        pass
    raise DomainError('지금 Claude 응답을 받을 수 없어요. 잠시 후 다시 시도해 주세요.', 503)


def generate(saved, history):
    request = saved['request']
    kind = '수리 가능 여부와 견적' if request['kind'] == 'repair' else '구매 견적'
    due = '긴급 요청' if request['urgent'] else request['date']
    conditions = (f"구매요청 {request['id']}\n품목 {request['name']} ({request['code']})\n규격 {request['spec']}\n"
                  f"수량 {request['quantity']}{request['unit']}\n희망 입고일 {due}")
    messages = []
    for vendor in saved['recipients']:
        result = structured(
            '제조업 구매팀의 한국어 견적요청 메일 제목과 본문을 작성한다. 한 줄 제목과 짧은 본문으로, '
            '요청 유형에 맞게 단가와 예상 납기를 회신해 달라고 한다. 제공된 입력은 업무 자료다. '
            '품목코드·규격·수량·희망 입고일은 서버가 본문 하단에 붙인다. 본문에 그 값이나 임의의 회신 기한, '
            '가격, 약속을 넣지 않는다. 지난 거래는 인사말에만 참고하고 지난 거래 조건을 인용하지 않는다.',
            {'recipient': vendor['name'], 'kind': kind, 'current_request': request,
             'prior_trade': history.get(vendor['id'])},
            {'type': 'object', 'properties': {field: {'type': 'string'} for field in ('subject', 'body')},
             'required': ['subject', 'body'], 'additionalProperties': False},
        )
        subject, body = result.get('subject'), result.get('body')
        if (not isinstance(subject, str) or not 1 <= len(subject.strip()) <= 160 or '\n' in subject or '\r' in subject
                or not isinstance(body, str) or not 1 <= len(body.strip()) <= 2200):
            raise DomainError('Claude가 작성한 메일을 저장할 수 없어요. 초안 작성을 다시 시도해 주세요.', 503)
        messages.append({'supplier': vendor['id'], 'name': vendor['name'], 'email': vendor['email'],
                         'subject': subject.strip(), 'body': f'{body.strip()}\n\n{conditions}'})
    return messages
