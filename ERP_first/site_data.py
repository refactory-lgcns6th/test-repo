"""Smart-factory fixtures and transactional goods receiving for the local ERP."""
from datetime import date, timedelta
import json
from uuid import UUID, uuid4


class DomainError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


# On first installation each project gets its own site, warehouse and work orders.
PROJECTS = [
    ('SF-01', '제어반 네트워크 구축', '청주 제어반 설치 현장'),
    ('SF-02', '비전검사 셀 구축', '구미 비전검사 현장'),
    ('SF-03', '물류 이송라인 개조', '평택 물류자동화 현장'),
]
# (project, work order, item, description, spec, task, warehouse, stock, need, manager)
JOBS = [
    ('SF-01', 'WO-SF-101', 'MAT-SW08', '산업용 스위치', 'DIN 레일형 · 기가비트 8포트', '제어반 PLC망 연결', '청주 제어반 창고', 2, 12, '김수현'),
    ('SF-01', 'WO-SF-102', 'MAT-PLC', 'PLC 통신 모듈', 'PROFINET · 24 V DC', '제어망 모듈 설치', '청주 제어반 창고', 1, 5, '김수현'),
    ('SF-02', 'WO-SF-201', 'MAT-CAM', '산업용 카메라', 'GigE Vision · 5 MP', '비전검사 카메라 설치', '구미 검사셀 창고', 0, 6, '이서진'),
    ('SF-02', 'WO-SF-202', 'MAT-LENS', '검사 카메라 렌즈', 'C 마운트 · 초점거리 16 mm', '광학계 조립', '구미 검사셀 창고', 1, 8, '이서진'),
    ('SF-03', 'WO-SF-301', 'MAT-PE', '광전 센서', '미러 반사형 · 감지거리 4 m', '이송물 감지점 설치', '평택 이송라인 창고', 4, 16, '최유진'),
    ('SF-03', 'WO-SF-302', 'MAT-IO', 'I/O 모듈', '디지털 입력 16점 · 24 V DC', '분산 제어반 배선', '평택 이송라인 창고', 2, 8, '최유진'),
]
DEMO_JOBS = ('WO-SF-101', 'WO-SF-201', 'WO-SF-301')


