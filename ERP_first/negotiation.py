"""One buyer-approved negotiation and one simulated supplier reply per purchase request."""
from site_data import DomainError


def get_round(db, request):
    row = db.execute('''SELECT 1 AS round, supplier, body, original_price, original_days, sent,
                               received, revised_price, revised_days
                        FROM negotiation_rounds WHERE request=?''', (request,)).fetchone()
    return dict(row) if row else None


def send(db, request, details):
    supplier, body, snapshot = (details.get(key) for key in ('supplier', 'body', 'quote'))
    if not isinstance(supplier, str) or not isinstance(body, str) or not 1 <= len(body.strip()) <= 2000:
        raise DomainError('협상할 업체와 발송할 메일 문구를 확인하세요.')
    if get_round(db, request):
        raise DomainError('이 구매요청의 협상 메일은 이미 발송했습니다.', 409)
    quote = db.execute('SELECT price, days FROM quotes WHERE request=? AND supplier=?',
                       (request, supplier)).fetchone()
    if (quote is None or not isinstance(snapshot, dict)
            or any(type(snapshot.get(key)) is not int for key in ('price', 'days'))
            or snapshot != dict(quote)):
        raise DomainError('저장된 견적을 다시 비교하고 협상 문구를 확인하세요.', 409)
    db.execute('''INSERT INTO negotiation_rounds (request, supplier, body, original_price, original_days)
                  VALUES (?, ?, ?, ?, ?)''', (request, supplier, body.strip(), quote['price'], quote['days']))
    return get_round(db, request)


def receive(db, request, details):
    sent = get_round(db, request)
    if (not sent or details.get('supplier') != sent['supplier']
            or type(details.get('round')) is not int or details['round'] != sent['round']):
        raise DomainError('승인해 발송한 협상 메일을 선택하세요.', 409)
    if sent['received']:
        return {'received': 0}
    price, days = sent['original_price'], sent['original_days']
    # The demo supplier offers a 3% discount and delivery one day earlier.
    revised_price, revised_days = max(1, (price * 97 + 50) // 100), max(1, days - 1)
    changed = db.execute('''UPDATE quotes SET price=?, days=?
                            WHERE request=? AND supplier=? AND price=? AND days=?''',
                         (revised_price, revised_days, request, sent['supplier'], price, days)).rowcount
    if not changed:
        raise DomainError('협상 발송 후 견적이 변경됐습니다. 현재 견적을 다시 확인하세요.', 409)
    db.execute('''UPDATE negotiation_rounds SET received=CURRENT_TIMESTAMP, revised_price=?, revised_days=?
                  WHERE request=?''', (revised_price, revised_days, request))
    return {'received': 1}
