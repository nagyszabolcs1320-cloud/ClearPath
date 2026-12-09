import os
import sqlite3
import time
from datetime import datetime

SCHEMA = """
CREATE TABLE IF NOT EXISTS trackers(
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    preset TEXT NOT NULL,
    started REAL NOT NULL,
    best REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS relapses(
    id INTEGER PRIMARY KEY,
    tracker_id INTEGER NOT NULL,
    at REAL NOT NULL,
    streak REAL NOT NULL,
    note TEXT
);
CREATE TABLE IF NOT EXISTS cravings(
    id INTEGER PRIMARY KEY,
    tracker_id INTEGER NOT NULL,
    at REAL NOT NULL,
    intensity INTEGER,
    resisted INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS contacts(
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    phone TEXT NOT NULL
);
"""


class Store:
    """Local-only SQLite storage. Nothing leaves the device."""

    def __init__(self, path=None):
        if path is None:
            folder = os.getenv("FLET_APP_STORAGE_DATA", ".")
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, "clearpath.db")
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()

    def _all(self, sql, args=()):
        return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    # trackers
    def add_tracker(self, name, preset, started=None):
        cur = self.db.execute(
            "INSERT INTO trackers(name, preset, started) VALUES (?,?,?)",
            (name, preset, started if started is not None else time.time()),
        )
        self.db.commit()
        return cur.lastrowid

    def trackers(self):
        return self._all("SELECT * FROM trackers ORDER BY id")

    def relapse(self, tid, note=""):
        row = self.db.execute(
            "SELECT started, best FROM trackers WHERE id=?", (tid,)
        ).fetchone()
        if not row:
            return
        now = time.time()
        streak = now - row["started"]
        self.db.execute(
            "INSERT INTO relapses(tracker_id, at, streak, note) VALUES (?,?,?,?)",
            (tid, now, streak, note),
        )
        self.db.execute(
            "UPDATE trackers SET started=?, best=? WHERE id=?",
            (now, max(row["best"], streak), tid),
        )
        self.db.commit()

    def delete_tracker(self, tid):
        for table in ("relapses", "cravings"):
            self.db.execute(f"DELETE FROM {table} WHERE tracker_id=?", (tid,))
        self.db.execute("DELETE FROM trackers WHERE id=?", (tid,))
        self.db.commit()

    # cravings
    def log_craving(self, tid, intensity, resisted):
        self.db.execute(
            "INSERT INTO cravings(tracker_id, at, intensity, resisted) VALUES (?,?,?,?)",
            (tid, time.time(), intensity, 1 if resisted else 0),
        )
        self.db.commit()

    def cravings_by_day(self, tid, days=7):
        """Resisted cravings per day, oldest first, length == days."""
        counts = [0] * days
        today = datetime.now().date()
        rows = self._all(
            "SELECT at FROM cravings WHERE tracker_id=? AND resisted=1 AND at>?",
            (tid, time.time() - (days + 1) * 86400),
        )
        for r in rows:
            age = (today - datetime.fromtimestamp(r["at"]).date()).days
            if 0 <= age < days:
                counts[days - 1 - age] += 1
        return counts

    def relapse_count(self, tid):
        return self.db.execute(
            "SELECT COUNT(*) FROM relapses WHERE tracker_id=?", (tid,)
        ).fetchone()[0]

    def resisted_count(self, tid):
        return self.db.execute(
            "SELECT COUNT(*) FROM cravings WHERE tracker_id=? AND resisted=1", (tid,)
        ).fetchone()[0]

    # contacts
    def add_contact(self, name, phone):
        self.db.execute("INSERT INTO contacts(name, phone) VALUES (?,?)", (name, phone))
        self.db.commit()

    def contacts(self):
        return self._all("SELECT * FROM contacts ORDER BY id")

    def delete_contact(self, cid):
        self.db.execute("DELETE FROM contacts WHERE id=?", (cid,))
        self.db.commit()
