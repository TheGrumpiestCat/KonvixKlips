"""SQLite library: sessions, candidate clips and cached transcripts."""
import sqlite3
import threading

from .paths import DATA

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions(
  id INTEGER PRIMARY KEY, name TEXT, path TEXT, game TEXT, tracks TEXT, sensitivity INTEGER,
  duration REAL, created TEXT DEFAULT (datetime('now', 'localtime')),
  status TEXT, phase TEXT, progress REAL DEFAULT 0, error TEXT, ai_fallback INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS candidates(
  id INTEGER PRIMARY KEY, session_id INTEGER, peak REAL, win_start REAL, win_end REAL,
  signals TEXT, ai TEXT, score REAL, badges TEXT, clip_start REAL, clip_end REAL,
  status TEXT DEFAULT 'new', merged_into INTEGER, rank INTEGER);
CREATE TABLE IF NOT EXISTS transcripts(
  session_id INTEGER, track INTEGER, win_start REAL, win_end REAL, model TEXT, words TEXT,
  PRIMARY KEY(session_id, track, win_start, win_end, model));
"""

_local = threading.local()


def conn():
    c = getattr(_local, "c", None)
    if c is None:
        c = sqlite3.connect(DATA / "konvix.db", timeout=30, isolation_level=None)  # autocommit
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        _local.c = c
    return c


def q(sql, *args):
    return [dict(r) for r in conn().execute(sql, args)]


def one(sql, *args):
    rows = q(sql, *args)
    return rows[0] if rows else None


def x(sql, *args):
    return conn().execute(sql, args).lastrowid


def init():
    conn().executescript(SCHEMA)
    # A scan that was running when the engine closed can't still be running now.
    x("UPDATE sessions SET status='interrupted', phase='Stopped when the engine closed' "
      "WHERE status IN ('queued','running')")
