"""Serve the ERP and Ven:Fit demos with a shared local SQLite database."""
import argparse
from contextlib import closing
from datetime import date, timedelta
from functools import partial
from hashlib import sha256
from http.cookies import CookieError, SimpleCookie
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
from secrets import token_urlsafe
import sqlite3
from time import time
from urllib.parse import parse_qs, urlsplit
from uuid import UUID, uuid4
import site_data
import venfit_work
import negotiation
import legal
import intake_agent
import rfq_work
import work_chat
from site_data import DomainError

import details
from details import doc_id, fetch_all, get_request, order_data, request_data, supplier_candidate, work_orders

ROOT = Path(__file__).resolve().parent
SESSION_COOKIE = 'erp_session'
SESSION_TTL = 12 * 60 * 60
INITIAL_JOBS = [
    dict(id='WO-26021', line='2공장 · 증착 1라인', process='정기 점검', code='MAT-0101', name='MCP', spec='MCP-24 / 설비 제어 모듈', need=50, stock=40, warehouse='2공장 자재창고', status='자재 부족'),
    dict(id='WO-26022', line='2공장 · 진공 2라인', process='진공 챔버 필터 교체', code='MAT-0128', name='진공 필터', spec='VF-40 / 40 μm', need=24, stock=10, warehouse='2공장 자재창고', status='자재 부족'),
    dict(id='WO-26023', line='1공장 · 세정 1라인', process='실링 부품 교체', code='MAT-0205', name='실링 키트', spec='SK-22 / FKM', need=12, stock=34, warehouse='1공장 보전창고', status='작업 준비'),
    dict(id='WO-26024', line='1공장 · 검사 3라인', process='센서 교정', code='MAT-0312', name='압력 센서', spec='PS-100 / 0–10 bar', need=16, stock=27, warehouse='1공장 보전창고', status='작업 준비'),
]

def db_connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys = ON')
    return db


def load_local_settings():
    path = ROOT / '.env.local'
    if not path.is_file():
        return
    for line in path.read_text(encoding='utf-8').splitlines():
        key, separator, value = line.strip().partition('=')
        if separator and key in {
            'ANTHROPIC_API_KEY', 'ANTHROPIC_MODEL', 'ANTHROPIC_REQUEST_TIMEOUT_MS', 'ANTHROPIC_MAX_OUTPUT_TOKENS',
        }:
            os.environ.setdefault(key, value.strip())


def legal_text(data, field, label, limit, *, required=False):
    value = data.get(field, '')
    if not isinstance(value, str) or len(value) > limit or (required and not value.strip()):
        raise DomainError(f'{label} 입력을 확인하세요.')
    return value.strip()


def initialize(path):
    with closing(db_connect(path)) as db, db:
        db.executescript('''
            BEGIN IMMEDIATE;
            CREATE TABLE IF NOT EXISTS requests (
                id INTEGER PRIMARY KEY, job TEXT NOT NULL, quantity INTEGER NOT NULL,
                date TEXT NOT NULL, reason TEXT NOT NULL, status TEXT NOT NULL,
                created TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS suppliers (id TEXT PRIMARY KEY, email TEXT NOT NULL, name TEXT);
            CREATE TABLE IF NOT EXISTS rfqs (
                request INTEGER PRIMARY KEY REFERENCES requests(id), created TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS mail (
                request INTEGER REFERENCES rfqs(request), supplier TEXT REFERENCES suppliers(id),
                email TEXT NOT NULL, PRIMARY KEY (request, supplier)
            );
            CREATE TABLE IF NOT EXISTS mail_replies (
                request INTEGER NOT NULL, supplier TEXT NOT NULL, price INTEGER NOT NULL, days INTEGER NOT NULL,
                received TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY (request, supplier),
                FOREIGN KEY (request, supplier) REFERENCES mail(request, supplier)
            );
            CREATE TABLE IF NOT EXISTS orders (
                request INTEGER PRIMARY KEY REFERENCES rfqs(request), supplier TEXT REFERENCES suppliers(id),
                quantity INTEGER NOT NULL, price INTEGER NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS materials (
                code TEXT PRIMARY KEY, name TEXT NOT NULL, spec TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS inventory (
                code TEXT REFERENCES materials(code), warehouse TEXT, stock INTEGER NOT NULL CHECK (stock >= 0),
                PRIMARY KEY (code, warehouse)
            );
            CREATE TABLE IF NOT EXISTS work_orders (
                id TEXT PRIMARY KEY, line TEXT NOT NULL, process TEXT NOT NULL,
                code TEXT NOT NULL, warehouse TEXT NOT NULL, need INTEGER NOT NULL CHECK (need > 0),
                FOREIGN KEY (code, warehouse) REFERENCES inventory(code, warehouse)
            );
            CREATE TABLE IF NOT EXISTS quotes (
                request INTEGER NOT NULL, supplier TEXT NOT NULL,
                price INTEGER NOT NULL CHECK (price > 0), days INTEGER NOT NULL CHECK (days > 0),
                PRIMARY KEY (request, supplier), FOREIGN KEY (request, supplier) REFERENCES mail(request, supplier)
            );
            CREATE TABLE IF NOT EXISTS negotiation_rounds (
                request INTEGER PRIMARY KEY, supplier TEXT NOT NULL, body TEXT NOT NULL,
                original_price INTEGER NOT NULL, original_days INTEGER NOT NULL,
                sent TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, received TEXT,
                revised_price INTEGER, revised_days INTEGER,
                FOREIGN KEY (request, supplier) REFERENCES quotes(request, supplier)
            );
            CREATE TABLE IF NOT EXISTS approvals (
                key TEXT PRIMARY KEY, request INTEGER NOT NULL REFERENCES requests(id),
                action TEXT NOT NULL, details TEXT NOT NULL, result TEXT NOT NULL,
                created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS erp_users (
                id TEXT PRIMARY KEY, role TEXT NOT NULL CHECK (role IN ('operator', 'buyer')),
                name TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS erp_sessions (
                token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES erp_users(id),
                expires_at INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sourcing_runs (
                request INTEGER PRIMARY KEY REFERENCES requests(id), existing_count INTEGER NOT NULL,
                checked TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, notified TEXT
            );
            CREATE TABLE IF NOT EXISTS sourcing_candidates (
                request INTEGER NOT NULL REFERENCES sourcing_runs(request), id TEXT NOT NULL, name TEXT NOT NULL,
                email TEXT NOT NULL, business TEXT NOT NULL, reason TEXT NOT NULL, price INTEGER NOT NULL,
                days INTEGER NOT NULL, PRIMARY KEY (request, id)
            );
            CREATE TABLE IF NOT EXISTS quote_transfers (
                request INTEGER PRIMARY KEY REFERENCES rfqs(request), payload TEXT NOT NULL,
                actor TEXT NOT NULL REFERENCES erp_users(id), created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
        ''')
        version = db.execute('PRAGMA user_version').fetchone()[0]
        if version == 0:
            if 'name' not in {column['name'] for column in db.execute('PRAGMA table_info(suppliers)')}:
                db.execute('ALTER TABLE suppliers ADD COLUMN name TEXT')
            db.executemany('INSERT OR IGNORE INTO suppliers (id, email) VALUES (?, ?)', [
                (key, f'{key.lower()}@example.com') for key in 'ACEFHI'
            ])
            db.executemany('''INSERT OR IGNORE INTO requests (id, job, quantity, date, reason, status)
                VALUES (?, ?, ?, ?, ?, ?)''', [
                (1, 'WO-26022', 14, '2026-12-08', '정기 교체용 필터 확보', 'submitted'),
                (2, 'WO-26023', 12, '2026-12-10', '다음 분기 보전용 자재 확보', 'reviewed'),
            ])
        if version < 2:
            db.executemany('INSERT INTO materials VALUES (:code, :name, :spec)', INITIAL_JOBS)
            db.executemany('INSERT INTO inventory VALUES (:code, :warehouse, :stock)', INITIAL_JOBS)
            db.executemany('INSERT INTO work_orders VALUES (:id, :line, :process, :code, :warehouse, :need)', INITIAL_JOBS)
            for item in db.execute('SELECT request, supplier FROM mail').fetchall():
                terms = supplier_candidate(item['supplier'])
                db.execute('INSERT INTO quotes VALUES (?, ?, ?, ?)',
                           (item['request'], item['supplier'], terms['price'], terms['days']))
        if version < 3:
            db.executemany('INSERT OR IGNORE INTO erp_users VALUES (?, ?, ?)', [
                ('operator-demo', 'operator', '공정 담당자'),
                ('buyer-demo', 'buyer', '구매 담당자'),
            ])
            db.execute('PRAGMA user_version = 3')
        if version < 5:
            db.execute("ALTER TABLE approvals ADD COLUMN source TEXT NOT NULL DEFAULT 'venfit'")
        if version < 4:
            site_data.migrate_v4(db, apply_approval)
        if version < 5:
            db.execute('PRAGMA user_version = 5')
        if version < 6:
            venfit_work.migrate(db)
        if version < 7:
            venfit_work.migrate_catalog(db)
        if version < 8:
            site_data.migrate_v8(db, apply_approval)
        if version < 9:
            venfit_work.migrate_sourcing(db)
        if version < 10:
            migrate_intake(db)
        if db.execute('PRAGMA user_version').fetchone()[0] == 10:
            rfq_work.migrate(db)


