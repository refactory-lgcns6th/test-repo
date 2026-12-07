"""kit/events.py: 아웃박스는 커밋된 것만 한 번 발행하고, 같은 이벤트가 다시 와도 한 번만 반영한다."""
import queue
import tempfile
import unittest
from pathlib import Path

from tests.support import eventually
from kit import events
from kit.web import Store

SCHEMA = """
CREATE TABLE outbox_event (seq INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE, topic TEXT NOT NULL, key TEXT NOT NULL, body TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, published_at TEXT) STRICT;
CREATE TABLE processed_event (id TEXT PRIMARY KEY, processed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP) STRICT;
CREATE TABLE counter (n INTEGER NOT NULL) STRICT;
INSERT INTO counter VALUES (0);
"""


class EventsTest(unittest.TestCase):
    def setUp(self):
        here = Path(tempfile.mkdtemp(prefix="mock-erp-events-"))
        (here / "schema.sql").write_text(SCHEMA, encoding="utf-8")
        self.store = Store("UNUSED_DB_ENV", here, "t.sqlite3", "UNUSED_SEED_ENV")
        self.store.init()

    def unpublished(self) -> int:
        with self.store.read() as c:
            return c.execute("SELECT count(*) FROM outbox_event WHERE published_at IS NULL").fetchone()[0]

    def test_relay_publishes_committed_events_once(self):
        got = queue.Queue()
        events._local["t.events"].append(got)
        with self.store.write() as c:
            events.emit(c, "t.events", "Done", 1, {"x": 1})
        try:
            with self.store.write() as c:
                events.emit(c, "t.events", "RolledBack", 2, {})
                raise RuntimeError("롤백")
        except RuntimeError:
            pass
        events.start_relay(self.store)
        self.assertIn('"Done"', got.get(timeout=3))
        eventually(lambda: self.unpublished() == 0)
        self.assertTrue(got.empty(), "롤백된 이벤트는 발행되지 않는다")

    def test_redelivery_is_applied_once(self):
        body = '{"id": "e1", "type": "Inc", "key": "1", "data": {}}'
        bump = {"Inc": lambda c, e: c.execute("UPDATE counter SET n = n + 1")}
        self.assertTrue(events.handle(self.store, bump, body))
        self.assertFalse(events.handle(self.store, bump, body), "같은 이벤트 id 는 다시 반영하지 않음")
        self.assertFalse(events.handle(self.store, bump, '{"id": "e2", "type": "Other", "key": "1", "data": {}}'), "모르는 타입은 무시")
        with self.store.read() as c:
            self.assertEqual(c.execute("SELECT n FROM counter").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
