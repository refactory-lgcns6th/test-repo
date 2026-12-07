"""회사 안 서비스끼리 주고받는 이벤트: 트랜잭셔널 아웃박스 → 릴레이 → 컨슈머.

KAFKA_BOOTSTRAP_SERVERS 가 있으면 그 회사의 Kafka 로 보내고, 없으면 이 프로세스 안 큐로 보낸다
(로컬 run.py 와 테스트는 서비스를 한 프로세스에 띄우므로 pip 없이 돈다).
조회·검증은 여전히 서비스 API(kit.web.call)로 한다. 이벤트는 이미 일어난 상태 변화를 알리는 데만 쓴다.
"""
import json
import os
import queue
import sys
import threading
import time
import uuid
from collections import defaultdict
from datetime import datetime

BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP_SERVERS")
# shortcut: 프로세스 안 큐는 같은 프로세스의 구독자에게만 간다(서비스 하나만 띄우면 이벤트가 버려짐), 따로 띄울 땐 Kafka 를 쓴다
_local: dict[str, list[queue.Queue]] = defaultdict(list)
_producer = None


def log(msg: str):
    print(f"[events] {msg}", file=sys.stderr, flush=True)


def emit(c, topic: str, type_: str, key, data: dict):
    """상태 변경과 같은 트랜잭션 c 에서 아웃박스에 쓴다. 커밋돼야만 발행된다."""
    event = {"id": uuid.uuid4().hex, "type": type_, "key": str(key),
             "occurred_at": datetime.now().isoformat(timespec="seconds"), "data": data}
    c.execute("INSERT INTO outbox_event(id, topic, key, body) VALUES (?,?,?,?)",
              (event["id"], topic, event["key"], json.dumps(event, ensure_ascii=False)))


def _publish(topic: str, key: str, body: str):
    global _producer
    if not BOOTSTRAP:
        for q in _local[topic]:
            q.put(body)
        return
    if _producer is None:
        from kafka import KafkaProducer
        _producer = KafkaProducer(bootstrap_servers=BOOTSTRAP, acks="all")
    _producer.send(topic, key=key.encode(), value=body.encode()).get(timeout=10)


def start_relay(store):
    """아웃박스의 미발행 이벤트를 순서대로 발행한다. 실패하면 잠시 뒤 다시 시도한다(최소 1회 전달)."""
    def loop():
        while True:
            try:
                with store.read() as c:
                    batch = c.execute("SELECT seq, topic, key, body FROM outbox_event WHERE published_at IS NULL ORDER BY seq LIMIT 100").fetchall()
                for seq, topic, key, body in batch:
                    _publish(topic, key, body)
                    with store.write() as c:
                        c.execute("UPDATE outbox_event SET published_at=CURRENT_TIMESTAMP WHERE seq=?", (seq,))
                if not batch:
                    time.sleep(0.1)
            except Exception as e:
                log(f"발행 실패, 2초 뒤 다시 시도: {e!r}")
                time.sleep(2)
    threading.Thread(target=loop, name="outbox-relay", daemon=True).start()


def handle(store, handlers: dict, body) -> bool:
    """이벤트 하나를 처리한다. 처리 기록과 핸들러의 변경을 한 트랜잭션에 묶어 같은 이벤트는 한 번만 반영한다."""
    event = json.loads(body)
    fn = handlers.get(event["type"])
    if not fn:
        return False
    with store.write() as c:
        if c.execute("INSERT OR IGNORE INTO processed_event(id) VALUES (?)", (event["id"],)).rowcount == 0:
            return False
        fn(c, event)
    return True


def _handle_until_done(store, handlers, body):
    # shortcut: DLQ 없음, 실패하는 이벤트는 성공할 때까지 재시도해서 뒤 이벤트가 밀린다, 운영이면 DLQ 토픽을 둔다
    delay = 0.5
    while True:
        try:
            return handle(store, handlers, body)
        except Exception as e:
            log(f"처리 실패, {delay}초 뒤 다시 시도: {e!r}")
            time.sleep(delay)
            delay = min(delay * 2, 30)


def consume(store, group: str, topics: list[str], handlers: dict):
    """topics 를 구독해 handlers[event type](c, event) 를 부른다. group 은 서비스 이름(Kafka 컨슈머 그룹)."""
    q = queue.Queue()
    if not BOOTSTRAP:
        for t in topics:  # 스레드가 뜨기 전에 등록해야 그 사이 발행된 이벤트를 놓치지 않는다
            _local[t].append(q)

    def local():
        while True:
            _handle_until_done(store, handlers, q.get())

    def kafka():
        from kafka import KafkaConsumer
        while True:
            try:
                consumer = KafkaConsumer(*topics, bootstrap_servers=BOOTSTRAP, group_id=group,
                                         enable_auto_commit=False, auto_offset_reset="earliest")
                for msg in consumer:
                    _handle_until_done(store, handlers, msg.value)
                    consumer.commit()
            except Exception as e:
                log(f"{group} 컨슈머 재연결, 3초 뒤: {e!r}")
                time.sleep(3)

    threading.Thread(target=kafka if BOOTSTRAP else local, name=f"consumer-{group}", daemon=True).start()