def migrate_intake(db):
    intake_agent.migrate(db)
    db.execute('ALTER TABLE sourcing_runs ADD COLUMN existing_state TEXT')
    db.execute('ALTER TABLE sourcing_runs ADD COLUMN existing_checked_at TEXT')
    db.execute('ALTER TABLE sourcing_runs ADD COLUMN existing_snapshot TEXT')
    db.execute('PRAGMA user_version = 10')


def erp_data(db, role, actor, *, intake_only=False):
    jobs = work_orders(db)
    owner = actor if role == 'operator' else None
    visible = db.execute("SELECT * FROM requests WHERE status != 'deleted' AND (? IS NULL OR actor=?) ORDER BY id DESC", (owner, owner))
    common = {
        'jobs': [job for job in jobs if not job['archived']],
        'inventory': details.inventory(db),
        'requests': [request_data(db, row, jobs) for row in visible],
    }
    if role == 'operator':
        if intake_only:
            for request in common['requests']:
                request['sourcing'] = None
        return {
            **common, 'candidates': [], 'rfqs': [], 'mail': [], 'approvals': [],
            'orders': [] if intake_only else [{'id': doc_id('PO', row['request']), 'request': doc_id('PR', row['request'])}
                       for row in db.execute('SELECT request FROM orders ORDER BY request DESC')],
        }
    contacts = db.execute('SELECT * FROM suppliers ORDER BY id')
    common['requests'] = details.with_catalog(db, common['requests'])
    return {
        **common,
        'candidates': [supplier_candidate(row['id'], row) for row in contacts],
        'rfqs': [{'id': doc_id('RFQ', row['request']), 'request': doc_id('PR', row['request']),
                  'created': row['created'], 'source': row['source']} for row in db.execute('''
            SELECT r.*, (SELECT a.source FROM approvals a
                WHERE a.request = r.request AND a.action = 'send_rfq' ORDER BY a.rowid LIMIT 1) AS source
            FROM rfqs r ORDER BY r.request DESC
        ''')],
        'orders': [order_data(row) for row in db.execute('SELECT * FROM orders ORDER BY request DESC')],
        'mail': [{'rfq': doc_id('RFQ', row['request']), 'request': doc_id('PR', row['request']), 'supplier': row['supplier'],
                  'email': row['email'], 'received': row['received'], 'name': row['name'], 'prospect': bool(row['prospect'])}
                 for row in db.execute('''SELECT m.*, r.received, c.name, c.id IS NOT NULL AS prospect
                                           FROM mail m LEFT JOIN mail_replies r USING (request, supplier)
                                           LEFT JOIN sourcing_candidates c ON c.request=m.request AND c.id=m.supplier
                                           ORDER BY m.request DESC, m.supplier''')],
        'approvals': [{**dict(row), 'request': doc_id('PR', row['request'])}
                      for row in db.execute('SELECT request, action, created FROM approvals ORDER BY rowid')],
    }


def request_fields(data):
    quantity, due, reason = (data.get(field) for field in ('quantity', 'date', 'reason'))
    if type(quantity) is not int or not 1 <= quantity <= 100000:
        raise DomainError('1~100,000 사이의 구매 수량을 입력하세요.')
    if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 300:
        raise DomainError('요청 사유를 1~300자로 입력하세요.')
    try:
        due = date.fromisoformat(due).isoformat()
    except (ValueError, TypeError):
        raise DomainError('요청 납기를 확인하세요.') from None
    return quantity, due, reason.strip()


