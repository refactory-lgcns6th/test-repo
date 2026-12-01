"""Vendor discovery fixtures and the local ERP quote handoff."""
import json
import re
import subprocess

from site_data import DomainError


DIRECTORY = (
    ('EXT-GAON', '가온유체기술', 'sales@gaon-flow.example', '123-XX-*****', '지정 부품 사이트 · 제품 규격 일치', 95000, 3),
    ('EXT-HANBIT', '한빛밸브솔루션', 'quote@hanbit-valve.example', '208-XX-*****', '검색 결과 · 공급사 카탈로그 규격 일치', 98000, 5),
)
EVENT_LABELS = {'registered': '업체 등록', 'ordered': '발주', 'received': '입고'}


def migrate(db):
    # RFQ recipients can be prospects. Purchase orders still reference the supplier master.
    for sql in (
        "ALTER TABLE requests ADD COLUMN kind TEXT NOT NULL DEFAULT 'purchase' CHECK (kind IN ('purchase', 'repair'))",
        'ALTER TABLE requests ADD COLUMN urgent INTEGER NOT NULL DEFAULT 0 CHECK (urgent IN (0, 1))',
        '''CREATE TABLE mail_next (request INTEGER NOT NULL REFERENCES rfqs(request), supplier TEXT NOT NULL,
           email TEXT NOT NULL, PRIMARY KEY (request, supplier))''',
        '''CREATE TABLE replies_next (request INTEGER NOT NULL, supplier TEXT NOT NULL, price INTEGER NOT NULL,
           days INTEGER NOT NULL, received TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY (request, supplier),
           FOREIGN KEY (request, supplier) REFERENCES mail_next(request, supplier))''',
        '''CREATE TABLE quotes_next (request INTEGER NOT NULL, supplier TEXT NOT NULL, price INTEGER NOT NULL CHECK(price > 0),
           days INTEGER NOT NULL CHECK(days > 0), PRIMARY KEY (request, supplier),
           FOREIGN KEY (request, supplier) REFERENCES mail_next(request, supplier))''',
        'INSERT INTO mail_next SELECT * FROM mail', 'INSERT INTO replies_next SELECT * FROM mail_replies',
        'INSERT INTO quotes_next SELECT * FROM quotes', 'DROP TABLE mail_replies', 'DROP TABLE quotes', 'DROP TABLE mail',
        'ALTER TABLE mail_next RENAME TO mail', 'ALTER TABLE replies_next RENAME TO mail_replies', 'ALTER TABLE quotes_next RENAME TO quotes',
        '''CREATE TABLE erp_events (request INTEGER NOT NULL REFERENCES quote_transfers(request), kind TEXT NOT NULL,
           reference TEXT NOT NULL, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY (request, kind, reference))''',
    ):
        db.execute(sql)
    for spec in ('DN30', 'DN40', 'DN50'):
        code = f'MAT-VALVE-{spec}'
        db.execute("INSERT INTO materials (code,name,spec) VALUES (?, '버터플라이 밸브', ?)", (code, spec))
        db.execute("INSERT INTO inventory VALUES (?, '설비 자재창고', 0)", (code,))
        db.execute('''INSERT INTO work_orders (id,line,process,code,warehouse,need,manager)
                      VALUES (?, '설비팀', '밸브 교체·수리', ?, '설비 자재창고', 2, '홍길동')''', (f'WO-VALVE-{spec}', code))
        if db.execute("SELECT 1 FROM suppliers WHERE id='A'").fetchone():
            db.execute("INSERT INTO supplier_items VALUES ('A', ?, 100000, 7)", (code,))
    db.execute('PRAGMA user_version = 6')


def source_request(db, key):
    row = db.execute('''SELECT r.status, w.code FROM requests r JOIN work_orders w ON w.id=r.job WHERE r.id=?''', (key,)).fetchone()
    if row['status'] not in ('submitted', 'reviewed'):
        raise DomainError('견적요청 발송 전까지만 후보를 다시 확인할 수 있습니다.', 409)
    matches = db.execute('SELECT count(*) FROM supplier_items WHERE code=?', (row['code'],)).fetchone()[0]
    candidates = DIRECTORY if row['code'].startswith('MAT-VALVE-') else ()
    db.execute('''INSERT INTO sourcing_runs VALUES (?, ?, CURRENT_TIMESTAMP, CASE WHEN ? THEN CURRENT_TIMESTAMP END)
                  ON CONFLICT(request) DO UPDATE SET existing_count=excluded.existing_count, checked=excluded.checked,
                  notified=COALESCE(sourcing_runs.notified, excluded.notified)''', (key, matches, bool(candidates)))
    db.execute('DELETE FROM sourcing_candidates WHERE request=?', (key,))
    db.executemany('INSERT INTO sourcing_candidates VALUES (?, ?, ?, ?, ?, ?, ?, ?)', [(key, *vendor) for vendor in candidates])
    return sourcing_result(db, key)


