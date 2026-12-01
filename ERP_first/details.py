"""Role-aware ERP document queries over a single SQLite read transaction."""
import re

from site_data import DomainError, delivery
from venfit_work import event_list, transfer_id


VENDORS = {
    'A': ('한결제어', 100000, 3),
    'B': ('세온산업', 120000, 4),
    'C': ('다온정밀', 104000, 7),
    'D': ('유진시스템', 90000, 6),
    'E': ('태원테크', 102000, 4),
    'F': ('정우산전', 110000, 5),
    'G': ('미래부품', 99000, 8),
    'H': ('신성기전', 108000, 5),
    'I': ('동우ENG', 98000, 9),
}


def doc_id(prefix, key):
    return f'{prefix}-{key:04d}'


def fetch_all(db, sql, params=()):
    return [dict(row) for row in db.execute(sql, params)]


def get_request(db, key):
    row = db.execute('SELECT * FROM requests WHERE id = ?', (key,)).fetchone()
    if row is None or row['status'] == 'deleted':
        raise DomainError('구매요청을 찾을 수 없습니다.', 404)
    return row


def order_data(row):
    return {**dict(row), 'id': doc_id('PO', row['request']), 'request': doc_id('PR', row['request']),
            'rfq': doc_id('RFQ', row['request']), 'total': row['price'] * row['quantity']}


def supplier_candidate(key, profile=None):
    name, price, days = VENDORS.get(key, (key, 110000, 7))
    if profile and profile['name']:
        name = profile['name']
    return dict(id=key, name=name, price=price, days=days, email=profile['email'] if profile else None)


def work_orders(db, *, job_id=None, code=None):
    return fetch_all(db, '''
        SELECT j.id, j.line, j.process, j.code, j.warehouse, j.need, j.manager AS owner,
               p.name AS project, p.site, m.name, m.spec, m.unit, i.stock,
               CASE WHEN i.stock < j.need THEN '자재 부족' ELSE '작업 준비' END AS status
        FROM work_orders j JOIN materials m ON m.code = j.code
        JOIN inventory i ON i.code = j.code AND i.warehouse = j.warehouse
        LEFT JOIN projects p ON p.id = j.project
        WHERE (? IS NULL OR j.id = ?) AND (? IS NULL OR j.code = ?)
        ORDER BY j.id
    ''', (job_id, job_id, code, code))


def request_data(db, row, jobs=None):
    if jobs is None:
        jobs = work_orders(db, job_id=row['job'])
    job = next(item for item in jobs if item['id'] == row['job'])
    transfer = db.execute('SELECT 1 FROM quote_transfers WHERE request=?', (row['id'],)).fetchone()
    sourcing = db.execute('''SELECT existing_count, notified, (SELECT count(*) FROM sourcing_candidates c
                              WHERE c.request = r.request) AS candidate_count
                              FROM sourcing_runs r WHERE r.request=?''', (row['id'],)).fetchone()
    return {**dict(row), 'id': doc_id('PR', row['id']), 'transfer': transfer_id(row['id']) if transfer else None,
            'sourcing': dict(sourcing) if sourcing else None,
            **{field: job[field] for field in
               ('name', 'need', 'stock', 'code', 'line', 'spec', 'unit', 'warehouse', 'project', 'site')}}


def inventory(db):
    return fetch_all(db, '''
        SELECT m.code, m.name, m.spec, m.unit, i.warehouse, i.stock
        FROM inventory i JOIN materials m ON m.code = i.code ORDER BY m.code, i.warehouse
    ''')


def with_catalog(db, requests):
    catalog = {}
    for row in db.execute('SELECT code, supplier, price, days FROM supplier_items ORDER BY supplier'):
        catalog.setdefault(row['code'], {})[row['supplier']] = {'price': row['price'], 'days': row['days']}
    result = []
    for request in requests:
        terms = catalog.get(request['code'], {})
        result.append({**request, 'catalog_suppliers': list(terms), 'catalog_terms': terms})
    return result


def approvals(db, key):
    return fetch_all(db, '''
        SELECT a.key, a.action, a.created, a.source, u.name AS actor FROM approvals a
        LEFT JOIN erp_users u ON u.id = a.actor WHERE a.request = ? ORDER BY a.rowid
    ''', (key,))


