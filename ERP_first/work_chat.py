"""Interpret buyer messages and resolve them against server-side work state."""
import details
import rfq_work


ACTIONS = ['list', 'open', 'status', 'search', 'draft', 'review_send', 'compare', 'review_transfer', 'confirm', 'clarify']
NEXT_STEPS = {
    'review': '구매요청을 검토한다.',
    'select': '기존 거래 실적을 확인하고 이번 요청을 보낼 업체를 고른다. 견적요청은 발송 전이다.',
    'draft-rfq': '선택한 업체의 견적요청 초안 작성을 이어간다.',
    'approve-rfq': '저장된 메일의 수신자와 본문을 확인하고 발송을 승인한다.',
    'quote-entry': '업체별 회신과 견적 입력 상태를 확인한다.',
    'compare': '최신 견적을 비교하고 선택한 한 건을 ERP로 전송 승인한다.',
    'receipt': '발급된 QT와 ERP 인계 상태를 확인한다.',
}


def interpret(message, active, work, vendors, draft):
    return rfq_work.structured(
        '벤핏 구매 담당자 Work에서 입력의 의도와 대상을 분류한다. 제공한 PR과 업체 ID만 사용한다. '
        '현재 열린 PR을 대상으로 보아도 되지만 같은 품목의 여러 PR 중 하나를 추측하지 않는다. '
        '업체를 특정하지 않으면 suppliers는 빈 목록이다. 단순 동의는 confirm이다. '
        'review_send와 review_transfer는 승인 화면을 여는 동작이다. '
        'status이면 제공한 workflow_stage와 next_step의 사실만 짧게 말한다. 업체 확인이나 메일 발송 전에는 '
        '견적 회신이 있다고 말하지 않는다. PR 번호와 단계명은 화면이 표시하므로 answer에서는 반복하지 않는다.',
        {'message': message, 'active_request': active, 'requests': work, 'vendors': vendors, 'draft': draft},
        {'type': 'object', 'properties': {
            'intent': {'type': 'string', 'enum': ACTIONS}, 'request': {'type': ['string', 'null']},
            'suppliers': {'type': 'array', 'items': {'type': 'string'}}, 'answer': {'type': 'string'},
        }, 'required': ['intent', 'request', 'suppliers', 'answer'], 'additionalProperties': False},
    )


def resolve(db, active, reading, *, confirmation):
    intent = 'confirm' if confirmation else reading.get('intent')
    if intent == 'list':
        return {'action': 'list'}
    request = reading.get('request') if not confirmation else active
    request = request or active
    if not isinstance(request, str) or not request.startswith('PR-') or not request[3:].isascii() or not request[3:].isdigit() or len(request) > 13:
        return {'action': 'clarify', 'answer': '어느 구매요청을 확인할까요? PR 번호를 알려 주세요.'}
    row = details.get_request(db, int(request[3:]))
    summary = details.request_data(db, row)
    request = summary['id']
    if intent == 'status':
        answer = reading.get('answer')
        return {'action': 'status', 'answer': f"{request} · {summary['workflow_stage']}"
                + (f"\n{answer}" if isinstance(answer, str) and 0 < len(answer) <= 300 else '')}
    if intent == 'open':
        return {'action': 'open', 'request': request}
    if row['status'] in ('submitted', 'reviewed') and intent == 'search':
        return {'action': 'search', 'request': request}
    if row['status'] in ('submitted', 'reviewed') and intent in ('draft', 'confirm', 'review_send'):
        draft = rfq_work.public_draft(db, row, rfq_work.latest(db, row['id']))
        if draft and draft['state'] == 'ready' and intent in ('confirm', 'review_send'):
            if len(draft['recipients']) == 1 or intent == 'review_send':
                return {'action': 'review_send', 'request': request}
            targets = draft['recipients']
        else:
            sourcing = details.sourcing_result(db, row['id'])
            targets = sourcing['existing_suppliers'] + sourcing['candidates']
            ids = reading.get('suppliers') if intent == 'draft' else []
            allowed = {vendor['id'] for vendor in targets}
            if row['status'] == 'reviewed' and isinstance(ids, list) and ids and all(
                    isinstance(vendor, str) and vendor in allowed for vendor in ids):
                return {'action': 'draft', 'request': request, 'suppliers': ids}
        names = ', '.join(vendor['name'] for vendor in targets)
        if names:
            return {'action': 'clarify', 'answer': f'{request}에서 어느 업체의 견적요청을 진행할까요? {names}'}
    if row['status'] == 'quoted' and not summary['transfer']:
        if intent == 'compare' or intent == 'review_transfer':
            return {'action': 'compare', 'request': request}
        if intent == 'confirm':
            comparison = details.compare_quotes(db, row)
            if len(comparison['quotes']) == 1:
                return {'action': 'compare', 'request': request}
            names = ', '.join(quote['name'] for quote in comparison['quotes'])
            if names:
                return {'action': 'clarify', 'answer': f'{request}의 어느 견적을 확인할까요? {names}'}
    return {'action': 'clarify', 'answer': f'{request}에서 어떤 작업을 할까요? 화면에서 현재 진행 단계를 확인할 수 있어요.'}
