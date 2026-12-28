"""SQLite-backed crawl frontier (persistent job queue) and record store.

Every source adapter pushes *jobs* (kind, key) into one table. Workers claim jobs,
run them, and may push new jobs — so the crawl keeps expanding on its own
(CTFtime writeup -> original blog URL -> linked GitHub repo -> ...).
All state survives restarts; re-running a worker resumes where it stopped.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from contextlib import contextmanager
from urllib.parse import urlsplit

from .config import DATA, STATE_DB

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;

CREATE TABLE IF NOT EXISTS jobs(
  id        INTEGER PRIMARY KEY,
  kind      TEXT NOT NULL,
  key       TEXT NOT NULL,
  host      TEXT,
  priority  INTEGER NOT NULL DEFAULT 0,
  status    TEXT NOT NULL DEFAULT 'pending',   -- pending|running|done|failed|skipped
  attempts  INTEGER NOT NULL DEFAULT 0,
  not_before REAL NOT NULL DEFAULT 0,
  payload   TEXT,
  error     TEXT,
  created   REAL,
  updated   REAL,
  UNIQUE(kind, key)
);
CREATE INDEX IF NOT EXISTS jobs_claim ON jobs(kind, status, priority DESC, id);
CREATE INDEX IF NOT EXISTS jobs_host ON jobs(kind, status, host);

-- CTFtime structured data
CREATE TABLE IF NOT EXISTS ctftime_events(
  id INTEGER PRIMARY KEY, ctf_id INTEGER, title TEXT, start TEXT, finish TEXT,
  format TEXT, weight REAL, url TEXT, organizers TEXT, json TEXT);
CREATE TABLE IF NOT EXISTS ctftime_writeups(
  id INTEGER PRIMARY KEY, event_id INTEGER, event_name TEXT, task_id INTEGER,
  task_name TEXT, team_id INTEGER, team_name TEXT, user_id INTEGER, user_name TEXT,
  tags TEXT, original_url TEXT, content_html TEXT, content_md TEXT,
  listed REAL, fetched REAL);
CREATE TABLE IF NOT EXISTS ctftime_tasks(
  id INTEGER PRIMARY KEY, event_id INTEGER, event_name TEXT, name TEXT, points TEXT,
  tags TEXT, description_md TEXT, writeup_ids TEXT, fetched REAL);

-- GitHub repositories discovered by search / links / seeds
CREATE TABLE IF NOT EXISTS gh_repos(
  full_name TEXT PRIMARY KEY, stars INTEGER, size_kb INTEGER, license TEXT,
  description TEXT, topics TEXT, default_branch TEXT, pushed_at TEXT, created_at TEXT,
  fork INTEGER, archived INTEGER, found_by TEXT, commit_sha TEXT, cloned REAL,
  n_docs INTEGER, json TEXT);

-- Unified write-up documents from every source (the dataset itself)
CREATE TABLE IF NOT EXISTS documents(
  doc_id      TEXT PRIMARY KEY,   -- stable id: <source>:<locator-hash>
  source      TEXT NOT NULL,      -- ctftime | web | github | hf:<name> | ...
  source_url  TEXT,
  parent      TEXT,               -- e.g. ctftime writeup id, repo full_name
  title       TEXT,
  event       TEXT,
  event_id    INTEGER,            -- CTFtime event id when known
  year        INTEGER,
  category    TEXT,               -- normalized category (pwn, web, crypto, ...)
  task        TEXT,
  tags        TEXT,               -- JSON list
  author      TEXT,
  team        TEXT,
  language    TEXT,
  license     TEXT,
  role        TEXT,               -- writeup | index | challenge | solution-only
  content_md  TEXT,
  content_sha1 TEXT,
  n_chars     INTEGER,
  files       TEXT,               -- JSON list of related solve-script paths
  extra       TEXT,               -- JSON blob of source-specific fields
  fetched     REAL
);
CREATE INDEX IF NOT EXISTS docs_sha ON documents(content_sha1);
CREATE INDEX IF NOT EXISTS docs_event ON documents(event_id);
CREATE INDEX IF NOT EXISTS docs_source ON documents(source);
"""

_local = threading.local()


def connect() -> sqlite3.Connection:
    """One connection per thread; generous busy timeout so many workers can share the file."""
    con = getattr(_local, "con", None)
    if con is None:
        DATA.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(STATE_DB, timeout=120, isolation_level=None, check_same_thread=False)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA busy_timeout=120000")
        con.executescript(SCHEMA)
        _local.con = con
    return con


@contextmanager
def tx():
    con = connect()
    for attempt in range(20):
        try:
            con.execute("BEGIN IMMEDIATE")
            break
        except sqlite3.OperationalError:
            time.sleep(0.5 * (attempt + 1))
    try:
        yield con
        con.execute("COMMIT")
    except BaseException:
        con.execute("ROLLBACK")
        raise


def host_of(url: str) -> str:
    try:
        return (urlsplit(url).hostname or "").lower()
    except ValueError:
        return ""


