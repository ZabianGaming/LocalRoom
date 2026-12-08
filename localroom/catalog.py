"""Transactional recipe storage. Originals are referenced, never imported by copy."""
from pathlib import Path
import sqlite3
from .state import History

class Catalog:
    def __init__(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if version not in (0, 1):
            raise ValueError(f"Unsupported catalog version {version}")
        with self.db:
            self.db.execute("CREATE TABLE IF NOT EXISTS photos (path TEXT PRIMARY KEY, history TEXT NOT NULL, updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
            self.db.execute("PRAGMA user_version=1")

    def load(self, path):
        row = self.db.execute("SELECT history FROM photos WHERE path=?", (str(Path(path).resolve()),)).fetchone()
        return History.loads(row[0]) if row else History()

    def save(self, path, history):
        with self.db:
            self.db.execute("INSERT INTO photos(path,history) VALUES (?,?) ON CONFLICT(path) DO UPDATE SET history=excluded.history, updated=CURRENT_TIMESTAMP", (str(Path(path).resolve()), history.dumps()))

    def recent(self):
        return [row[0] for row in self.db.execute("SELECT path FROM photos ORDER BY updated DESC LIMIT 100")]

    def close(self):
        self.db.close()
