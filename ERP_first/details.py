"""Role-aware ERP document queries over a single SQLite read transaction."""
import json
import re
from datetime import date, timedelta

from site_data import DomainError, VENDORS, delivery
from venfit_work import event_list, transfer_id


def doc_id(prefix, key):
    return f'{prefix}-{key:04d}'


def fetch_all(db, sql, params=()):
    return [dict(row) for row in db.execute(sql, params)]


def get_request(db, key):
    row = db.execute('SELECT * FROM requests WHERE id = ?', (key,)).fetchone()
    if row is None or row['status'] == 'deleted':
        raise DomainError('구매요청을 찾을 수 없습니다.', 404)
    return row


def check_request_owner(row, role, actor):
    if role == 'operator' and (not actor or row['actor'] != actor):
        raise DomainError('본인이 접수한 요청만 확인할 수 있습니다.', 403)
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
        SELECT j.id, j.line, j.process, j.code, j.warehouse, j.need, j.manager AS owner, j.archived,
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
    sourcing = db.execute('''SELECT existing_count, existing_state, new_checked_at, notified, (SELECT count(*) FROM sourcing_candidates c
                              WHERE c.request = r.request) AS candidate_count
                              FROM sourcing_runs r WHERE r.request=?''', (row['id'],)).fetchone()
    if transfer:
        stage, next_action = 'ERP 전송 완료', 'receipt'
    elif row['status'] == 'ordered':
        stage, next_action = '발주 완료', 'order'
    elif row['status'] == 'quoted':
        saved, received = db.execute('''SELECT EXISTS(SELECT 1 FROM quotes WHERE request=?),
                                            EXISTS(SELECT 1 FROM mail_replies WHERE request=?)''', (row['id'], row['id'])).fetchone()
        stage = '비교·협상' if saved or received else '견적 회신 대기'
        next_action = 'compare' if saved else 'quote-entry'
    elif row['status'] == 'reviewed' or (sourcing and sourcing['new_checked_at']):
        stage = '업체 확인'
        next_action = 'select' if row['status'] == 'reviewed' else 'review'
        if row['status'] == 'reviewed':
            selection = db.execute('''SELECT messages IS NOT NULL AS ready, invalidated FROM rfq_selections
                WHERE request=? ORDER BY rowid DESC LIMIT 1''', (row['id'],)).fetchone()
            if selection and not selection['invalidated']:
                stage, next_action = ('발송 승인 대기', 'approve-rfq') if selection['ready'] else ('초안 작성 대기', 'draft-rfq')
    else:
        stage, next_action = '접수', 'review'
    requester = db.execute('SELECT name, department FROM erp_users WHERE id=?', (row['actor'],)).fetchone()
    return {**dict(row), 'workflow_stage': stage, 'next_action': next_action, 'id': doc_id('PR', row['id']), 'transfer': transfer_id(row['id']) if transfer else None,
            'requester': requester['name'] if requester else None, 'department': requester['department'] if requester else None,
            'sourcing': dict(sourcing) if sourcing else None,
            **{field: job[field] for field in
               ('name', 'need', 'stock', 'code', 'line', 'spec', 'unit', 'warehouse', 'project', 'site')}}


def existing_supplier_performance(db, code):
    existing = []
    for terms in db.execute('SELECT supplier, price, days FROM supplier_items WHERE code=? ORDER BY supplier', (code,)):
        vendor = supplier_detail(db, terms['supplier'], material=code)
        last_order = vendor['orders'][0] if vendor['orders'] else None
        receipts = last_order['receipts'] if last_order else []
        last_trade = ({field: last_order[field] for field in ('created', 'quantity', 'price', 'promised')}
                      if last_order else None)
        existing.append({'id': vendor['id'], 'name': vendor['name'], 'email': vendor['email'],
                         'metadata': vendor['metadata'], 'price': terms['price'], 'days': terms['days'],
                         'performance': vendor['performance'],
                         'last_trade': last_trade,
                         'last_order': last_order['id'] if last_order else None,
                         'last_receipt': receipts[0]['id'] if receipts else None})
    return existing