def sourcing_result(db, key):
    run = db.execute('SELECT existing_count, checked, notified FROM sourcing_runs WHERE request=?', (key,)).fetchone()
    if run is None:
        return None
    candidates = [dict(row) for row in db.execute('''SELECT id, name, email, business, reason
                               FROM sourcing_candidates WHERE request=? ORDER BY id''', (key,))]
    return {**dict(run), 'candidates': candidates}


def transfer_id(key):
    return f'QT-{key:04d}'


def transfer_receipt(db, key):
    row = db.execute('SELECT payload, created FROM quote_transfers WHERE request=?', (key,)).fetchone()
    if row is None:
        raise DomainError('ERP 견적 전달 기록을 찾을 수 없습니다.', 404)
    return {**json.loads(row['payload']), 'id': transfer_id(key), 'created': row['created'], 'erp_events': event_list(db, key)}


def save_transfer(db, row, actor, supplier_name, expected=None):
    key = row['id']
    if db.execute('SELECT 1 FROM quote_transfers WHERE request=?', (key,)).fetchone():
        return transfer_receipt(db, key)
    quotes = [dict(quote) for quote in db.execute('''SELECT q.supplier, m.email, COALESCE(c.name,s.name) AS name, q.price, q.days
        FROM quotes q JOIN mail m USING (request,supplier) LEFT JOIN sourcing_candidates c ON c.request=q.request AND c.id=q.supplier
        LEFT JOIN suppliers s ON s.id=q.supplier WHERE q.request=? ORDER BY q.supplier''', (key,))]
    if row['status'] != 'quoted' or not quotes:
        raise DomainError('ERP에 전달할 저장 견적을 입력해 주세요.', 409)
    if expected is not None and expected != [{field: quote[field] for field in ('supplier', 'price', 'days')} for quote in quotes]:
        raise DomainError('저장된 견적이 변경됐습니다. 최신 견적을 다시 비교해 주세요.', 409)
    unread = db.execute('''SELECT 1 FROM mail_replies r LEFT JOIN quotes q USING (request,supplier)
                           WHERE r.request=? AND q.supplier IS NULL''', (key,)).fetchone()
    if unread:
        raise DomainError('도착한 모든 회신 견적을 입력한 뒤 전달해 주세요.', 409)
    for quote in quotes:
        quote['name'] = quote['name'] or supplier_name(quote['supplier'])
    payload = {'request': f'PR-{key:04d}', 'rfq': f'RFQ-{key:04d}', 'quantity': row['quantity'], 'kind': row['kind'], 'quotes': quotes}
    db.execute('INSERT INTO quote_transfers (request,payload,actor) VALUES (?,?,?)', (key, json.dumps(payload, ensure_ascii=False), actor))
    return transfer_receipt(db, key)


def require_open_quotes(db, row):
    if row['status'] != 'quoted' or db.execute('SELECT 1 FROM quote_transfers WHERE request=?', (row['id'],)).fetchone():
        raise DomainError('견적 발송 후 ERP 전달 또는 발주 전까지만 회신을 입력할 수 있습니다.', 409)


def event_list(db, key):
    return [dict(row) for row in db.execute('SELECT kind, reference, created FROM erp_events WHERE request=? ORDER BY rowid', (key,))]


def receive_event(db, key, data):
    transfer_receipt(db, key)
    kind, reference = data.get('kind'), data.get('reference')
    if not isinstance(kind, str) or kind not in EVENT_LABELS or not isinstance(reference, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', reference):
        raise DomainError('ERP 결과 종류와 문서번호를 확인하세요.')
    inserted = db.execute('INSERT OR IGNORE INTO erp_events (request,kind,reference) VALUES (?,?,?)', (key, kind, reference)).rowcount
    return {'erp_events': event_list(db, key)}, 201 if inserted else 200


def pdf_quote(pdf):
    if not pdf.startswith(b'%PDF-'):
        raise DomainError('PDF 파일을 첨부해 주세요.', 422)
    try:
        result = subprocess.run(['pdftotext', '-f', '1', '-l', '3', '-layout', '-', '-'], input=pdf,
                                capture_output=True, timeout=5, check=True)
    except FileNotFoundError:
        raise DomainError('PDF 읽기 도구가 설치되어 있지 않습니다. ERP에서 견적을 직접 입력할 수 있습니다.', 503) from None
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        raise DomainError('PDF를 읽지 못했습니다. ERP에서 단가·납기를 직접 입력해 주세요.', 422) from None
    content = result.stdout.decode(errors='replace')
    prices = {int(number.replace(',', '')) for number in re.findall(r'(?:견적\s*단가|단가|unit\s+price)\s*[:：]?\s*(?:KRW\s*|₩\s*)?(\d[\d,]{0,13})(?![\d,.])', content, re.I)}
    days = {int(number) for number in re.findall(r'(?:예상\s*납기|납기|lead\s+time)\s*[:：]?\s*(\d{1,3})\s*(?:일|days?\b)', content, re.I)}
    if len(prices) != 1 or len(days) != 1:
        raise DomainError('PDF에서 단일 단가와 납기를 확인할 수 없습니다. ERP에서 직접 입력해 주세요.', 422)
    return {'price': prices.pop(), 'days': days.pop()}
