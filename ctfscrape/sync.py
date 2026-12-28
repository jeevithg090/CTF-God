"""Ship the dataset to the Hugging Face dataset repo in batches, so the local disk stays small.

One `sync_once()`:
  1. takes up to BATCH_DOCS documents that still hold their text in state.db,
  2. normalizes them with the same rules as `build` (CTFtime event resolution, content-based
     category fallback, exact-duplicate detection against everything already uploaded),
  3. builds  data/<batch>.parquet  (unique write-ups, full content) and
     duplicates/<batch>.parquet  (metadata only) in memory and commits them, with the updated
     stats.json and dataset card, to the Hugging Face repo in a single commit,
  4. ONLY after the commit succeeded: records each doc's id + content hash in synced_docs /
     synced_sha (enough for de-duplication) and deletes its row from documents,
  5. hands the freed database pages back to the disk.

If anything fails before the commit completes, nothing is deleted locally; the next run retries.
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import time

from . import config, db, hfstore
from .classify import category_from_content
from .events import EventResolver
from .records import DOC_COLS, as_int, link_event, loads, render_body

BATCH_DOCS = 15000

SCHEMA = """
CREATE TABLE IF NOT EXISTS synced_docs(doc_id TEXT PRIMARY KEY, content_sha1 TEXT, path TEXT,
  canonical_id TEXT, batch TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS synced_sha(sha1 TEXT PRIMARY KEY, doc_id TEXT, path TEXT);
"""

# Once a document is uploaded its whole row goes: the Parquet shard holds its metadata, and
# synced_docs / synced_sha are all that de-duplication needs. The sha1 check skips a row that a
# worker re-wrote with different content after we read it (that version goes in the next batch).
PRUNE_SQL = "DELETE FROM documents WHERE doc_id=? AND content_sha1 IS ?"

log = logging.getLogger("sync")


def sync_once(limit: int = BATCH_DOCS) -> int:
    """Upload one batch. Returns the number of documents handled (0 = nothing left to sync)."""
    con = db.connect()
    con.executescript(SCHEMA)
    rows = con.execute("SELECT %s FROM documents WHERE content_md IS NOT NULL ORDER BY fetched LIMIT ?"
                       % ",".join(DOC_COLS), (limit,)).fetchall()
    if not rows:
        return 0
    resolver = EventResolver(con.execute("SELECT * FROM ctftime_events").fetchall())
    batch = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    shard = f"data/{batch}.parquet"
    data_rows, dup_rows, done, prune_only = [], [], [], []
    seen_in_batch: dict[str, tuple[str, str]] = {}

    for row in rows:
        d = {c: row[c] for c in DOC_COLS}
        sha1 = d["content_sha1"]
        prev = con.execute("SELECT content_sha1 FROM synced_docs WHERE doc_id=?", (d["doc_id"],)).fetchone()
        if prev and prev[0] == sha1:          # already uploaded; text came back via a re-crawl
            prune_only.append((d["doc_id"], sha1))
            continue
        extra = loads(d["extra"], {}) or {}
        content = d["content_md"] or ""
        rec = {"doc_id": d["doc_id"], "source": d["source"], "source_url": d["source_url"],
               "parent": d["parent"], "title": d["title"], **link_event(d, extra, resolver),
               "category": d["category"] or category_from_content(content),
               "task": d["task"], "tags": loads(d["tags"], []) or [], "author": d["author"],
               "team": d["team"], "language": d["language"], "license": d["license"],
               "role": d["role"], "content_sha1": sha1, "n_chars": as_int(d["n_chars"]),
               "files": loads(d["files"], []) or [], "fetched": d["fetched"]}
        canon = None
        if sha1:
            r = con.execute("SELECT doc_id, path FROM synced_sha WHERE sha1=?", (sha1,)).fetchone()
            canon = (r[0], r[1]) if r else seen_in_batch.get(sha1)
        if canon is None:
            data_rows.append({**rec, "content": render_body(rec, content, extra)})
            if sha1:
                seen_in_batch[sha1] = (d["doc_id"], shard)
            done.append((d["doc_id"], sha1, shard, None))
        else:
            dup_rows.append({**rec, "canonical_id": canon[0]})
            done.append((d["doc_id"], sha1, None, canon[0]))

    if done:
        files = {}
        if data_rows:
            files[shard] = hfstore.parquet_bytes(data_rows, hfstore.WRITEUP_SCHEMA)
        if dup_rows:
            files[f"duplicates/{batch}.parquet"] = hfstore.parquet_bytes(dup_rows, hfstore.DUPLICATE_SCHEMA)
        stats = hfstore.merge_stats(hfstore.read_remote_json("stats.json") or {}, data_rows, len(dup_rows))
        stats["updated"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        files["stats.json"] = (json.dumps(stats, indent=2, ensure_ascii=False) + "\n").encode()
        files["README.md"] = hfstore.card_bytes()
        hfstore.commit(files, f"Add {len(data_rows)} write-ups (batch {batch})")

    # the commit succeeded (or there was nothing new): record + free the local copies
    now = time.time()
    with db.tx() as c2:
        c2.executemany("INSERT OR REPLACE INTO synced_docs VALUES(?,?,?,?,?,?)",
                       [(i, s, p, cid, batch, now) for i, s, p, cid in done])
        c2.executemany("INSERT OR IGNORE INTO synced_sha VALUES(?,?,?)",
                       [(s, i, p) for i, s, p, _ in done if s and p])
        c2.executemany(PRUNE_SQL, [(i, s) for i, s, _, _ in done] + prune_only)
        # CTFtime write-up bodies were copied into documents (now uploaded); the raw page cache
        # keeps the originals, so the table only needs its metadata columns.
        c2.execute("UPDATE ctftime_writeups SET content_html=NULL, content_md=NULL "
                   "WHERE content_html IS NOT NULL OR content_md IS NOT NULL")
        # only the owner login is ever used from GitHub's repo JSON
        c2.execute("UPDATE gh_repos SET json=json_set(json, '$.owner', json_extract(json, '$.owner.login')) "
                   "WHERE json_valid(json) AND json_type(json, '$.owner')='object'")
    _reclaim_space(con)
    log.info("batch %s: written=%d duplicates=%d already_synced=%d",
             batch, len(data_rows), len(dup_rows), len(prune_only))
    return len(done) + len(prune_only)


def _reclaim_space(con) -> None:
    """Give the pages freed by pruning back to the disk."""
    try:
        if con.execute("PRAGMA auto_vacuum").fetchone()[0] == 2:
            # each step of this pragma frees pages, so it must be run to completion
            con.execute("PRAGMA incremental_vacuum").fetchall()
        else:
            free = con.execute("PRAGMA freelist_count").fetchone()[0] * con.execute("PRAGMA page_size").fetchone()[0]
            if free > 256 * 1024 * 1024:
                # one-time rewrite that also switches to incremental vacuum for later batches
                con.execute("PRAGMA auto_vacuum=INCREMENTAL")
                con.execute("VACUUM")
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
    except Exception as e:  # noqa: BLE001 - reclaiming space is best-effort
        log.warning("space reclaim skipped: %s", e)


def loop(interval: int = 1800) -> None:
    """Keep syncing forever: back-to-back while there is a backlog, then every `interval` s."""
    config.LOGS.mkdir(parents=True, exist_ok=True)
    log.setLevel(logging.INFO)
    fh = logging.FileHandler(config.LOGS / "sync.log")
    fh.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    log.addHandler(fh)
    stop = config.DATA / "STOP_sync"
    log.info("sync loop starting -> https://huggingface.co/datasets/%s (batch %d, every %ds)",
             config.HF_REPO, BATCH_DOCS, interval)
    while not stop.exists():
        try:
            n = sync_once()
        except Exception as e:  # noqa: BLE001 - keep the loop alive; nothing was pruned
            log.warning("sync failed (local data kept, will retry): %s", e)
            n = 0
        if n >= BATCH_DOCS:
            continue
        for _ in range(interval // 10):
            if stop.exists():
                break
            time.sleep(10)
    log.info("sync loop stopped")
