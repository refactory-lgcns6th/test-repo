"""SQLite transactions and validation shared by the local ERP services."""
import sqlite3
from contextlib import contextmanager

MAX_QUANTITY = 1_000_000_000

class DomainError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def connect(path, *, uri=False):
    db = sqlite3.connect(path, isolation_level=None, uri=uri)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


@contextmanager
def transaction(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def text(data, field, limit=120):
    value = data.get(field)
    if not isinstance(value, str) or not (0 < len(value) <= limit) or not value.strip():
        raise DomainError(f"{field} 값을 확인하세요.")
    if "\x00" in value or any(0xD800 <= ord(char) <= 0xDFFF for char in value):
        raise DomainError(f"{field} 값에 지원하지 않는 문자가 있습니다.")
    return value.strip()


def integer(data, field, minimum=1, maximum=MAX_QUANTITY):
    value = data.get(field)
    if type(value) is not int or not minimum <= value <= maximum:
        raise DomainError(f"{field} 값은 {minimum}~{maximum} 사이의 정수여야 합니다.")
    return value


def records(db, sql, parameters=()):
    return [dict(row) for row in db.execute(sql, parameters)]


def found(row):
    if row is None:
        raise DomainError("문서를 찾을 수 없습니다.", 404)
    return row


def require_role(user, role):
    if user["role"] != role:
        raise DomainError("현재 계정에서 사용할 수 없는 작업입니다.", 403)


def scope(user):
    return user["company_id"], user["plant_code"], user["login"]
