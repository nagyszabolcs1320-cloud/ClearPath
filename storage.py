import os
import sqlite3
import time
from datetime import datetime

APP_ID = "clearpath"
BACKUP_VERSION = 2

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
CREATE TABLE IF NOT EXISTS settings(
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

TABLES = {
    "trackers": ["id", "name", "preset", "started", "best"],
    "relapses": ["id", "tracker_id", "at", "streak", "note"],
    "cravings": ["id", "tracker_id", "at", "intensity", "resisted"],
    "contacts": ["id", "name", "phone"],
}


class Store:
    """Local-only SQLite storage. Nothing leaves the device unless you export a backup."""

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

    # settings
    def get_setting(self, key, default=None):
        row = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key, value):
        self.db.execute(
            "INSERT INTO settings(key, value) VALUES (?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, str(value)),
        )
        self.db.commit()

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

    # reset
    def reset_data(self):
        """Delete all trackers, history and contacts. App settings are kept."""
        for table in TABLES:
            self.db.execute(f"DELETE FROM {table}")
        self.db.commit()

    # backup
    def export_data(self):
        data = {"app": APP_ID, "version": BACKUP_VERSION, "exported": time.time()}
        for table in TABLES:
            data[table] = self._all(f"SELECT * FROM {table} ORDER BY id")
        data["settings"] = {
            r["key"]: r["value"] for r in self._all("SELECT key, value FROM settings")
        }
        return data

    def import_data(self, data):
        """Replace all data with a backup. All or nothing: a bad file changes nothing."""
        if not isinstance(data, dict) or data.get("app") != APP_ID:
            raise ValueError("Not a ClearPath backup")
        rows = {}
        for table, cols in TABLES.items():
            items = data.get(table, [])
            if not isinstance(items, list):
                raise ValueError("Backup is damaged")
            clean = []
            for item in items:
                if not isinstance(item, dict) or any(c not in item for c in cols if c != "note"):
                    raise ValueError("Backup is damaged")
                clean.append(tuple(item.get(c) for c in cols))
            rows[table] = clean
        settings = data.get("settings", {})
        if not isinstance(settings, dict):
            raise ValueError("Backup is damaged")
        try:
            self.db.execute("BEGIN")
            for table, cols in TABLES.items():
                self.db.execute(f"DELETE FROM {table}")
                marks = ",".join("?" * len(cols))
                self.db.executemany(
                    f"INSERT INTO {table}({','.join(cols)}) VALUES ({marks})", rows[table]
                )
            self.db.execute("DELETE FROM settings")
            self.db.executemany(
                "INSERT INTO settings(key, value) VALUES (?,?)",
                [(str(k), str(v)) for k, v in settings.items()],
            )
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