def first(rows, label):
    if not rows:
        raise DomainError(f'{label} 항목을 찾을 수 없습니다.', 404)
    return rows[0]


def receipts(db, *, order=None, receipt=None, material=None, job=None):
    conditions = []
    params = []
    for column, value in [('g.request', order), ('g.id', receipt), ('j.code', material), ('j.id', job)]:
        if value is not None:
            conditions.append(column + ' = ?')
            params.append(value)
    where = 'WHERE ' + ' AND '.join(conditions) if conditions else ''
    rows = fetch_all(db, f'''
        SELECT g.id, g.request, j.id AS job, j.code, m.name, m.spec, m.unit, j.warehouse,
               p.name AS project, p.site, g.quantity, g.created AS arrived,
               receiver.name AS receiver, inspector.name AS inspector, x.created AS inspected,
               x.accepted, x.rejected, x.reason
        FROM receipts g JOIN requests r ON r.id = g.request
        JOIN work_orders j ON j.id = r.job JOIN materials m ON m.code = j.code
        LEFT JOIN projects p ON p.id = j.project
        LEFT JOIN erp_users receiver ON receiver.id = g.actor
        LEFT JOIN inspections x ON x.receipt = g.id
        LEFT JOIN erp_users inspector ON inspector.id = x.actor
        {where} ORDER BY g.created DESC, g.id DESC
    ''', params)
    for row in rows:
        row.update(id=doc_id('GR', row['id']), order=doc_id('PO', row['request']),
                   request=doc_id('PR', row['request']), owner=row['receiver'],
                   status='검수 대기' if row['inspected'] is None else '검수 완료')
    return rows


def order_documents(db, role, *, key=None, supplier=None):
    rows = fetch_all(db, '''
        SELECT o.request, o.quantity, o.price, o.supplier, s.name AS supplier_name,
               o.created, o.promised, j.id AS job, j.code, j.warehouse,
               p.name AS project, p.site, m.name, m.spec, m.unit,
               (SELECT u.name FROM approvals a LEFT JOIN erp_users u ON u.id = a.actor
                WHERE a.request = o.request AND a.action = 'create_order' ORDER BY a.rowid LIMIT 1) AS owner
        FROM orders o JOIN requests r ON r.id = o.request JOIN work_orders j ON j.id = r.job
        JOIN materials m ON m.code = j.code JOIN suppliers s ON s.id = o.supplier
        LEFT JOIN projects p ON p.id = j.project
        WHERE (? IS NULL OR o.request = ?) AND (? IS NULL OR o.supplier = ?)
        ORDER BY o.created DESC, o.request DESC
    ''', (key, key, supplier, supplier))
    documents = []
    for row in rows:
        number = row['request']
        document = {field: row[field] for field in (
            'quantity', 'created', 'promised', 'job', 'code', 'warehouse', 'project', 'site',
            'name', 'spec', 'unit', 'owner')}
        document.update(id=doc_id('PO', number), request=doc_id('PR', number), delivery=delivery(db, number))
        if role == 'buyer':
            name = row['supplier_name'] or supplier_candidate(row['supplier'])['name']
            document.update(rfq=doc_id('RFQ', number), supplier=row['supplier'], supplier_name=name,
                            price=row['price'], total=row['price'] * row['quantity'])
        if key is not None:
            document['receipts'] = receipts(db, order=number)
        documents.append(document)
    return documents


def work_detail(db, key):
    job = first(work_orders(db, job_id=key), '작업지시')
    rows = db.execute("SELECT * FROM requests WHERE job = ? AND status != 'deleted' ORDER BY id DESC", (key,))
    job['requests'] = [request_data(db, row, [job]) for row in rows]
    job['receipts'] = receipts(db, job=key)
    return job


def material_detail(db, code):
    material = first(fetch_all(db, 'SELECT code, name, spec, unit FROM materials WHERE code = ?', (code,)), '품목')
    material['warehouses'] = fetch_all(db, 'SELECT warehouse, stock FROM inventory WHERE code = ? ORDER BY warehouse', (code,))
    material['jobs'] = work_orders(db, code=code)
    rows = db.execute("""SELECT r.* FROM requests r JOIN work_orders j ON j.id = r.job
                         WHERE j.code = ? AND r.status != 'deleted' ORDER BY r.id DESC""", (code,))
    material['requests'] = [request_data(db, row, material['jobs']) for row in rows]
    material['receipts'] = receipts(db, material=code)
    return material