# ---------------------------------------------------------------- job queue
def push(kind: str, key: str, payload: dict | None = None, priority: int = 0,
         host: str | None = None) -> bool:
    """Insert a job if it does not exist yet. Returns True when newly added."""
    now = time.time()
    with tx() as con:
        cur = con.execute(
            "INSERT OR IGNORE INTO jobs(kind,key,host,priority,payload,created,updated) "
            "VALUES(?,?,?,?,?,?,?)",
            (kind, key, host, priority, json.dumps(payload) if payload else None, now, now))
        return cur.rowcount > 0


def push_many(rows: list[tuple]) -> int:
    """rows: (kind, key, payload|None, priority, host|None)"""
    now = time.time()
    with tx() as con:
        cur = con.executemany(
            "INSERT OR IGNORE INTO jobs(kind,key,host,priority,payload,created,updated) "
            "VALUES(?,?,?,?,?,?,?)",
            [(k, key, h, p, json.dumps(pl) if pl else None, now, now) for k, key, pl, p, h in rows])
        return cur.rowcount


def claim(kind: str, exclude_hosts: set[str] | None = None) -> sqlite3.Row | None:
    """Atomically take the highest-priority pending job of a kind."""
    now = time.time()
    with tx() as con:
        q = ("SELECT id FROM jobs WHERE kind=? AND status='pending' AND not_before<=?")
        args: list = [kind, now]
        if exclude_hosts:
            q += " AND (host IS NULL OR host NOT IN (%s))" % ",".join("?" * len(exclude_hosts))
            args += list(exclude_hosts)
        q += " ORDER BY priority DESC, id LIMIT 1"
        row = con.execute(q, args).fetchone()
        if not row:
            return None
        con.execute("UPDATE jobs SET status='running', attempts=attempts+1, updated=? WHERE id=?",
                    (now, row["id"]))
        return con.execute("SELECT * FROM jobs WHERE id=?", (row["id"],)).fetchone()


def claim_any(kinds: list[str]) -> sqlite3.Row | None:
    """Claim the single highest-priority pending job across several kinds (one query)."""
    now = time.time()
    with tx() as con:
        ph = ",".join("?" * len(kinds))
        row = con.execute(
            f"SELECT id FROM jobs WHERE kind IN ({ph}) AND status='pending' AND not_before<=? "
            "ORDER BY priority DESC, id LIMIT 1", (*kinds, now)).fetchone()
        if not row:
            return None
        con.execute("UPDATE jobs SET status='running', attempts=attempts+1, updated=? WHERE id=?",
                    (now, row["id"]))
        return con.execute("SELECT * FROM jobs WHERE id=?", (row["id"],)).fetchone()


def finish(job_id: int, status: str = "done", error: str | None = None) -> None:
    with tx() as con:
        con.execute("UPDATE jobs SET status=?, error=?, updated=? WHERE id=?",
                    (status, (error or "")[:2000] or None, time.time(), job_id))


def retry_later(job_id: int, delay: float, error: str, max_attempts: int = 6) -> None:
    with tx() as con:
        row = con.execute("SELECT attempts FROM jobs WHERE id=?", (job_id,)).fetchone()
        if row and row["attempts"] >= max_attempts:
            con.execute("UPDATE jobs SET status='failed', error=?, updated=? WHERE id=?",
                        (error[:2000], time.time(), job_id))
        else:
            con.execute("UPDATE jobs SET status='pending', not_before=?, error=?, updated=? "
                        "WHERE id=?", (time.time() + delay, error[:2000], time.time(), job_id))


def release(job_id: int, note: str | None = None) -> None:
    """Hand a claimed job back to the queue untouched (another lane will take it)."""
    with tx() as con:
        con.execute("UPDATE jobs SET status='pending', attempts=MAX(attempts-1,0), error=?, updated=? WHERE id=?",
                    ((note or "")[:2000] or None, time.time(), job_id))


def reset_running(kinds: list[str]) -> int:
    """After a crash/restart, put orphaned 'running' jobs back in the queue."""
    with tx() as con:
        cur = con.execute(
            "UPDATE jobs SET status='pending' WHERE status='running' AND kind IN (%s)"
            % ",".join("?" * len(kinds)), kinds)
        return cur.rowcount


def stats() -> list[sqlite3.Row]:
    return connect().execute(
        "SELECT kind, status, COUNT(*) n FROM jobs GROUP BY kind, status ORDER BY kind, status"
    ).fetchall()


# ---------------------------------------------------------------- documents
def upsert_document(doc: dict) -> None:
    cols = ["doc_id", "source", "source_url", "parent", "title", "event", "event_id", "year",
            "category", "task", "tags", "author", "team", "language", "license", "role",
            "content_md", "content_sha1", "n_chars", "files", "extra", "fetched"]
    d = {c: doc.get(c) for c in cols}
    for c in ("tags", "files", "extra"):
        if d[c] is not None and not isinstance(d[c], str):
            d[c] = json.dumps(d[c], ensure_ascii=False)
    d["fetched"] = d["fetched"] or time.time()
    with tx() as con:
        con.execute(
            "INSERT OR REPLACE INTO documents(%s) VALUES(%s)" % (",".join(cols), ",".join("?" * len(cols))),
            [d[c] for c in cols])