def sourcing_result(db, key):
    run = dict(db.execute('''SELECT w.code, s.checked, s.new_checked_at, s.notified, s.existing_state,
        s.existing_checked_at, s.existing_snapshot FROM requests r
        JOIN work_orders w ON w.id=r.job LEFT JOIN sourcing_runs s ON s.request=r.id WHERE r.id=?''', (key,)).fetchone())
    snapshot = run.pop('existing_snapshot')
    if snapshot is not None:
        existing = json.loads(snapshot)
    elif run['existing_state'] is None:
        existing = existing_supplier_performance(db, run['code'])
    else:
        existing = []
    contacts = {row['id']: row for row in db.execute('''SELECT s.id,s.name,s.email,s.metadata FROM suppliers s
        JOIN supplier_items i ON i.supplier=s.id WHERE i.code=?''', (run['code'],))}
    available = []
    for vendor in existing:
        contact = contacts.get(vendor['id'])
        if contact is None:
            continue
        metadata = json.loads(contact['metadata'])
        if metadata.get('sales_status', '영업 중') != '영업 중' or metadata.get('trade_status', '거래 가능') != '거래 가능':
            continue
        vendor.update(name=contact['name'] or vendor['name'], email=contact['email'], metadata=metadata,
                      trade_status='거래 가능')
        available.append(vendor)
    available.sort(key=lambda vendor: vendor['performance']['last_trade'] or '', reverse=True)
    candidates = fetch_all(db, '''SELECT id, name, email, business, reason, metadata
        FROM sourcing_candidates WHERE request=? ORDER BY id''', (key,))
    for candidate in candidates:
        candidate['metadata'] = json.loads(candidate['metadata'])
    return {**run, 'existing_count': len(available), 'existing_suppliers': available, 'candidates': candidates}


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


def order_documents(db, role, *, key=None, supplier=None, material=None):
    rows = fetch_all(db, '''
        SELECT o.request, o.quantity, o.price, o.supplier, s.name AS supplier_name,
               o.created, o.promised, j.id AS job, j.code, j.warehouse,
               p.name AS project, p.site, m.name, m.spec, m.unit,
               (SELECT u.name FROM approvals a LEFT JOIN erp_users u ON u.id = a.actor
                WHERE a.request = o.request AND a.action = 'create_order' ORDER BY a.rowid LIMIT 1) AS owner
        FROM orders o JOIN requests r ON r.id = o.request JOIN work_orders j ON j.id = r.job
        JOIN materials m ON m.code = j.code JOIN suppliers s ON s.id = o.supplier
        LEFT JOIN projects p ON p.id = j.project
        WHERE (? IS NULL OR o.request = ?) AND (? IS NULL OR o.supplier = ?) AND (? IS NULL OR j.code = ?)
        ORDER BY o.created DESC, o.request DESC
    ''', (key, key, supplier, supplier, material, material))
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
        if key is not None or material is not None:
            document['receipts'] = receipts(db, order=number)
        documents.append(document)
    return documents


def work_detail(db, key, owner=None):
    job = first(work_orders(db, job_id=key), '작업지시')
    rows = db.execute("SELECT * FROM requests WHERE job = ? AND status != 'deleted' AND (? IS NULL OR actor=?) ORDER BY id DESC", (key, owner, owner))
    job['requests'] = [request_data(db, row, [job]) for row in rows]
    job['receipts'] = receipts(db, job=key)
    return job


def material_detail(db, code, owner=None):
    material = first(fetch_all(db, 'SELECT code, name, spec, unit FROM materials WHERE code = ?', (code,)), '품목')
    material['warehouses'] = fetch_all(db, 'SELECT warehouse, stock FROM inventory WHERE code = ? ORDER BY warehouse', (code,))
    jobs = work_orders(db, code=code)
    material['jobs'] = [job for job in jobs if not job['archived']]
    rows = db.execute("""SELECT r.* FROM requests r JOIN work_orders j ON j.id = r.job
                         WHERE j.code = ? AND r.status != 'deleted' AND (? IS NULL OR r.actor=?) ORDER BY r.id DESC""", (code, owner, owner))
    material['requests'] = [request_data(db, row, jobs) for row in rows]
    material['receipts'] = receipts(db, material=code)
    return material


def request_detail(db, key, role, actor):
    record = check_request_owner(get_request(db, key), role, actor)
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