def create_request(db, data, actor=None):
    job = data.get('job')
    if not isinstance(job, str) or not db.execute('SELECT 1 FROM work_orders WHERE id = ? AND archived = 0', (job,)).fetchone():
        raise DomainError('작업지시를 확인하세요.')
    kind, urgent = data.get('kind', 'purchase'), data.get('urgent', False)
    if kind not in ('purchase', 'repair') or type(urgent) is not bool:
        raise DomainError('요청 유형과 긴급 여부를 확인하세요.')
    cursor = db.execute('''INSERT INTO requests (job, quantity, date, reason, status, actor, kind, urgent)
                           VALUES (?, ?, ?, ?, 'submitted', ?, ?, ?)''', (job, *request_fields(data), actor, kind, urgent))
    db.execute("INSERT INTO sourcing_runs (request,existing_count,existing_state) VALUES (?,0,'pending')",
               (cursor.lastrowid,))
    return request_data(db, get_request(db, cursor.lastrowid))


def run_supplier_performance(db, key):
    run = db.execute('''SELECT w.code, s.existing_state FROM sourcing_runs s
        JOIN requests r ON r.id=s.request JOIN work_orders w ON w.id=r.job WHERE s.request=?''', (key,)).fetchone()
    if not run or run['existing_state'] not in ('pending', 'failed'):
        return
    try:
        suppliers = details.existing_supplier_performance(db, run['code'])
        db.execute("""UPDATE sourcing_runs SET existing_state='complete', existing_count=?,
            existing_checked_at=CURRENT_TIMESTAMP, existing_snapshot=? WHERE request=?""",
                   (len(suppliers), json.dumps(suppliers, ensure_ascii=False), key))
    except (sqlite3.Error, DomainError):
        db.execute("UPDATE sourcing_runs SET existing_state='failed' WHERE request=?", (key,))


def create_demo_requests(db, actor=None):
    due = (date.today() + timedelta(days=7)).isoformat()
    jobs = [job for job in work_orders(db) if job['id'] in site_data.DEMO_JOBS]
    if len(jobs) < 3:
        raise DomainError('더미 구매요청을 만들 작업지시가 부족합니다.', 409)
    created = [create_request(db, {
        'job': job['id'], 'quantity': max(0, job['need'] - job['stock']) or job['need'],
        'date': due, 'reason': f"[시연] {job['id']} {job['name']} 확보",
    }, actor) for job in jobs]
    return details.with_catalog(db, created)


def change_request(db, row, data, method):
    if row['status'] not in ('submitted', 'reviewed'):
        raise DomainError('견적요청이 발송된 구매요청은 이력 보존을 위해 수정하거나 삭제할 수 없습니다.', 409)
    if method == 'DELETE':
        db.execute("UPDATE requests SET status = 'deleted' WHERE id = ?", (row['id'],))
        return {'id': doc_id('PR', row['id'])}
    quantity, due, reason = request_fields(data)
    urgent = row['urgent'] if due == row['date'] else 0
    db.execute("""UPDATE requests SET quantity=?, date=?, reason=?, urgent=?, status='submitted',
                  review_actor=NULL, reviewed_at=NULL WHERE id=?""", (quantity, due, reason, urgent, row['id']))
    db.execute('UPDATE rfq_selections SET invalidated=1 WHERE request=? AND sent=0', (row['id'],))
    return request_data(db, get_request(db, row['id']))


def validate_supplier_email(email):
    if not isinstance(email, str) or len(email) > 254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):
        raise DomainError('거래처 이메일 주소를 확인하세요.')
    return email


def save_supplier(db, data, key=None):
    name = data.get('name')
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80:
        raise DomainError('거래처명을 1~80자로 입력하세요.')
    email = validate_supplier_email(data.get('email'))
    if key is None:
        key = f'VEN-{uuid4().hex[:8].upper()}'
        db.execute('INSERT INTO suppliers (id, name, email) VALUES (?, ?, ?)', (key, name.strip(), email))
    else:
        db.execute('UPDATE suppliers SET name = ?, email = ? WHERE id = ?', (name.strip(), email, key))
        db.execute("""UPDATE rfq_selections SET invalidated=1 WHERE sent=0 AND EXISTS (
            SELECT 1 FROM json_each(snapshot,'$.recipients') recipient
            WHERE json_extract(recipient.value,'$.id')=? AND
            (json_extract(recipient.value,'$.email')!=? OR json_extract(recipient.value,'$.name')!=?)
        )""", (key, email, name.strip()))
    return supplier_candidate(key, db.execute('SELECT * FROM suppliers WHERE id = ?', (key,)).fetchone())


def change_supplier(db, key, data, method):
    if db.execute('SELECT 1 FROM suppliers WHERE id = ?', (key,)).fetchone() is None:
        raise DomainError('등록한 거래처를 찾을 수 없습니다.', 404)
    if method == 'PATCH':
        return save_supplier(db, data, key)
    if db.execute('SELECT 1 FROM mail WHERE supplier = ?', (key,)).fetchone():
        raise DomainError('견적요청 또는 발주 이력이 있는 거래처는 삭제할 수 없습니다.', 409)
    db.execute('DELETE FROM suppliers WHERE id = ?', (key,))
    return {'id': key}