def request_detail(db, key, role):
    record = get_request(db, key)
    doc = request_data(db, record)
    people = db.execute('''
        SELECT u.name AS owner, reviewer.name AS reviewer FROM requests r
        LEFT JOIN erp_users u ON u.id = r.actor LEFT JOIN erp_users reviewer ON reviewer.id = r.review_actor
        WHERE r.id = ?
    ''', (key,)).fetchone()
    doc.update(people)
    has_order = db.execute('SELECT 1 FROM orders WHERE request = ?', (key,)).fetchone()
    doc['order'] = doc_id('PO', key) if has_order else None
    doc['delivery'] = delivery(db, key) if has_order else None
    doc['erp_events'] = event_list(db, key) if doc['transfer'] else []
    if role == 'buyer':
        doc['rfq'] = doc_id('RFQ', key) if db.execute('SELECT 1 FROM rfqs WHERE request = ?', (key,)).fetchone() else None
        doc['approvals'] = approvals(db, key)
    return doc


def rfq_detail(db, key):
    doc = first(fetch_all(db, '''
        SELECT q.created, r.quantity, r.date, r.reason, r.kind, r.urgent, j.code, j.warehouse, m.name, m.spec, m.unit,
               p.name AS project, p.site, o.request AS order_key, o.supplier AS winner,
               (SELECT u.name FROM approvals a LEFT JOIN erp_users u ON u.id = a.actor
                WHERE a.request = q.request AND a.action = 'send_rfq' ORDER BY a.rowid LIMIT 1) AS owner
        FROM rfqs q JOIN requests r ON r.id = q.request JOIN work_orders j ON j.id = r.job
        JOIN materials m ON m.code = j.code LEFT JOIN projects p ON p.id = j.project
        LEFT JOIN orders o ON o.request = q.request WHERE q.request = ?
    ''', (key,)), '견적요청')
    doc.update(id=doc_id('RFQ', key), request=doc_id('PR', key),
               order=doc_id('PO', key) if doc.pop('order_key') is not None else None)
    winner = doc.pop('winner')
    transfer = db.execute('SELECT 1 FROM quote_transfers WHERE request=?', (key,)).fetchone()
    doc['transfer'] = transfer_id(key) if transfer else None
    doc['recipients'] = fetch_all(db, '''
        SELECT m.supplier, m.email, COALESCE(c.name,s.name) AS name, reply.received, c.id IS NOT NULL AS prospect
        FROM mail m LEFT JOIN suppliers s ON s.id = m.supplier
        LEFT JOIN sourcing_candidates c ON c.request=m.request AND c.id=m.supplier
        LEFT JOIN mail_replies reply ON reply.request = m.request AND reply.supplier = m.supplier
        WHERE m.request = ? ORDER BY m.supplier
    ''', (key,))
    for recipient in doc['recipients']:
        recipient['name'] = recipient['name'] or supplier_candidate(recipient['supplier'])['name']
        recipient['selected'] = recipient['supplier'] == winner
    return doc


def mail_detail(db, key, supplier):
    rfq = rfq_detail(db, key)
    recipient = first([row for row in rfq['recipients'] if row['supplier'] == supplier], '견적 발송')
    reply = db.execute('SELECT price, days, received FROM mail_replies WHERE request = ? AND supplier = ?',
                       (key, supplier)).fetchone()
    return {**recipient, 'rfq': rfq['id'], 'request': rfq['request'], 'created': rfq['created'],
            'project': rfq['project'], 'owner': rfq['owner'], 'site': rfq['site'], 'order': rfq['order'], 'transfer': rfq['transfer'],
            'reply': dict(reply) if reply else None,
            'subject': f"[{'수리 가능 여부·견적 요청' if rfq['kind'] == 'repair' else '견적 요청'}] {rfq['id']} · {rfq['name']}",
            'body': f"{rfq['name']} ({rfq['spec']}) {rfq['quantity']}{rfq['unit']}의 "
                    f"{'수리 가능 여부와 견적' if rfq['kind'] == 'repair' else '구매 견적'}을 요청합니다. "
                    f"희망 일정 {'ASAP' if rfq['urgent'] else rfq['date']} 기준 단가와 예상 소요 일정을 회신해 주세요."}


