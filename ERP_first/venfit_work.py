"""Vendor discovery fixtures and the local ERP quote handoff."""
import json
import re
import subprocess
from pathlib import Path

from site_data import DomainError, catalog_rows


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


def migrate_catalog(db):
    db.execute('''CREATE TABLE supplier_catalog (
        material TEXT NOT NULL REFERENCES materials(code), id TEXT NOT NULL,
        name TEXT NOT NULL, email TEXT NOT NULL, business TEXT NOT NULL, reason TEXT NOT NULL,
        price INTEGER NOT NULL CHECK (price > 0), days INTEGER NOT NULL CHECK (days > 0),
        PRIMARY KEY (material, id)
    )''')
    db.executemany('''INSERT INTO supplier_catalog (material,id,name,email,business,reason,price,days)
                      SELECT :material,:id,:name,:email,:business,:reason,:price,:days
                      WHERE EXISTS (SELECT 1 FROM materials WHERE code=:material)''', catalog_rows())
    db.execute('PRAGMA user_version = 7')


def migrate_sourcing(db):
    db.execute('ALTER TABLE sourcing_runs ADD COLUMN new_checked_at TEXT')
    db.execute('UPDATE sourcing_runs SET new_checked_at = checked')
    db.execute("ALTER TABLE sourcing_candidates ADD COLUMN metadata TEXT NOT NULL DEFAULT '{}'")
    db.execute('''INSERT INTO sourcing_runs (request, existing_count)
        SELECT r.id, count(i.supplier) FROM requests r JOIN work_orders w ON w.id=r.job
        LEFT JOIN supplier_items i ON i.code=w.code
        WHERE NOT EXISTS (SELECT 1 FROM sourcing_runs WHERE request=r.id) GROUP BY r.id''')
    db.execute('PRAGMA user_version = 9')


def source_request(db, row):
    if row['status'] not in ('submitted', 'reviewed'):
        raise DomainError('견적요청 발송 전까지만 후보를 다시 확인할 수 있습니다.', 409)
    key = row['id']
    material = db.execute('SELECT m.code,m.spec FROM work_orders w JOIN materials m USING(code) WHERE w.id=?',
                          (row['job'],)).fetchone()
    cached = {item['id']: json.loads(item['metadata']).get('spec_evidence')
              for item in db.execute('SELECT id,metadata FROM sourcing_candidates WHERE request=?', (key,))}
    db.execute('''UPDATE sourcing_runs SET new_checked_at=CURRENT_TIMESTAMP, existing_count=(
        SELECT count(*) FROM supplier_items i JOIN work_orders w ON w.code=i.code WHERE w.id=?
    ) WHERE request=?''', (row['job'], key))
    db.execute('DELETE FROM sourcing_candidates WHERE request=?', (key,))
    db.execute('''INSERT INTO sourcing_candidates (request,id,name,email,business,reason,price,days,metadata)
        SELECT ?, c.id, c.name, c.email, c.business, c.reason, c.price, c.days, c.metadata
        FROM supplier_catalog c JOIN work_orders w ON w.code=c.material
        WHERE w.id=? AND json_extract(c.metadata, '$.sales_status')='영업 중'
          AND NOT EXISTS (SELECT 1 FROM suppliers s WHERE s.id=c.id
                          OR s.id=json_extract(c.metadata, '$.erp_supplier_id'))''', (key, row['job']))
    for candidate in db.execute('SELECT id,metadata FROM sourcing_candidates WHERE request=?', (key,)).fetchall():
        metadata = json.loads(candidate['metadata'])
        evidence = metadata.get('spec_evidence') or cached.get(candidate['id'])
        if not evidence or evidence.get('scope') != material['code'] or evidence.get('checked_spec') != material['spec']:
            evidence = find_spec_evidence(candidate['id'], material['code'], material['spec'])
            evidence['checked_spec'] = material['spec']
        metadata['spec_evidence'] = evidence
        db.execute('UPDATE sourcing_candidates SET metadata=? WHERE request=? AND id=?',
                   (json.dumps(metadata, ensure_ascii=False), key, candidate['id']))


def find_spec_evidence(vendor, code, spec):
    path = Path(__file__).with_name('demo_supplier_catalog.json')
    try:
        catalog = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {'status': '미확인', 'scope': code, 'source': path.name, 'reason': '시연 자료를 읽지 못했어요.'}
    for company in catalog:
        if company['id'] != vendor:
            continue
        for source in company.get('spec_documents', []):
            if code == source['material']:
                return {'status': '충족' if source['spec'] == spec else '불충족',
                        'scope': code, 'source': source['title'], 'date': source['date'],
                        'value': source['spec']}
    return {'status': '미확인', 'scope': code, 'source': '로컬 시연 카탈로그', 'reason': '품목 규격을 명시한 자료가 없어요.'}


def transfer_id(key):
    return f'QT-{key:04d}'


def transfer_receipt(db, key):
    row = db.execute('SELECT payload, created FROM quote_transfers WHERE request=?', (key,)).fetchone()
    if row is None:
        raise DomainError('ERP 견적 전달 기록을 찾을 수 없습니다.', 404)
    return {**json.loads(row['payload']), 'id': transfer_id(key), 'created': row['created'], 'erp_events': event_list(db, key)}


def save_transfer(db, row, actor, supplier_name, details):
    key = row['id']
    selected = details.get('quotes')
    reason = details.get('selection_reason')
    if not isinstance(selected, list) or len(selected) != 1 or not isinstance(selected[0], dict):
        raise DomainError('전달할 최종 견적 한 건을 선택하세요.')
    if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 500:
        raise DomainError('선정 사유를 1~500자로 입력하세요.')
    expected = selected[0]
    if not isinstance(expected.get('supplier'), str) or any(type(expected.get(f)) is not int for f in ('price', 'days')):
        raise DomainError('선택한 업체와 단가·납기를 확인하세요.')
    require_open_quotes(db, row)
    saved = db.execute('''SELECT q.supplier, q.price, q.days, m.email, COALESCE(c.name,s.name) AS name,
        (SELECT MAX(v.id) FROM quote_versions v WHERE v.request=q.request AND v.supplier=q.supplier) AS version
        FROM quotes q JOIN mail m USING (request,supplier) LEFT JOIN sourcing_candidates c ON c.request=q.request AND c.id=q.supplier
        LEFT JOIN suppliers s ON s.id=q.supplier WHERE q.request=? AND q.supplier=?''', (key, expected['supplier'])).fetchone()
    generated = db.execute('SELECT 1 FROM rfq_selections WHERE request=? AND sent=1', (key,)).fetchone()
    fields = ('supplier', 'price', 'days', 'version') if generated or 'version' in expected else ('supplier', 'price', 'days')
    if not saved or expected != {field: saved[field] for field in fields}:
        raise DomainError('선택한 견적이 변경됐습니다. 최신 단가와 납기를 다시 확인하세요.', 409)
    quote = dict(saved)
    quote['name'] = quote['name'] or supplier_name(quote['supplier'])
    payload = {'request': f'PR-{key:04d}', 'rfq': f'RFQ-{key:04d}', 'quantity': row['quantity'],
               'kind': row['kind'], 'quotes': [quote], 'selection_reason': reason.strip()}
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