def migrate_v4(db, approve):
    # execute() keeps DDL, fixtures and user_version inside initialize()'s transaction.
    for statement in (
        '''CREATE TABLE projects (id TEXT PRIMARY KEY, name TEXT NOT NULL, site TEXT NOT NULL)''',
        'ALTER TABLE work_orders ADD COLUMN project TEXT REFERENCES projects(id)',
        'ALTER TABLE work_orders ADD COLUMN manager TEXT',
        "ALTER TABLE materials ADD COLUMN unit TEXT NOT NULL DEFAULT '개'",
        'ALTER TABLE suppliers ADD COLUMN contact TEXT',
        'ALTER TABLE suppliers ADD COLUMN terms TEXT',
        '''CREATE TABLE supplier_items (
            supplier TEXT NOT NULL REFERENCES suppliers(id) ON DELETE CASCADE,
            code TEXT NOT NULL REFERENCES materials(code), price INTEGER NOT NULL CHECK(price > 0),
            days INTEGER NOT NULL CHECK(days > 0), PRIMARY KEY (supplier, code))''',
        'ALTER TABLE requests ADD COLUMN actor TEXT REFERENCES erp_users(id)',
        'ALTER TABLE requests ADD COLUMN review_actor TEXT REFERENCES erp_users(id)',
        'ALTER TABLE requests ADD COLUMN reviewed_at TEXT',
        'ALTER TABLE approvals ADD COLUMN actor TEXT REFERENCES erp_users(id)',
        'ALTER TABLE orders ADD COLUMN promised TEXT',
        '''CREATE TABLE receipts (
            id INTEGER PRIMARY KEY, request INTEGER NOT NULL REFERENCES orders(request),
            quantity INTEGER NOT NULL CHECK(quantity > 0), actor TEXT NOT NULL REFERENCES erp_users(id),
            created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, key TEXT UNIQUE NOT NULL)''',
        'CREATE INDEX receipts_order ON receipts(request)',
        '''CREATE TABLE inspections (
            receipt INTEGER PRIMARY KEY REFERENCES receipts(id), accepted INTEGER NOT NULL CHECK(accepted >= 0),
            rejected INTEGER NOT NULL CHECK(rejected >= 0), reason TEXT NOT NULL,
            actor TEXT NOT NULL REFERENCES erp_users(id), created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            key TEXT UNIQUE NOT NULL)''',
        '''CREATE TABLE stock_movements (
            receipt INTEGER PRIMARY KEY REFERENCES inspections(receipt), code TEXT NOT NULL,
            warehouse TEXT NOT NULL, quantity INTEGER NOT NULL CHECK(quantity > 0), created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (code, warehouse) REFERENCES inventory(code, warehouse))''',
    ):
        db.execute(statement)
    db.executemany('INSERT INTO projects VALUES (?, ?, ?)', PROJECTS)
    for project, job, code, name, spec, task, warehouse, stock, need, manager in JOBS:
        db.execute('INSERT INTO materials (code, name, spec) VALUES (?, ?, ?)', (code, name, spec))
        db.execute('INSERT INTO inventory VALUES (?, ?, ?)', (code, warehouse, stock))
        db.execute('''INSERT INTO work_orders (id, project, line, process, code, warehouse, need, manager)
                      VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                   (job, project, warehouse.replace(' 창고', ''), task, code, warehouse, need, manager))
    # Older deliveries belong to another warehouse, so the showcase starts with two switches on hand.
    db.execute("INSERT INTO inventory VALUES ('MAT-SW08', '청주 시운전 창고', 0)")
    db.execute('''INSERT INTO work_orders (id, project, line, process, code, warehouse, need, manager)
                  VALUES ('WO-SF-107','SF-01','청주 시운전','예비 제어반 시운전','MAT-SW08','청주 시운전 창고',8,'김수현')''')
    vendors = []
    for preferred, contact, terms in [
        ('A', '영업1팀 · 김도영', '검수 마감 후 30일'), ('E', '자동화영업 · 문세아', '월말 마감 후 45일'),
        ('F', '기술영업 · 박지훈', '검수 마감 후 30일'),
    ]:
        vendor = preferred
        if not db.execute('SELECT 1 FROM suppliers WHERE id = ?', (vendor,)).fetchone():
            # A user may have removed a default supplier before upgrading. Keep that decision.
            vendor = f'VEN-{uuid4().hex[:8].upper()}'
            db.execute('INSERT INTO suppliers (id, email, name) VALUES (?, ?, ?)',
                       (vendor, f'sales-{preferred.lower()}@example.test', f'현장조달 파트너 {preferred}'))
        db.execute('UPDATE suppliers SET contact=?, terms=? WHERE id=?', (contact, terms, vendor))
        vendors.append(vendor)
    for code, prices in [
        ('MAT-SW08', (286000, 251000, 268000)), ('MAT-PLC', (415000, 392000, 405000)),
        ('MAT-CAM', (970000, 920000, 950000)), ('MAT-LENS', (145000, 132000, 140000)),
        ('MAT-PE', (68000, 62000, 65000)), ('MAT-IO', (215000, 192000, 203000)),
    ]:
        db.executemany('INSERT INTO supplier_items (supplier, code, price, days) VALUES (?, ?, ?, ?)',
                       [(vendor, code, price, days) for vendor, price, days in zip(vendors, prices, (3, 9, 5))])
    for vendor, contact, code, price, days in (
        ('C', '광학사업팀 · 이도윤', 'MAT-LENS', 129000, 6),
        ('H', '제어영업 · 정시우', 'MAT-IO', 197000, 8),
        ('I', '센서사업팀 · 오민서', 'MAT-PE', 64000, 4),
    ):
        changed = db.execute("UPDATE suppliers SET contact=?, terms='월말 마감 후 30일' WHERE id=?", (contact, vendor))
        if changed.rowcount:
            db.execute('INSERT INTO supplier_items (supplier,code,price,days) VALUES (?,?,?,?)',
                       (vendor, code, price, days))
    seed_documents(db, approve, vendors)
    db.execute('PRAGMA user_version = 4')


def seed_documents(db, approve, vendors):
    today = date.today()
    cases = [
        ('WO-SF-107', 5, -35, 'delivered', 0, '시운전 제어반 선행 납품'),
        ('WO-SF-107', 3, -22, 'delivered', 1, '예비 제어반 추가 설치'),
        ('WO-SF-201', 6, -7, 'pending', 2, '비전검사 셀 시운전 카메라 조달'),
        ('WO-SF-202', 7, -4, 'ordered', 2, '카메라 조립용 검사 렌즈 확보'),
        ('WO-SF-101', 10, -2, 'quoted', 0, '스위치 증설 2차분 단가 비교'),
        ('WO-SF-102', 4, -1, 'reviewed', 0, 'PLC 통신 모듈 현장 조달'),
        ('WO-SF-101', 10, 0, 'submitted', 0, '신규 제어반 12면 설치에 필요한 산업용 스위치 10개 조달'),
    ]
    for job, quantity, offset, stage, winner, reason in cases:
        opened = today + timedelta(days=offset)
        due = (opened + timedelta(days=7)).isoformat()
        key = db.execute('''INSERT INTO requests (job,quantity,date,reason,status,created,actor)
                            VALUES (?,?,?,?,?,?, 'operator-demo')''',
                         (job, quantity, due, reason, 'submitted', f'{opened} 08:30:00')).lastrowid
        if stage == 'submitted':
            continue
        db.execute("UPDATE requests SET status='reviewed', review_actor='buyer-demo', reviewed_at=? WHERE id=?",
                   (f'{opened} 09:00:00', key))
        if stage == 'reviewed':
            continue
        sent_at = f'{opened} 09:30:00'
        seed_approval(db, approve, key, 'send_rfq', {
            'suppliers': vendors, 'request': {'quantity': quantity, 'date': due, 'reason': reason},
        }, sent_at)
        db.execute('UPDATE rfqs SET created=? WHERE request=?', (sent_at, key))
        received_at = f'{opened} 10:00:00'
        seed_approval(db, approve, key, 'demo_receive_replies', {}, received_at, source='manual')
        db.execute('UPDATE mail_replies SET received=? WHERE request=?', (received_at, key))
        seed_approval(db, approve, key, 'demo_record_quotes', {}, f'{opened} 10:15:00', source='manual')
        if stage == 'quoted':
            continue
        chosen = vendors[winner]
        ordered_at = f'{opened} 11:00:00'
        quote = dict(db.execute('SELECT price,days FROM quotes WHERE request=? AND supplier=?', (key, chosen)).fetchone())
        approval = seed_approval(db, approve, key, 'create_order', {'supplier': chosen, 'quote': quote}, ordered_at, source='manual')
        lead = quote['days']
        promised = opened + timedelta(days=lead)
        db.execute('UPDATE orders SET created=?, promised=? WHERE request=?', (ordered_at, promised.isoformat(), key))
        approval['data'].update(created=ordered_at, promised=promised.isoformat())
        db.execute('UPDATE approvals SET result=? WHERE key=?', (json.dumps(approval, ensure_ascii=False), approval['key']))
        if stage in ('pending', 'delivered'):
            arrived = (promised + timedelta(days=1 if winner == 1 else 0)).isoformat()
            count = 3 if stage == 'pending' else quantity
            receipt = db.execute('INSERT INTO receipts (request,quantity,actor,created,key) VALUES (?,?,\'operator-demo\',?,?)',
                                 (key, count, f'{arrived} 08:00:00', str(uuid4()))).lastrowid
            if stage == 'delivered':
                # One late historical lot needed a replacement after inspection.
                bad = int(winner == 1)
                inspected = f'{arrived} 09:00:00'
                record_inspection(db, receipt, count-bad, bad, '포트 링크 불량' if bad else '', 'operator-demo', str(uuid4()), inspected)
                if bad:
                    replacement_day = (promised + timedelta(days=3)).isoformat()
                    replacement = db.execute('''INSERT INTO receipts (request,quantity,actor,created,key)
                                                VALUES (?,1,'operator-demo',?,?)''',
                                             (key, f'{replacement_day} 08:00:00', str(uuid4()))).lastrowid
                    record_inspection(db, replacement, 1, 0, '', 'operator-demo', str(uuid4()), f'{replacement_day} 09:00:00')


def seed_approval(db, approve, key, action, details, created, *, source='venfit'):
    approval_key = str(uuid4())
    row = db.execute('SELECT * FROM requests WHERE id=?', (key,)).fetchone()
    response = approve(db, row, {'key': approval_key, 'action': action, 'details': details}, 'buyer-demo', source=source)
    db.execute('UPDATE approvals SET created=? WHERE key=?', (created, approval_key))
    return response


def delivery(db, order_key):
    order = db.execute('SELECT quantity FROM orders WHERE request=?', (order_key,)).fetchone()
    if not order:
        raise DomainError('발주서를 찾을 수 없습니다.', 404)
    totals = dict(db.execute('''SELECT COALESCE(SUM(r.quantity),0) AS arrived,
        COALESCE(SUM(i.accepted),0) AS accepted, COALESCE(SUM(i.rejected),0) AS rejected,
        COALESCE(SUM(CASE WHEN i.receipt IS NULL THEN r.quantity ELSE 0 END),0) AS pending
        FROM receipts r LEFT JOIN inspections i ON i.receipt=r.id WHERE r.request=?''', (order_key,)).fetchone())
    remaining = order['quantity'] - totals['accepted'] - totals['pending']
    undelivered = max(0, order['quantity'] - totals['arrived'])
    if totals['accepted'] == order['quantity']:
        status = '납품 완료'
    elif totals['pending']:
        status = '검수 대기'
    elif totals['arrived']:
        status = '부분 납품'
    else:
        status = '미입고'
    return {**totals, 'received': totals['arrived'], 'remaining': remaining, 'undelivered': undelivered,
            'replacement': remaining - undelivered, 'status': status}


def operation_key(data):
    value = data.get('key')
    try:
        return str(UUID(value))
    except (ValueError, AttributeError, TypeError):
        raise DomainError('처리 요청 키를 확인하세요.') from None


def receive(db, order_key, data, actor):
    key = operation_key(data)
    quantity = data.get('quantity')
    if type(quantity) is not int or not 1 <= quantity <= 100000:
        raise DomainError('입고 수량을 1~100,000 사이의 정수로 입력하세요.')
    previous = db.execute('SELECT * FROM receipts WHERE key=?', (key,)).fetchone()
    if previous:
        if (previous['request'], previous['quantity'], previous['actor']) != (order_key, quantity, actor):
            raise DomainError('같은 입고 요청 키가 다른 내용에 사용됐습니다.', 409)
        return {'id': f"GR-{previous['id']:04d}"}
    if quantity > delivery(db, order_key)['remaining']:
        raise DomainError('입고할 수 있는 잔여 수량을 초과했습니다.', 409)
    receipt = db.execute('INSERT INTO receipts (request,quantity,actor,key) VALUES (?,?,?,?)',
                         (order_key, quantity, actor, key)).lastrowid
    return {'id': f'GR-{receipt:04d}'}


def record_inspection(db, receipt, accepted, rejected, reason, actor, key, created):
    db.execute('''INSERT INTO inspections (receipt,accepted,rejected,reason,actor,key,created)
                  VALUES (?,?,?,?,?,?,?)''', (receipt, accepted, rejected, reason, actor, key, created))
    if accepted:
        location = db.execute('''SELECT w.code, w.warehouse FROM receipts g JOIN requests r ON r.id=g.request
                                 JOIN work_orders w ON w.id=r.job WHERE g.id=?''', (receipt,)).fetchone()
        db.execute('INSERT INTO stock_movements (receipt,code,warehouse,quantity,created) VALUES (?,?,?,?,?)',
                   (receipt, location['code'], location['warehouse'], accepted, created))
        db.execute('UPDATE inventory SET stock=stock+? WHERE code=? AND warehouse=?',
                   (accepted, location['code'], location['warehouse']))


def inspect_receipt(db, receipt_key, data, actor):
    key = operation_key(data)
    accepted, rejected, reason = data.get('accepted'), data.get('rejected'), data.get('reason', '')
    if any(type(n) is not int or n < 0 or n > 100000 for n in (accepted, rejected)):
        raise DomainError('합격·불합격 수량을 0~100,000 사이의 정수로 입력하세요.')
    if not isinstance(reason, str) or len(reason.strip()) > 300 or (rejected and not reason.strip()):
        raise DomainError('불합격 수량이 있으면 사유를 입력하세요. 사유는 300자까지 입력할 수 있습니다.')
    reason = reason.strip()
    receipt = db.execute('SELECT quantity FROM receipts WHERE id=?', (receipt_key,)).fetchone()
    if not receipt:
        raise DomainError('입고 문서를 찾을 수 없습니다.', 404)
    result = {'id': f'GR-{receipt_key:04d}'}
    previous = db.execute('SELECT * FROM inspections WHERE key=?', (key,)).fetchone()
    if previous:
        if (previous['receipt'], previous['accepted'], previous['rejected'], previous['reason'], previous['actor']) == (receipt_key, accepted, rejected, reason, actor):
            return result
        raise DomainError('같은 검수 요청 키가 다른 내용에 사용됐습니다.', 409)
    if db.execute('SELECT 1 FROM inspections WHERE receipt=?', (receipt_key,)).fetchone():
        raise DomainError('이미 검수를 확정한 입고 문서입니다.', 409)
    if accepted + rejected != receipt['quantity']:
        raise DomainError('합격·불합격 수량의 합이 입고 수량과 같아야 합니다.')
    created = db.execute('SELECT CURRENT_TIMESTAMP').fetchone()[0]
    record_inspection(db, receipt_key, accepted, rejected, reason, actor, key, created)
    return result