def supplier_detail(db, key):
    contact = first(fetch_all(db, 'SELECT id, name, email, contact, terms FROM suppliers WHERE id = ?', (key,)), '거래처')
    contact['name'] = contact['name'] or supplier_candidate(key)['name']
    orders = order_documents(db, 'buyer', supplier=key)
    catalog = fetch_all(db, '''
        SELECT m.code, m.name, m.spec, m.unit FROM supplier_items i JOIN materials m ON m.code = i.code
        WHERE i.supplier = ? ORDER BY m.code
    ''', (key,))
    items = {item['code']: {**item, 'price': None, 'last_trade': None} for item in catalog}
    on_time = assessed = rejected = 0
    for order in orders:
        item = items.setdefault(order['code'], {k: order[k] for k in ('code', 'name', 'spec', 'unit')})
        if item.get('price') is None:
            item.update(price=order['price'], last_trade=order['created'])
        movement = order['delivery']
        rejected += movement['rejected']
        if movement['accepted'] == order['quantity'] and order['promised']:
            latest = db.execute('''
                SELECT MAX(date(g.created)) FROM receipts g JOIN inspections x ON x.receipt = g.id
                WHERE g.request = ? AND x.accepted > 0
            ''', (int(order['id'][3:]),)).fetchone()[0]
            if latest:
                assessed += 1
                on_time += latest <= order['promised']
    rfqs = fetch_all(db, '''
        SELECT m.request, r.created FROM mail m JOIN rfqs r ON r.request = m.request
        WHERE m.supplier = ? ORDER BY r.created DESC, r.request DESC
    ''', (key,))
    for rfq in rfqs:
        rfq.update(id=doc_id('RFQ', rfq['request']), request=doc_id('PR', rfq['request']))
    return {**contact, 'materials': list(items.values()), 'orders': orders, 'rfqs': rfqs,
            'performance': {'orders': len(orders), 'on_time': on_time, 'assessed': assessed, 'rejected': rejected,
                            'last_trade': orders[0]['created'] if orders else None}}


DOC_NUMBER = r'[0-9]{4,10}'
SUPPLIER_ID = r'(?:[A-I]|VEN-[A-F0-9]{8})'


def read_document(db, path, role):
    if path == '/api/receiving':
        return {'orders': order_documents(db, role), 'receipts': receipts(db)}
    if role != 'buyer' and path.startswith(('/api/orders/', '/api/rfqs/', '/api/suppliers/')):
        raise DomainError('현재 계정에서 사용할 수 없는 작업입니다.', 403)
    route = re.fullmatch(r'/api/(work-orders|materials)/([A-Za-z0-9-]+)', path)
    if route:
        return work_detail(db, route[2]) if route[1] == 'work-orders' else material_detail(db, route[2])
    route = re.fullmatch(rf'/api/suppliers/({SUPPLIER_ID})', path)
    if route:
        return supplier_detail(db, route[1])
    route = re.fullmatch(rf'/api/rfqs/RFQ-({DOC_NUMBER})/mail/({SUPPLIER_ID}|EXT-[A-Z]+)', path)
    if route:
        return mail_detail(db, int(route[1]), route[2])
    route = re.fullmatch(rf'/api/rfqs/RFQ-({DOC_NUMBER})', path)
    if route:
        return rfq_detail(db, int(route[1]))
    route = re.fullmatch(rf'/api/(orders|receiving)/PO-({DOC_NUMBER})', path)
    if route:
        return first(order_documents(db, role, key=int(route[2])), '발주')
    route = re.fullmatch(rf'/api/receipts/GR-({DOC_NUMBER})', path)
    if route:
        return first(receipts(db, receipt=int(route[1])), '입고')
    route = re.fullmatch(rf'/api/requests/PR-({DOC_NUMBER})', path)
    if route:
        return request_detail(db, int(route[1]), role)
    raise DomainError('요청 경로를 찾을 수 없습니다.', 404)