def send_rfq(db, row, data, *, source):
    key = row['id']
    intended = data.get('suppliers')
    if not isinstance(intended, list) or not intended or any(not isinstance(item, str) for item in intended):
        raise DomainError('견적요청을 보낼 거래처를 선택하세요.')
    intended = sorted(set(intended))
    if row['status'] == 'submitted':
        raise DomainError('ERP 구매함에서 검토 완료를 먼저 선택하세요.', 409)
    snapshot = data.get('request')
    if snapshot != {field: row[field] for field in ('quantity', 'date', 'reason')}:
        raise DomainError('구매요청이 변경됐습니다. ERP에서 최신 요청을 다시 열어 주세요.', 409)
    if row['status'] != 'reviewed':
        sent = [item['supplier'] for item in db.execute('SELECT supplier FROM mail WHERE request = ? ORDER BY supplier', (key,))]
        if sent != intended:
            raise DomainError('이미 다른 업체 목록으로 견적요청이 발송됐습니다.', 409)
        previous = db.execute("""SELECT source FROM approvals WHERE request = ? AND action = 'send_rfq'
                                ORDER BY rowid LIMIT 1""", (key,)).fetchone()
        if previous and previous['source'] != source:
            raise DomainError('이미 견적요청이 발송됐습니다. ERP에서 해당 요청을 다시 열어 주세요.', 409)
        return {'id': doc_id('RFQ', key), 'suppliers': sent}
    contacts = dict(db.execute('''SELECT s.id,s.email FROM suppliers s JOIN supplier_items i ON i.supplier=s.id
                                  JOIN work_orders w ON w.code=i.code WHERE w.id=?''', (row['job'],)))
    if source == 'venfit':
        contacts.update(db.execute('SELECT id,email FROM sourcing_candidates WHERE request=?', (key,)))
    elif not contacts:
        contacts = dict(db.execute('SELECT id,email FROM suppliers'))
    if any(supplier not in contacts for supplier in intended):
        raise DomainError('현재 요청의 업체 선택 목록에서 견적요청 대상을 선택하세요.', 409)
    if 'recipient_emails' in data and data['recipient_emails'] != {supplier: contacts[supplier] for supplier in intended}:
        raise DomainError('수신자 이메일이 변경됐습니다. 요청을 다시 열고 메일 초안을 확인해 주세요.', 409)
    db.execute('INSERT INTO rfqs (request) VALUES (?)', (key,))
    db.executemany('INSERT INTO mail (request,supplier,email) VALUES (?, ?, ?)',
                   [(key, supplier, contacts[supplier]) for supplier in intended])
    db.execute("UPDATE requests SET status = 'quoted' WHERE id = ?", (key,))
    return {'id': doc_id('RFQ', key), 'suppliers': intended}


def send_saved_rfq(db, row, draft_id):
    selection = rfq_work.latest(db, row['id'])
    if not selection or selection['id'] != draft_id:
        raise DomainError('견적요청 초안이 변경됐어요. 최신 초안을 확인해 주세요.', 409)
    draft = rfq_work.public_draft(db, row, selection)
    recipients = {message['supplier']: message['email'] for message in draft['messages']}
    if draft['state'] == 'sent':
        return {'id': doc_id('RFQ', row['id']), 'suppliers': list(recipients)}
    if draft['state'] != 'ready':
        raise DomainError('최신 구매요청과 수신자로 초안을 작성한 뒤 승인해 주세요.', 409)
    result = send_rfq(db, row, {
        'suppliers': list(recipients), 'recipient_emails': recipients,
        'request': {field: row[field] for field in ('quantity', 'date', 'reason')},
    }, source='venfit')
    db.executemany('UPDATE mail SET subject=?, body=? WHERE request=? AND supplier=?',
                   [(message['subject'], message['body'], row['id'], message['supplier'])
                    for message in draft['messages']])
    db.execute('UPDATE rfq_selections SET sent=1 WHERE id=?', (draft_id,))
    return result


def receive_demo_replies(db, key):
    recipients = db.execute('''
        SELECT m.supplier, COALESCE(i.price,c.price) AS price, COALESCE(i.days,c.days) AS days FROM mail m JOIN requests r ON r.id = m.request
        JOIN work_orders w ON w.id = r.job LEFT JOIN supplier_items i ON i.supplier = m.supplier AND i.code = w.code
        LEFT JOIN sourcing_candidates c ON c.request=m.request AND c.id=m.supplier
        LEFT JOIN mail_replies reply ON reply.request = m.request AND reply.supplier = m.supplier
        WHERE m.request = ? AND reply.supplier IS NULL
    ''', (key,)).fetchall()
    for recipient in recipients:
        supplier = recipient['supplier']
        terms = recipient if recipient['price'] is not None else supplier_candidate(supplier)
        db.execute('INSERT INTO mail_replies (request, supplier, price, days) VALUES (?, ?, ?, ?)',
                   (key, supplier, terms['price'], terms['days']))
    return {'received': len(recipients)}


def record_demo_quotes(db, key):
    if not db.execute('SELECT 1 FROM mail_replies WHERE request = ?', (key,)).fetchone():
        raise DomainError('테스트 수신함에서 더미 회신을 먼저 받아 주세요.', 409)
    saved = db.execute('''INSERT INTO quotes (request, supplier, price, days)
                          SELECT request, supplier, price, days FROM mail_replies WHERE request = ?
                          ON CONFLICT(request, supplier) DO NOTHING''', (key,)).rowcount
    return {'saved': saved}


def record_quote(db, row, data):
    venfit_work.require_open_quotes(db, row)
    supplier, price, days = (data.get(field) for field in ('supplier', 'price', 'days'))
    if not isinstance(supplier, str) or not db.execute(
        'SELECT 1 FROM mail WHERE request = ? AND supplier = ?', (row['id'], supplier)
    ).fetchone():
        raise DomainError('해당 견적요청을 발송한 거래처를 선택하세요.')
    if type(price) is not int or not 1 <= price <= 1_000_000_000:
        raise DomainError('견적 단가를 1원에서 10억 원 사이의 정수로 입력하세요.')
    if type(days) is not int or not 1 <= days <= 365:
        raise DomainError('예상 납기를 1일에서 365일 사이의 정수로 입력하세요.')
    db.execute('''INSERT INTO quotes (request, supplier, price, days) VALUES (?, ?, ?, ?)
                  ON CONFLICT(request, supplier) DO UPDATE SET price=excluded.price, days=excluded.days''',
               (row['id'], supplier, price, days))
    return {'supplier': supplier, 'price': price, 'days': days}


def create_order(db, row, data):
    key, supplier = row['id'], data.get('supplier')
    if row['status'] not in ('quoted', 'ordered'):
        raise DomainError('견적요청을 먼저 발송하세요.', 409)
    if not isinstance(supplier, str):
        raise DomainError('거래처 코드를 확인하세요.')
    if not db.execute('SELECT 1 FROM suppliers WHERE id = ?', (supplier,)).fetchone():
        raise DomainError('ERP에 등록된 거래처에만 발주할 수 있습니다.', 409)
    quote = db.execute('SELECT price, days FROM quotes WHERE request = ? AND supplier = ?', (key, supplier)).fetchone()
    if not quote:
        raise DomainError('이 요청에 견적을 보낸 업체를 선택하세요.')
    if 'quote' in data and data['quote'] != dict(quote):
        raise DomainError('견적 내용이 변경됐습니다. 최신 견적을 확인한 뒤 발주하세요.', 409)
    order = db.execute('SELECT * FROM orders WHERE request = ?', (key,)).fetchone()
    if order:
        if order['supplier'] != supplier:
            raise DomainError('이 구매요청에는 이미 발주가 생성됐습니다.', 409)
        return order_data(order)
    db.execute("INSERT INTO orders (request, supplier, quantity, price, promised) VALUES (?, ?, ?, ?, date('now', ?))",
               (key, supplier, row['quantity'], quote['price'], f"+{quote['days']} days"))
    db.execute("UPDATE requests SET status = 'ordered' WHERE id = ?", (key,))
    return order_data(db.execute('SELECT * FROM orders WHERE request = ?', (key,)).fetchone())


