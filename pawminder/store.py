"""Task storage: one SQLite file at ~/.local/share/pawminder/tasks.db."""

from __future__ import annotations

import os
import sqlite3
import time as _time
from dataclasses import dataclass
from datetime import date, time
from typing import Optional


def data_dir():
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    path = os.path.join(base, "pawminder")
    os.makedirs(path, exist_ok=True)
    # move tasks over from the project's earlier name, once
    old = os.path.join(base, "marasi")
    if os.path.isfile(os.path.join(old, "tasks.db")) and not os.path.exists(os.path.join(path, "tasks.db")):
        for name in ("tasks.db", "tasks.db-wal", "tasks.db-shm"):
            if os.path.exists(os.path.join(old, name)):
                os.rename(os.path.join(old, name), os.path.join(path, name))
        try:
            os.remove(os.path.join(old, "marasi.png"))
            os.rmdir(old)
        except OSError:
            pass
    return path


def default_db_path():
    return os.path.join(data_dir(), "tasks.db")


@dataclass
class Task:
    id: int
    text: str
    due: Optional[date]
    at: Optional[time]
    done: bool
    created: float
    done_at: Optional[float]


SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT NOT NULL,
    due TEXT,
    at TEXT,
    done INTEGER NOT NULL DEFAULT 0,
    created REAL NOT NULL,
    done_at REAL
);
CREATE TABLE IF NOT EXISTS sent (
    key TEXT PRIMARY KEY,
    at REAL NOT NULL
);
"""


def _row(r):
    return Task(
        id=r[0], text=r[1],
        due=date.fromisoformat(r[2]) if r[2] else None,
        at=time.fromisoformat(r[3]) if r[3] else None,
        done=bool(r[4]), created=r[5], done_at=r[6],
    )


class Store:
    def __init__(self, path=None):
        self.path = path or default_db_path()
        self.db = sqlite3.connect(self.path, timeout=5)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)
        self.db.commit()

    def close(self):
        self.db.close()

    # tasks ---------------------------------------------------------------
    def add(self, text, due=None, at=None):
        text = " ".join(text.split())
        if not text:
            raise ValueError("A task needs some text")
        cur = self.db.execute(
            "INSERT INTO tasks (text, due, at, created) VALUES (?, ?, ?, ?)",
            (text, due.isoformat() if due else None,
             at.strftime("%H:%M") if at else None, _time.time()))
        self.db.commit()
        return cur.lastrowid

    def get(self, task_id):
        r = self.db.execute(
            "SELECT id, text, due, at, done, created, done_at FROM tasks WHERE id = ?",
            (task_id,)).fetchone()
        return _row(r) if r else None

    def tasks(self, include_done=False):
        q = "SELECT id, text, due, at, done, created, done_at FROM tasks"
        if not include_done:
            q += " WHERE done = 0"
        q += " ORDER BY done, due IS NULL, due, at IS NULL, at, id"
        return [_row(r) for r in self.db.execute(q)]

    def set_done(self, task_id, done=True):
        cur = self.db.execute(
            "UPDATE tasks SET done = ?, done_at = ? WHERE id = ?",
            (1 if done else 0, _time.time() if done else None, task_id))
        self.db.commit()
        return cur.rowcount > 0

    def update(self, task_id, text=None, due=..., at=...):
        t = self.get(task_id)
        if not t:
            return False
        text = t.text if text is None else " ".join(text.split())
        due = t.due if due is ... else due
        at = t.at if at is ... else at
        self.db.execute(
            "UPDATE tasks SET text = ?, due = ?, at = ? WHERE id = ?",
            (text, due.isoformat() if due else None,
             at.strftime("%H:%M") if at else None, task_id))
        self.db.commit()
        return True

    def delete(self, task_id):
        cur = self.db.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        self.db.commit()
        return cur.rowcount > 0

    def clear_done(self):
        cur = self.db.execute("DELETE FROM tasks WHERE done = 1")
        self.db.commit()
        return cur.rowcount

    # reminder bookkeeping ------------------------------------------------
    def was_sent(self, key):
        return self.db.execute("SELECT 1 FROM sent WHERE key = ?", (key,)).fetchone() is not None

    def mark_sent(self, key):
        """Claim a reminder key. Returns False if someone else already did."""
        try:
            self.db.execute("INSERT INTO sent (key, at) VALUES (?, ?)", (key, _time.time()))
            self.db.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def prune_sent(self, older_than_days=60):
        self.db.execute("DELETE FROM sent WHERE at < ?", (_time.time() - older_than_days * 86400,))
        self.db.commit()
