"""Start both independent ERP services for local development."""
import argparse
import os
import secrets
import socket
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from time import sleep

if __package__:
    from . import purchasing, rfq_mail
    from .mail_protocol import MAIL_PORT
    from .service_core import connect, transaction
else:
    import purchasing
    import rfq_mail
    from mail_protocol import MAIL_PORT
    from service_core import connect, transaction


def migrate_mail(purchase_path, mail_path):
    """Copy the old monolith's mail records once, using a read-only source."""
    with closing(connect(mail_path)) as dest, transaction(dest):
        if dest.execute("SELECT 1 FROM legacy_import").fetchone():
            return
        with closing(sqlite3.connect(purchase_path.resolve().as_uri() + "?mode=ro", uri=True)) as source:
            source.execute("BEGIN")
            if not source.execute("SELECT 1 FROM sqlite_schema WHERE name='mail_document'").fetchone():
                return
            if dest.execute("SELECT 1 FROM mail_document LIMIT 1").fetchone():
                raise RuntimeError("기존 메일을 가져오려면 비어 있는 메일 DB를 지정하세요.")
            queries = {
                "attachment": """SELECT a.* FROM attachment a WHERE EXISTS (
                    SELECT 1 FROM mail_document d WHERE (d.company_id,d.attachment_id)=(a.company_id,a.id))""",
                "mail_document": "SELECT * FROM mail_document",
                "mail_delivery": "SELECT * FROM mail_delivery",
                "mail_attempt": "SELECT * FROM mail_attempt",
                "audit_event": "SELECT * FROM audit_event WHERE entity='mail_document'",
            }
            for table, sql in queries.items():
                rows = source.execute(sql)
                placeholders = ",".join("?" for _ in rows.description)
                dest.executemany(f"INSERT INTO {table} VALUES ({placeholders})", rows)
            dest.execute("INSERT INTO legacy_import VALUES (1)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--setup", action="store_true", help="prepare both stores and copy legacy mail, then exit")
    parser.add_argument("--db", type=Path, default=purchasing.ROOT / "erp-second.sqlite3")
    parser.add_argument("--mail-db", type=Path, default=rfq_mail.DATABASE)
    parser.add_argument("--port", type=int, default=8768)
    parser.add_argument("--mail-port", type=int, default=MAIL_PORT)
    args = parser.parse_args()
    if args.db.resolve() == args.mail_db.resolve():
        parser.error("구매 DB와 메일 DB에 서로 다른 파일을 지정하세요.")
    if args.port == args.mail_port:
        parser.error("구매 서비스와 메일 서비스에 서로 다른 포트를 지정하세요.")
    if not args.setup:
        for port in (args.port, args.mail_port):
            with socket.socket() as probe:
                probe.settimeout(0.3)
                if probe.connect_ex(("127.0.0.1", port)) == 0:
                    parser.error(f"{port} 포트가 사용 중입니다. 기존 서버를 종료하거나 다른 포트를 지정하세요.")
    purchasing.initialize(args.db)
    rfq_mail.initialize(args.mail_db)
    migrate_mail(args.db, args.mail_db)
    if args.setup:
        print(f"ERP_second DB: {args.db}\nRFQ mail DB: {args.mail_db}")
        return
    env = os.environ.copy()
    env.setdefault("ERP_SECOND_SERVICE_TOKEN", secrets.token_urlsafe(32))
    commands = (
        ("rfq_mail.py", "--db", args.mail_db, "--port", args.mail_port),
        ("server.py", "--db", args.db, "--port", args.port, "--mail-port", args.mail_port),
    )
    processes = []
    try:
        for script, *arguments in commands:
            processes.append(subprocess.Popen(
                [sys.executable, "-B", str(purchasing.ROOT / script), *map(str, arguments)], env=env
            ))
        mail, purchase = processes
        reported = False
        while purchase.poll() is None:
            if not reported and mail.poll() is not None:
                print("RFQ 메일이 종료되었습니다. 구매 서비스는 계속 실행됩니다.", file=sys.stderr, flush=True)
                reported = True
            sleep(0.2)
        return purchase.returncode
    except KeyboardInterrupt:
        return 0
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            process.wait()


if __name__ == "__main__":
    sys.exit(main())