def apply_approval(db, row, data, actor=None, *, source='venfit'):
    try:
        key = str(UUID(data.get('key')))
    except (ValueError, TypeError, AttributeError):
        raise DomainError('승인 요청 키를 확인하세요.') from None
    action, details = data.get('action'), data.get('details')
    demo_actions = {'demo_receive_replies': receive_demo_replies, 'demo_record_quotes': record_demo_quotes}
    actions = ('send_rfq', *demo_actions)
    actions += ('record_quote', 'create_order') if source == 'manual' else (
        'transfer_quotes', 'send_negotiation', 'demo_receive_revision',
    )
    if action not in actions or not isinstance(details, dict):
        raise DomainError('승인 종류와 내용을 확인하세요.')
    if source == 'manual' and action == 'create_order' and 'quote' not in details:
        raise DomainError('발주 전 견적 단가와 납기를 확인하세요.')
    request = row['id']
    payload = json.dumps(details, sort_keys=True, ensure_ascii=False)
    previous = db.execute('SELECT * FROM approvals WHERE key = ?', (key,)).fetchone()
    if previous:
        if (previous['request'], previous['action'], previous['details'], previous['source']) != (request, action, payload, source):
            raise DomainError('같은 승인 요청 키가 다른 내용에 사용됐습니다.', 409)
        return json.loads(previous['result'])
    if action == 'send_rfq' and source == 'venfit' and 'draft' in details:
        result = send_saved_rfq(db, row, details['draft'])
    elif action == 'send_rfq':
        result = send_rfq(db, row, details, source=source)
    elif action == 'record_quote':
        result = record_quote(db, row, details)
    elif action == 'send_negotiation':
        venfit_work.require_open_quotes(db, row)
        result = negotiation.send(db, request, details)
    elif action == 'demo_receive_revision':
        venfit_work.require_open_quotes(db, row)
        result = negotiation.receive(db, request, details)
    elif action in demo_actions:
        venfit_work.require_open_quotes(db, row)
        result = demo_actions[action](db, request)
    elif action == 'transfer_quotes':
        result = venfit_work.save_transfer(db, row, actor, lambda key: supplier_candidate(key)['name'], details)
    else:
        result = create_order(db, row, details)
        if db.execute('SELECT 1 FROM quote_transfers WHERE request=?', (request,)).fetchone():
            venfit_work.receive_event(db, request, {'kind': 'ordered', 'reference': result['id']})
    response = {'key': key, 'action': action, 'data': result}
    db.execute('INSERT INTO approvals (key, request, action, details, result, actor, source) VALUES (?, ?, ?, ?, ?, ?, ?)',
               (key, request, action, payload, json.dumps(response, ensure_ascii=False), actor, source))
    return response


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, database, **kwargs):
        self.database = database
        super().__init__(*args, directory=ROOT / 'public', **kwargs)

    def send_json(self, payload, status=200, cookie=None):
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        if cookie is not None:
            self.send_header('Set-Cookie', cookie)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def session_cookie(self, window=None):
        if window is None:
            window = self.headers.get('X-ERP-Window')
        if window is None:
            return SESSION_COOKIE
        if not re.fullmatch(r'[a-f0-9]{32}', window):
            raise DomainError('ERP 창 식별자가 올바르지 않습니다.')
        return f'{SESSION_COOKIE}_{window}'

    def session_hash(self, cookie_name):
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get('Cookie', ''))
        except CookieError:
            return None
        token = cookie.get(cookie_name)
        if not token or not re.fullmatch(r'[A-Za-z0-9_-]{43}', token.value):
            return None
        return sha256(token.value.encode()).hexdigest()

    def current_user(self, db, cookie_name):
        return db.execute('''
            SELECT u.id, u.role, u.name, u.department FROM erp_users u
            JOIN erp_sessions s ON s.user_id = u.id
            WHERE s.token_hash = ? AND s.expires_at > ?
        ''', (self.session_hash(cookie_name), int(time()))).fetchone()

    def require_user(self, db, role=None):
        user = self.current_user(db, self.session_cookie())
        if not user:
            raise DomainError('로그인해 주세요.', 401)
        if role and user['role'] != role:
            raise DomainError('현재 계정에서 사용할 수 없는 작업입니다.', 403)
        return user

    def change_session(self, db, path, data):
        cookie_name = self.session_cookie()
        previous = self.session_hash(cookie_name)
        if path == '/api/auth/logout':
            db.execute('DELETE FROM erp_sessions WHERE token_hash = ?', (previous,))
            return {'ok': True}, f'{cookie_name}=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0'
        account = data.get('account')
        user = db.execute('SELECT id, role, name, department FROM erp_users WHERE id = ?', (account,)).fetchone() if isinstance(account, str) else None
        if not user:
            raise DomainError('로그인할 시연 계정을 선택하세요.')
        now = int(time())
        db.execute('DELETE FROM erp_sessions WHERE expires_at <= ? OR token_hash = ?', (now, previous))
        token = token_urlsafe(32)
        db.execute('INSERT INTO erp_sessions VALUES (?, ?, ?)', (sha256(token.encode()).hexdigest(), user['id'], now + SESSION_TTL))
        return dict(user), f'{cookie_name}={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={SESSION_TTL}'

    def send_head(self):
        target = Path(self.translate_path(self.path))
        if target == ROOT / 'public' / 'venfit.html':
            query = parse_qs(urlsplit(self.path).query, keep_blank_values=True)
            try:
                cookie_name = self.session_cookie(query.get('window', [None])[0])
            except DomainError as error:
                self.send_error(error.status)
                return None
            with closing(db_connect(self.database)) as db:
                user = self.current_user(db, cookie_name)
            if not user or user['role'] != 'buyer':
                self.send_response(302)
                self.send_header('Location', '/' if user else '/login.html')
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Content-Length', '0')
                self.end_headers()
                return None
        return super().send_head()

    def do_GET(self):
        url = urlsplit(self.path)
        path = url.path
        if not path.startswith('/api/'):
            return super().do_GET()
        try:
            with closing(db_connect(self.database)) as db:
                db.execute('BEGIN')
                if path == '/api/auth/accounts':
                    self.send_json(fetch_all(db, '''SELECT id, role, name, department FROM erp_users
                        ORDER BY CASE id WHEN 'equipment-demo' THEN 1 WHEN 'production-demo' THEN 2
                        WHEN 'materials-demo' THEN 3 WHEN 'buyer-demo' THEN 4 ELSE 5 END'''))
                    return
                user = self.require_user(db)
                if path == '/api/auth/session':
                    self.send_json(dict(user))
                    return
                if path == '/api/erp':
                    self.send_json(erp_data(db, user['role'], user['id'], intake_only=bool(user['department'])))
                    return
                if path == '/api/demo/mailbox':
                    if user['role'] != 'buyer':
                        raise DomainError('현재 계정에서 사용할 수 없는 작업입니다.', 403)
                    self.send_json(details.demo_mailbox(db))
                    return
                transfer = re.fullmatch(r'/api/quote-transfers/QT-([0-9]{4,10})', path)
                if transfer:
                    if user['role'] != 'buyer':
                        raise DomainError('현재 계정에서 사용할 수 없는 작업입니다.', 403)
                    self.send_json(venfit_work.transfer_receipt(db, int(transfer[1])))
                    return
                resource = re.fullmatch(r'/api/requests/PR-([0-9]{4,10})/(quotes|approvals|sourcing|negotiation|comparison|rfq-draft)', path)
                if not resource:
                    material = parse_qs(url.query).get('material', [None])[0]
                    self.send_json(details.read_document(db, path, user['role'], actor=user['id'], material=material,
                                                         intake_only=bool(user['department'])))
                    return
                if user['role'] != 'buyer':
                    raise DomainError('현재 계정에서 사용할 수 없는 작업입니다.', 403)
                request = get_request(db, int(resource[1]))
                if resource[2] == 'quotes':
                    if request['status'] not in ('quoted', 'ordered'):
                        raise DomainError('견적요청을 먼저 발송하세요.', 409)
                    result = fetch_all(db, 'SELECT supplier, price, days FROM quotes WHERE request = ? ORDER BY supplier', (request['id'],))
                elif resource[2] == 'comparison':
                    result = details.compare_quotes(db, request)
                elif resource[2] == 'sourcing':
                    result = details.sourcing_result(db, request['id'])
                elif resource[2] == 'negotiation':
                    result = negotiation.get_round(db, request['id'])
                elif resource[2] == 'rfq-draft':
                    result = rfq_work.public_draft(db, request, rfq_work.latest(db, request['id']))
                else:
                    result = details.approvals(db, request['id'])
            self.send_json(result)
        except DomainError as error:
            self.send_json({'error': str(error)}, error.status)

    def do_POST(self):
        self.handle_write('POST')

    def do_PATCH(self):
        self.handle_write('PATCH')

    def do_DELETE(self):
        self.handle_write('DELETE')

    def handle_write(self, method):
        try:
            url = urlsplit(self.path)
            path = url.path
            pdf = re.fullmatch(r'/api/requests/PR-([0-9]{4,10})/quotes/pdf', path)
            if method == 'POST' and pdf:
                self.save_pdf_quote(int(pdf[1]), parse_qs(url.query))
                return
            if self.headers.get_content_type() != 'application/json':
                raise DomainError('JSON 요청이 필요합니다.', 415)
            negotiation = re.fullmatch(r'/api/requests/PR-([0-9]{4,10})/legal/negotiation', path)
            is_legal = method == 'POST' and (path == '/api/legal/chat' or negotiation)
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= (65536 if is_legal else 8192):
                raise DomainError('요청 크기를 확인하세요.')
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise DomainError('요청 형식을 확인하세요.')
            if is_legal:
                request_key = int(negotiation[1]) if negotiation else None
                self.send_json(self.legal_turn(data, request_key))
                return
            if method == 'POST' and path == '/api/intake/chat':
                self.send_json(self.intake_turn(data))
                return
            if method == 'POST' and path == '/api/work/chat':
                self.send_json(self.buyer_turn(data))
                return
            draft = re.fullmatch(r'/api/requests/PR-([0-9]{4,10})/rfq-draft', path)
            if method == 'POST' and draft:
                self.send_json(self.prepare_rfq(int(draft[1]), data))
                return
            cookie = None
            with closing(db_connect(self.database)) as db, db:
                db.execute('BEGIN IMMEDIATE')
                if method == 'POST' and path in ('/api/auth/login', '/api/auth/logout'):
                    payload, cookie = self.change_session(db, path, data)
                    status = 200
                else:
                    user = self.require_user(db)
                    payload, status = self.write_record(db, path, data, method, user)
            if method == 'POST' and path in ('/api/requests', '/api/demo/requests'):
                for request in (payload if isinstance(payload, list) else [payload]):
                    key = int(request['id'][3:])
                    self.lookup_after_intake(key)
                    if user['department']:
                        request['sourcing'] = None
                    else:
                        with closing(db_connect(self.database)) as db:
                            request['sourcing'] = request_data(db, get_request(db, key))['sourcing']
            self.send_json(payload, status, cookie)
        except DomainError as error:
            self.send_json({'error': str(error)}, error.status)
        except (ValueError, UnicodeDecodeError):
            self.send_json({'error': '요청 형식을 확인하세요.'}, 400)

    def lookup_after_intake(self, key):
        with closing(db_connect(self.database)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            run_supplier_performance(db, key)

    def prepare_rfq(self, key, data):
        with closing(db_connect(self.database)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            user = self.require_user(db, 'buyer')
            row = get_request(db, key)
            chosen = rfq_work.select(db, row, data, user['id'])
            if chosen['messages']:
                return rfq_work.public_draft(db, row, chosen)
            history = {vendor['id']: vendor.get('last_trade') for vendor in details.sourcing_result(db, key)['existing_suppliers']}

        messages = rfq_work.generate(json.loads(chosen['snapshot']), history)
        with closing(db_connect(self.database)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if self.require_user(db, 'buyer')['id'] != user['id']:
                raise DomainError('계정이 바뀌었어요. 현재 계정에서 다시 시도해 주세요.', 403)
            row = get_request(db, key)
            current = rfq_work.latest(db, key)
            draft = rfq_work.public_draft(db, row, current)
            if current['id'] != chosen['id'] or draft['state'] == 'stale':
                raise DomainError('초안 작성 중 요청이나 업체가 변경됐어요. 최신 조건을 다시 열어 주세요.', 409)
            if current['messages']:
                return draft
            db.execute('UPDATE rfq_selections SET messages=? WHERE id=?',
                       (json.dumps(messages, ensure_ascii=False), current['id']))
            return rfq_work.public_draft(db, row, rfq_work.latest(db, key))

    def buyer_turn(self, data):
        message = legal_text(data, 'message', '채팅 메시지', 160, required=True)
        active = data.get('request')
        if active is not None and (not isinstance(active, str) or not re.fullmatch(r'PR-[0-9]{4,10}', active)):
            raise DomainError('구매요청 번호를 확인해 주세요.')
        with closing(db_connect(self.database)) as db:
            db.execute('BEGIN')
            actor = self.require_user(db, 'buyer')['id']
            work = []
            for row in db.execute("SELECT * FROM requests WHERE status NOT IN ('deleted','ordered') ORDER BY id DESC LIMIT 30"):
                summary = request_data(db, row)
                work.append({**{field: summary[field] for field in ('id', 'name', 'spec', 'workflow_stage')},
                             'next_step': work_chat.NEXT_STEPS[summary['next_action']]})
            vendors, draft = [], None
            if active:
                row = get_request(db, int(active[3:]))
                sourcing = details.sourcing_result(db, row['id'])
                vendors = [{field: item[field] for field in ('id', 'name')}
                           for item in sourcing['existing_suppliers'] + sourcing['candidates']]
                selected = rfq_work.latest(db, row['id'])
                if selected:
                    draft = {field: value for field, value in rfq_work.public_draft(db, row, selected).items()
                             if field in ('id', 'state', 'recipients')}
                if row['status'] == 'quoted':
                    for item in work:
                        if item['id'] == active:
                            comparison = details.compare_quotes(db, row)
                            item['awaiting_reply'] = comparison['awaiting_reply']
                            item['quotes'] = [{field: quote[field] for field in ('name', 'total', 'expected_date')}
                                              for quote in comparison['quotes']]
        reading = work_chat.interpret(message, active, work, vendors, draft)
        with closing(db_connect(self.database)) as db:
            db.execute('BEGIN')
            if self.require_user(db, 'buyer')['id'] != actor:
                raise DomainError('계정이 바뀌었어요. 현재 계정에서 다시 시도해 주세요.', 403)
            return work_chat.resolve(db, active, reading, confirmation=message.strip(' .!?') in ('네', '예', '응'))

    def intake_turn(self, data):
        conversation, message_id = intake_agent.identifiers(data)
        message = legal_text(data, 'message', '채팅 메시지', 1000, required=True)
        with closing(db_connect(self.database)) as db:
            db.execute('BEGIN')
            user = self.require_user(db, 'operator')
            actor = user['id']
            replay = intake_agent.saved_reply(db, actor, conversation, message_id)
            if replay:
                return replay
            previous = intake_agent.previous_turn(db, actor, conversation)
            draft = json.loads(previous['draft']) if previous else {}
            catalog = intake_agent.catalog(db)

        draft, answer, options, fields = intake_agent.next_turn(user['department'], message, draft, catalog)
        request = None
        with closing(db_connect(self.database)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if self.require_user(db, 'operator')['id'] != actor:
                raise DomainError('계정이 바뀌었어요. 현재 계정에서 다시 시도해 주세요.', 403)
            replay = intake_agent.saved_reply(db, actor, conversation, message_id)
            if replay:
                return replay
            latest = intake_agent.previous_turn(db, actor, conversation)
            if (latest['rowid'] if latest else None) != (previous['rowid'] if previous else None):
                raise DomainError('이 대화에 새 답변이 도착했어요. 확인한 뒤 다시 보내 주세요.', 409)
            if fields:
                request = create_request(db, fields, actor)
                kind = '수리 가능 여부 문의를' if request['kind'] == 'repair' else '구매요청을'
                due = '긴급 요청' if request['urgent'] else request['date']
                answer = (f"{request['id']} {kind} 접수했어요. "
                          f"{request['name']} {request['spec']} {request['quantity']}{request['unit']} · {due}")
                draft = {}
            reply = {'answer': answer, 'options': options, 'draft': {'request': request['id']} if request else {}}
            db.execute('INSERT INTO intake_turns VALUES (?, ?, ?, ?, ?)',
                       (actor, conversation, message_id, json.dumps(draft), json.dumps(reply)))
        if request:
            self.lookup_after_intake(int(request['id'][3:]))
        return reply

    def legal_turn(self, data, request_key):
        with closing(db_connect(self.database)) as db:
            db.execute('BEGIN')
            self.require_user(db, 'buyer')
            if request_key is not None:
                request = get_request(db, request_key)
                supplier = legal_text(data, 'supplier', '업체', 64, required=True)
                terms = db.execute('SELECT price, days FROM quotes WHERE request=? AND supplier=?',
                                   (request_key, supplier)).fetchone()
                if terms is None:
                    raise DomainError('저장된 업체 견적을 찾을 수 없습니다.', 404)
                material = db.execute('''SELECT m.name, m.spec FROM work_orders w
                                         JOIN materials m ON m.code = w.code WHERE w.id = ?''',
                                      (request['job'],)).fetchone()
                quote = {'request': doc_id('PR', request_key), 'supplier': supplier,
                         'item': f'{material["name"]} · {material["spec"]}',
                         'quantity': request['quantity'], **dict(terms)}

        if request_key is None:
            message = legal_text(data, 'message', '법령 질문', 1000, required=True)
            history = data.get('history', [])
            if not isinstance(history, list) or len(history) > 6:
                raise DomainError('최근 대화 형식을 확인하세요.')
            turns = []
            for turn in history:
                if not isinstance(turn, dict) or turn.get('role') not in ('user', 'assistant'):
                    raise DomainError('최근 대화 형식을 확인하세요.')
                turns.append({'role': turn['role'], 'text': legal_text(turn, 'text', '최근 대화', 2000, required=True)})
            return legal.ask(message, turns)

        trade_type = data.get('trade_type', 'unknown')
        price_status = data.get('price_status', 'unknown')
        if trade_type not in ('goods', 'manufacturing', 'repair', 'other', 'unknown'):
            raise DomainError('거래 유형을 확인하세요.')
        if price_status not in ('unagreed', 'agreed', 'unknown'):
            raise DomainError('단가 확정 상태를 확인하세요.')
        facts = {'trade_type': trade_type, 'price_status': price_status,
                 'reason': legal_text(data, 'reason', '조정 사유', 500),
                 'draft': legal_text(data, 'draft', '협상 문구', 2000)}
        return legal.negotiate(quote, facts)

    def save_pdf_quote(self, key, query):
        if self.headers.get_content_type() != 'application/pdf':
            raise DomainError('PDF 파일을 첨부해 주세요.', 415)
        length = int(self.headers.get('Content-Length', '0'))
        if not 0 < length <= 4 * 1024 * 1024:
            raise DomainError('4MB 이하의 PDF 파일을 첨부해 주세요.', 413)
        supplier = query.get('supplier', [''])[0]
        filename = query.get('filename', [''])[0]
        if not 1 <= len(filename) <= 150 or not filename.lower().endswith('.pdf'):
            raise DomainError('PDF 파일명을 확인하세요.')
        with closing(db_connect(self.database)) as db, db:
            user = self.require_user(db)
            if user['role'] != 'buyer':
                raise DomainError('현재 계정에서 사용할 수 없는 작업입니다.', 403)
            venfit_work.require_open_quotes(db, get_request(db, key))
            if not db.execute('SELECT 1 FROM mail WHERE request=? AND supplier=?', (key, supplier)).fetchone():
                raise DomainError('견적요청을 발송한 업체를 선택하세요.')
            terms = venfit_work.pdf_quote(self.rfile.read(length))
            db.execute('BEGIN IMMEDIATE')
            payload = {'action': 'record_quote', 'key': query.get('key', [''])[0],
                       'details': {'supplier': supplier, 'filename': filename, **terms}}
            result = apply_approval(db, get_request(db, key), payload, user['id'], source='manual')['data']
        self.send_json(result, 201)

    def write_record(self, db, path, data, method, user):
        role, actor = user['role'], user['id']
        if (path == '/api/requests' and role != 'operator') or (
            role != 'buyer' and (
                path == '/api/demo/requests' or path == '/api/suppliers' or path.startswith('/api/suppliers/')
                or path.endswith(('/review', '/approvals', '/manual', '/sourcing', '/existing-suppliers', '/erp-events'))
            )
        ):
            raise DomainError('현재 계정에서 사용할 수 없는 작업입니다.', 403)
        if method in ('PATCH', 'DELETE'):
            request = re.fullmatch(r'/api/requests/PR-([0-9]{4,10})', path)
            if request:
                row = details.check_request_owner(get_request(db, int(request[1])), role, actor)
                updated = change_request(db, row, data, method)
                if method == 'PATCH' and user['department']:
                    updated['sourcing'] = None
                return updated, 200
            supplier = re.fullmatch(r'/api/suppliers/([A-I]|VEN-[A-F0-9]{8})', path)
            if supplier:
                return change_supplier(db, supplier[1], data, method), 200
            raise DomainError('요청 경로를 찾을 수 없습니다.', 404)
        if path == '/api/requests':
            return create_request(db, data, actor), 201
        if path == '/api/demo/requests':
            return create_demo_requests(db, actor), 201
        if path == '/api/suppliers':
            return save_supplier(db, data), 201
        arrival = re.fullmatch(r'/api/orders/PO-([0-9]{4,10})/receipts', path)
        inspection = re.fullmatch(r'/api/receipts/GR-([0-9]{4,10})/inspection', path)
        if arrival or inspection:
            if role != 'operator' or user['department']:
                raise DomainError('현장 공정 담당자만 입고·검수를 등록할 수 있습니다.', 403)
            if arrival:
                record = site_data.receive(db, int(arrival[1]), data, actor)
                key = int(arrival[1])
                if db.execute('SELECT 1 FROM quote_transfers WHERE request=?', (key,)).fetchone():
                    venfit_work.receive_event(db, key, {'kind': 'received', 'reference': record['id']})
            else:
                record = site_data.inspect_receipt(db, int(inspection[1]), data, actor)
            return details.read_document(db, '/api/receipts/' + record['id'], role), 201 if arrival else 200
        action = re.fullmatch(r'/api/requests/PR-([0-9]{4,10})/(review|approvals|manual|sourcing|existing-suppliers|erp-events)', path)
        if not action:
            raise DomainError('요청 경로를 찾을 수 없습니다.', 404)
        row = get_request(db, int(action[1]))
        if action[2] == 'existing-suppliers':
            run_supplier_performance(db, row['id'])
            return details.sourcing_result(db, row['id']), 200
        if action[2] == 'sourcing':
            try:
                venfit_work.source_request(db, row)
            except sqlite3.Error as error:
                raise DomainError('신규 업체 조회 결과를 저장하지 못했습니다. 다시 시도해 주세요.', 503) from error
            return details.sourcing_result(db, row['id']), 200
        if action[2] == 'erp-events':
            return venfit_work.receive_event(db, row['id'], data)
        if action[2] == 'review':
            db.execute("""UPDATE requests SET status = 'reviewed', review_actor = ?, reviewed_at = CURRENT_TIMESTAMP
                          WHERE id = ? AND status = 'submitted'""", (actor, row['id']))
            return request_data(db, get_request(db, row['id'])), 200
        source = 'manual' if action[2] == 'manual' else 'venfit'
        approval_details = data.get('details')
        if (source == 'venfit' and data.get('action') == 'send_rfq' and isinstance(approval_details, dict)
                and 'draft' not in approval_details and row['status'] == 'reviewed'
                and (rfq_work.latest(db, row['id']) or db.execute(
                    "SELECT 1 FROM intake_turns WHERE actor=? AND json_extract(reply,'$.draft.request')=?",
                    (row['actor'], doc_id('PR', row['id'])),
                ).fetchone())):
            raise DomainError('서버에 저장된 견적요청 초안을 확인한 뒤 승인해 주세요.', 409)
        return apply_approval(db, row, data, actor, source=source), 200


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--setup', action='store_true', help='prepare demo data and check the legal corpus, then exit')
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--db', type=Path, default=ROOT / 'erp-demo.sqlite3')
    args = parser.parse_args()
    load_local_settings()
    if args.setup:
        try:
            count = legal.check_corpus()
        except RuntimeError as error:
            parser.exit(1, f'{error}\n')
        initialize(args.db)
        print(f'시연 시드 준비 완료 · {args.db}')
        print(f'법령 검색 자료 확인 · {count}건')
        return
    with ThreadingHTTPServer(('127.0.0.1', args.port), partial(Handler, database=args.db)) as server:
        initialize(args.db)
        print(f'ERP demo: http://127.0.0.1:{args.port}/', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