def compare_quotes(db, request):
    if request['status'] not in ('quoted', 'ordered'):
        raise DomainError('견적요청을 먼저 발송하세요.', 409)
    key = request['id']
    sourcing = sourcing_result(db, key)
    history = {s['id']: s for s in sourcing['existing_suppliers']}
    traded = [s for s in history.values() if s['performance']['last_price'] is not None]
    reference = max(traded, key=lambda s: s['performance']['last_trade'] or '', default=None)
    today = date.today()
    offers = fetch_all(db, '''SELECT q.supplier, q.price, q.days, m.email, COALESCE(c.name,s.name) AS name,
        (SELECT MAX(v.id) FROM quote_versions v WHERE v.request=q.request AND v.supplier=q.supplier) AS version
        FROM quotes q JOIN mail m USING (request,supplier)
        LEFT JOIN suppliers s ON s.id=q.supplier LEFT JOIN sourcing_candidates c ON c.request=q.request AND c.id=q.supplier
        WHERE q.request=? ORDER BY q.supplier''', (key,))
    for offer in offers:
        supplier = offer['supplier']
        offer['name'] = offer['name'] or supplier_candidate(supplier)['name']
        offer['total'] = offer['price'] * request['quantity']
        offer['expected_date'] = (today + timedelta(days=offer['days'])).isoformat()
        offer['meets_due'] = offer['expected_date'] <= request['date']
        offer['performance'] = history.get(supplier, {}).get('performance')
    offers.sort(key=lambda offer: (not offer['meets_due'], offer['total'], offer['days'], offer['supplier']))
    counts = db.execute('''SELECT COUNT(*) AS recipients, COUNT(r.received) AS replies FROM mail m
                           LEFT JOIN mail_replies r USING(request,supplier) WHERE m.request=?''', (key,)).fetchone()
    return {'quotes': offers, 'recipients': counts['recipients'], 'awaiting_reply': counts['recipients'] - counts['replies'],
            'compared_on': today.isoformat(), 'baseline': {'supplier': reference['name'],
            'price': reference['performance']['last_price'], 'date': reference['performance']['last_trade']} if reference else None}


def rfq_mail_text(number, item, rfq):
    repairing = rfq['kind'] == 'repair'
    due = 'ASAP' if rfq['urgent'] else rfq['date']
    return {
        'subject': f"[{'수리 가능 여부·견적 요청' if repairing else '견적 요청'}] {number} · {item}",
        'body': f"{item} ({rfq['spec']}) {rfq['quantity']}{rfq['unit']}의 "
                f"{'수리 가능 여부와 견적' if repairing else '구매 견적'}을 요청합니다. "
                f"희망 일정 {due} 기준 단가와 예상 소요 일정을 회신해 주세요.",
    }


def mail_detail(db, key, supplier):
    rfq = rfq_detail(db, key)
    recipient = first([row for row in rfq['recipients'] if row['supplier'] == supplier], '견적 발송')
    reply = db.execute('SELECT price, days, received FROM mail_replies WHERE request = ? AND supplier = ?',
                       (key, supplier)).fetchone()
    saved = db.execute('SELECT subject,body FROM mail WHERE request=? AND supplier=?', (key, supplier)).fetchone()
    return {**recipient, 'rfq': rfq['id'], 'request': rfq['request'], 'created': rfq['created'],
            'project': rfq['project'], 'owner': rfq['owner'], 'site': rfq['site'], 'order': rfq['order'], 'transfer': rfq['transfer'],
            'reply': dict(reply) if reply else None,
            **(dict(saved) if saved['subject'] is not None else rfq_mail_text(rfq['id'], rfq['name'], rfq))}


def demo_mailbox(db):
    rows = fetch_all(db, '''
        SELECT q.request AS key, q.created, r.kind, r.urgent, r.quantity, r.date, r.reason,
               mat.name AS item, mat.spec, mat.unit, m.supplier, m.email, m.subject, m.body,
               COALESCE(c.name, s.name) AS name, reply.received, reply.price, reply.days,
               r.status = 'quoted' AND t.request IS NULL AS open_quotes,
               n.sent AS negotiation_sent, n.body AS negotiation_body, n.received AS revision_received,
               n.revised_price, n.revised_days
        FROM mail m JOIN rfqs q ON q.request = m.request JOIN requests r ON r.id = m.request
        JOIN work_orders w ON w.id = r.job JOIN materials mat ON mat.code = w.code
        LEFT JOIN suppliers s ON s.id = m.supplier
        LEFT JOIN sourcing_candidates c ON c.request = m.request AND c.id = m.supplier
        LEFT JOIN mail_replies reply ON reply.request = m.request AND reply.supplier = m.supplier
        LEFT JOIN quote_transfers t ON t.request = m.request
        LEFT JOIN negotiation_rounds n ON n.request = m.request AND n.supplier = m.supplier
        ORDER BY q.created DESC, q.request DESC, m.supplier
    ''')
    sent, received = [], []
    for row in rows:
        key = row.pop('key')
        price, days = row.pop('price'), row.pop('days')
        open_quotes = row.pop('open_quotes')
        negotiated, body = row.pop('negotiation_sent'), row.pop('negotiation_body')
        revision, revised_price, revised_days = row.pop('revision_received'), row.pop('revised_price'), row.pop('revised_days')
        row.update(rfq=doc_id('RFQ', key), request=doc_id('PR', key),
                   name=row['name'] or supplier_candidate(row['supplier'])['name'],
                   message_kind='rfq', round=0, can_receive=bool(open_quotes and not row['received']),
                   urgent=bool(row['urgent']))
        if row['subject'] is None:
            row.update(rfq_mail_text(row['rfq'], row['item'], row))
        sent.append(row)
        if row['received']:
            received.append({**row, 'price': price, 'days': days})
        if negotiated:
            message = {**row, 'message_kind': 'negotiation', 'round': 1, 'created': negotiated,
                       'subject': f"{row['item']} 수정 견적 요청", 'body': body, 'received': revision,
                       'can_receive': bool(open_quotes and not revision)}
            sent.append(message)
            if revision:
                received.append({**message, 'price': revised_price, 'days': revised_days})
    sent.sort(key=lambda row: (row['created'], row['round']), reverse=True)
    received.sort(key=lambda row: (row['received'], row['round']), reverse=True)
    return {'sent': sent, 'received': received}


