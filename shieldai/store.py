import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path


class Store:
    def __init__(self, filename):
        self.filename = Path(filename)
        self.filename.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS invoices (
                    id TEXT PRIMARY KEY, owner TEXT NOT NULL, address TEXT NOT NULL UNIQUE,
                    amount_zat INTEGER NOT NULL, state TEXT NOT NULL DEFAULT 'ready', order_id TEXT
                );
                CREATE TABLE IF NOT EXISTS authorizations (
                    reference TEXT PRIMARY KEY
                );
            """)

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.filename)) as db, db:
            db.row_factory = sqlite3.Row
            yield db

    def invoice(self, reference, owner):
        with self.connect() as db:
            return db.execute("SELECT * FROM invoices WHERE id = ? AND owner = ?", (reference, owner)).fetchone()

    def add(self, reference, owner, address, amount_zat):
        with self.connect() as db:
            db.execute("INSERT INTO invoices (id, owner, address, amount_zat) VALUES (?, ?, ?, ?)",
                       (reference, owner, address, amount_zat))

    def has_budget(self, maximum):
        with self.connect() as db:
            return db.execute("SELECT COUNT(*) FROM authorizations").fetchone()[0] < maximum

    def claim(self, reference, owner, maximum):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            changed = db.execute("UPDATE invoices SET state = 'submitting' WHERE id = ? AND owner = ? AND state = 'ready'",
                                 (reference, owner)).rowcount
            if not changed:
                return "used"
            count = db.execute("SELECT COUNT(*) FROM authorizations").fetchone()[0]
            if count >= maximum:
                db.rollback()
                return "budget"
            db.execute("INSERT INTO authorizations VALUES (?)", (reference,))
            return "claimed"

    def order(self, reference, order_id, state="ordered"):
        with self.connect() as db:
            db.execute("UPDATE invoices SET state = ?, order_id = ? WHERE id = ? AND state IN ('submitting', 'ordered')",
                       (state, order_id, reference))