def supplier_detail(db, key, *, material=None):
    contact = first(fetch_all(db, 'SELECT id, name, email, contact, terms, metadata FROM suppliers WHERE id = ?', (key,)), '거래처')
    contact['name'] = contact['name'] or supplier_candidate(key)['name']
    contact['metadata'] = json.loads(contact['metadata'])
    orders = order_documents(db, 'buyer', supplier=key, material=material)
    catalog = fetch_all(db, '''
        SELECT m.code, m.name, m.spec, m.unit, i.price AS reference_price FROM supplier_items i
        JOIN materials m ON m.code = i.code
        WHERE i.supplier = ? AND (? IS NULL OR m.code = ?) ORDER BY m.code
    ''', (key, material, material))
    items = {item['code']: {**item, 'price': None, 'last_trade': None} for item in catalog}
    on_time = assessed = rejected = 0
    for order in orders:
        if order['code'] not in items:
            items[order['code']] = {field: order[field] for field in ('code', 'name', 'spec', 'unit')}
            items[order['code']]['reference_price'] = None
        item = items[order['code']]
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
        JOIN requests pr ON pr.id=m.request JOIN work_orders w ON w.id=pr.job
        WHERE m.supplier = ? AND (? IS NULL OR w.code = ?) ORDER BY r.created DESC, r.request DESC
    ''', (key, material, material))
    for rfq in rfqs:
        rfq.update(id=doc_id('RFQ', rfq['request']), request=doc_id('PR', rfq['request']))
    return {**contact, 'materials': list(items.values()), 'orders': orders, 'rfqs': rfqs,
            'performance': {'orders': len(orders), 'on_time': on_time, 'assessed': assessed, 'rejected': rejected,
                            'last_price': orders[0]['price'] if orders else None,
                            'last_trade': orders[0]['created'] if orders else None}}


DOC_NUMBER = r'[0-9]{4,10}'
SUPPLIER_ID = r'(?:[A-I]|VEN-[A-F0-9]{8})'


def read_document(db, path, role, *, actor=None, material=None, intake_only=False):
    if intake_only and (path == '/api/receiving' or path.startswith(('/api/receiving/', '/api/receipts/'))):
        raise DomainError('현재 계정에서 사용할 수 없는 작업입니다.', 403)
    if path == '/api/receiving':
        return {'orders': order_documents(db, role), 'receipts': receipts(db)}
    if role != 'buyer' and path.startswith(('/api/orders/', '/api/rfqs/', '/api/suppliers/')):
        raise DomainError('현재 계정에서 사용할 수 없는 작업입니다.', 403)
    route = re.fullmatch(r'/api/(work-orders|materials)/([A-Za-z0-9-]+)', path)
    if route:
        owner = actor if role == 'operator' else None
        document = work_detail(db, route[2], owner) if route[1] == 'work-orders' else material_detail(db, route[2], owner)
        if intake_only:
            document['receipts'] = []
            for request in document['requests']:
                request['sourcing'] = None
        return document
    route = re.fullmatch(rf'/api/suppliers/({SUPPLIER_ID})', path)
    if route:
        return supplier_detail(db, route[1], material=material)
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
        document = request_detail(db, int(route[1]), role, actor)
        if intake_only:
            document.update(order=None, delivery=None, erp_events=[], sourcing=None)
        return document
    raise DomainError('요청 경로를 찾을 수 없습니다.', 404)
