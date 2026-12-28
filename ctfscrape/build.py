"""Turn the crawled `documents` table into a clean, organized, query-friendly dataset.

`build()` streams every row of `documents` (the table grows to millions of rows, so the
content column is never fully materialized in memory) and, in a single pass, produces a
self-contained export under ``<out_dir>/``:

  index/documents.jsonl   one JSON line per document (full metadata + content for the
                          canonical copy of each unique write-up)
  index/documents.parquet columnar mirror of the same records (pyarrow, zstd) for analytics
  index/search.db         a standalone SQLite FTS5 index over title/event/task/tags/content
  index/dedup.db          content-sha1 -> canonical doc_id map (exact-duplicate resolution)
  index/manifest.json     dataset layout + build parameters
  index/stats.json        counters: totals, per-source/role/year, resolution & dedup stats
  writeups/<year>/<event>/<category>/<task>-<id>.md
                          a browsable Markdown tree (YAML front-matter + body + solve code)

Two normalizations make the raw records clean:

1. Event resolution — every document is mapped to a CTFtime event (`event_id`, canonical
   `event` title, `year`) whenever that link is not already known, by fuzzy-matching the
   document's ``event`` / ``extra.event_guess`` / source repo name against
   ``ctftime_events.title`` (rapidfuzz), after normalizing messy slugs such as
   ``2016-03-12-0ctf``, ``2018_picoCTF``, ``9447-ctf-2015`` or ``picoctf-2022-writeups``
   into a year + comparable key. Matching is year-scoped so recurring events
   (``0CTF 2016`` vs ``0CTF 2017``) are told apart, and results are memoized per distinct
   candidate so the fuzzy step runs once per event-name rather than once per document.

2. Deduplication — exact duplicates (identical normalized content, i.e. equal
   ``content_sha1``) are collapsed to a single canonical copy; the duplicate rows are kept
   in the JSONL/Parquet with ``duplicate=true`` + ``canonical_id`` but carry no content and
   are omitted from the Markdown tree and the search index. Optional MinHash/LSH near-dup
   detection (datasketch) flags closely-similar write-ups via ``near_dup_of``.

The export reads the live ``state.db`` read-only, so it is safe to run while the crawlers
keep writing; it writes only under ``<out_dir>/index`` and ``<out_dir>/writeups`` and never
touches ``state.db``, ``raw/`` or ``repos/``.
"""
from __future__ import annotations

import json
import re
import shutil
import sqlite3
import time
from collections import defaultdict
from pathlib import Path

from . import config
from .classify import category_from_content, slugify
from .events import EventResolver
from .records import DOC_COLS, as_int, link_event, loads, render_body

# ---------------------------------------------------------------- helpers

def _ro_connect(db_path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=120)
    con.row_factory = sqlite3.Row
    return con


def _parquet_schema():
    import pyarrow as pa
    s = pa.string()
    return pa.schema([
        ("doc_id", s), ("source", s), ("source_url", s), ("parent", s), ("title", s),
        ("event", s), ("event_id", pa.int64()), ("year", pa.int32()), ("category", s),
        ("task", s), ("tags", pa.list_(s)), ("author", s), ("team", s), ("language", s),
        ("license", s), ("role", s), ("content_sha1", s), ("n_chars", pa.int32()),
        ("files", pa.list_(s)), ("resolved", pa.bool_()), ("match_score", pa.float32()),
        ("duplicate", pa.bool_()), ("canonical_id", s), ("near_dup_of", s),
        ("fetched", pa.float64()), ("content_md", pa.large_string()),
    ])


def _minhash(text: str, num_perm: int):
    from datasketch import MinHash
    m = MinHash(num_perm=num_perm)
    # 4-word shingles over a lowercased token stream keeps the signature content-based
    toks = re.findall(r"\w+", (text or "").lower())
    if len(toks) < 4:
        for t in toks:
            m.update(t.encode("utf-8"))
        return m
    for i in range(len(toks) - 3):
        m.update(" ".join(toks[i:i + 4]).encode("utf-8"))
    return m


# ---------------------------------------------------------------- the build

def build(out_dir=config.DATA, *, near_dup: bool = True, tree: bool = True,
          batch_size: int = 2000, limit: int | None = None,
          near_dup_threshold: float = 0.85, num_perm: int = 64) -> dict:
    """Export the normalized dataset. Returns the stats dict (also written to stats.json)."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    t0 = time.time()
    out = Path(out_dir)
    index_dir = out / "index"
    tree_dir = out / "writeups"
    index_dir.mkdir(parents=True, exist_ok=True)

    # fresh export: wipe only our own output locations (never state.db / raw / repos)
    for f in ("documents.jsonl", "documents.parquet", "search.db", "dedup.db",
              "manifest.json", "stats.json"):
        (index_dir / f).unlink(missing_ok=True)
    if tree:
        shutil.rmtree(tree_dir, ignore_errors=True)
        tree_dir.mkdir(parents=True, exist_ok=True)

    ro = _ro_connect(config.STATE_DB)
    resolver = EventResolver(ro.execute(
        "SELECT id, title, start, weight FROM ctftime_events").fetchall())

    # ---- exact-dup map (on disk, bounded memory even at millions of rows) -------
    dd = sqlite3.connect(index_dir / "dedup.db")
    dd.execute("PRAGMA journal_mode=WAL")
    dd.execute("CREATE TABLE IF NOT EXISTS canonical(sha1 TEXT PRIMARY KEY, doc_id TEXT)")

    # ---- standalone FTS5 search index -----------------------------------------
    fts = sqlite3.connect(index_dir / "search.db")
    fts.execute("PRAGMA journal_mode=WAL")
    fts.execute("PRAGMA synchronous=OFF")
    fts.execute(
        "CREATE VIRTUAL TABLE docs USING fts5("
        "doc_id UNINDEXED, source UNINDEXED, event_id UNINDEXED, year UNINDEXED, role UNINDEXED,"
        " event, category, task, title, tags, author, team, content,"
        " tokenize='unicode61 remove_diacritics 2')")
    fts_rows: list[tuple] = []

    # ---- JSONL + Parquet writers ----------------------------------------------
    jsonl = (index_dir / "documents.jsonl").open("w", encoding="utf-8")
    schema = _parquet_schema()
    pqw = pq.ParquetWriter(index_dir / "documents.parquet", schema, compression="zstd")
    pq_batch: list[dict] = []

    # ---- near-dup LSH (optional; hashes only, no content retained) -------------
    lsh = None
    if near_dup:
        from datasketch import MinHashLSH
        lsh = MinHashLSH(threshold=near_dup_threshold, num_perm=num_perm)

    st = {
        "documents": 0, "unique": 0, "exact_duplicates": 0, "near_duplicates": 0,
        "event_resolved": 0, "already_linked": 0, "with_event_id": 0,
        "tree_files": 0, "content_chars": 0, "category_from_content": 0,
        "by_source": defaultdict(int), "by_role": defaultdict(int), "by_year": defaultdict(int),
        "by_category": defaultdict(int), "linked_events": set(),
    }

    def flush_pq():
        if not pq_batch:
            return
        cols = {name: [row[name] for row in pq_batch] for name in schema.names}
        pqw.write_batch(pa.record_batch(cols, schema=schema))
        pq_batch.clear()

    def flush_fts():
        if not fts_rows:
            return
        fts.executemany(
            "INSERT INTO docs(doc_id,source,event_id,year,role,event,category,task,title,"
            "tags,author,team,content) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", fts_rows)
        fts.commit()
        fts_rows.clear()

    sql = "SELECT %s FROM documents" % ",".join(DOC_COLS)
    if limit:
        sql += " LIMIT %d" % int(limit)

    try:
        for row in ro.execute(sql):   # lazy cursor: one row at a time, content never pooled
            d = {c: row[c] for c in DOC_COLS}
            extra = loads(d["extra"], {}) or {}
            tags = loads(d["tags"], []) or []
            files = loads(d["files"], []) or []
            content = d["content_md"] or ""
            sha1 = d["content_sha1"]
            st["documents"] += 1

            # --- 0. category fallback: infer from content when the path gave none --
            if not d["category"]:
                guess = category_from_content(content)
                if guess:
                    d["category"] = guess
                    st["category_from_content"] += 1

            # --- 1. event resolution (only when not already linked) -------------
            link = link_event(d, extra, resolver)
            event_id, event, year = link["event_id"], link["event"], link["year"]
            resolved, score = link["resolved"], link["match_score"]
            if resolved:
                st["event_resolved"] += 1
            elif event_id is not None:
                st["already_linked"] += 1
            if event_id is not None:
                st["with_event_id"] += 1
                st["linked_events"].add(event_id)

            # --- 2. exact-duplicate resolution ----------------------------------
            canonical_id = None
            duplicate = False
            if sha1:
                cur = dd.execute(
                    "INSERT OR IGNORE INTO canonical(sha1, doc_id) VALUES(?,?)", (sha1, d["doc_id"]))
                if cur.rowcount == 0:
                    duplicate = True
                    row_c = dd.execute(
                        "SELECT doc_id FROM canonical WHERE sha1=?", (sha1,)).fetchone()
                    canonical_id = row_c[0] if row_c else None
            if duplicate:
                st["exact_duplicates"] += 1
            else:
                st["unique"] += 1
                st["content_chars"] += len(content)
                st["by_source"][d["source"] or "?"] += 1
                st["by_role"][d["role"] or "?"] += 1
                st["by_category"][d["category"] or "?"] += 1
                if year is not None:
                    st["by_year"][year] += 1

            # --- near-dup detection (on unique docs only) -----------------------
            near_dup_of = None
            if lsh is not None and not duplicate and len(content) >= 400:
                mh = _minhash(content, num_perm)
                matches = lsh.query(mh)
                if matches:
                    near_dup_of = matches[0]
                    st["near_duplicates"] += 1
                else:
                    lsh.insert(d["doc_id"], mh)

            # --- emit records ---------------------------------------------------
            keep_content = content if not duplicate else None
            rec = {
                "doc_id": d["doc_id"], "source": d["source"], "source_url": d["source_url"],
                "parent": d["parent"], "title": d["title"], "event": event, "event_id": event_id,
                "year": year, "category": d["category"], "task": d["task"], "tags": tags,
                "author": d["author"], "team": d["team"], "language": d["language"],
                "license": d["license"], "role": d["role"], "content_sha1": sha1,
                "n_chars": as_int(d["n_chars"]), "files": files, "resolved": resolved,
                "match_score": score, "duplicate": duplicate, "canonical_id": canonical_id,
                "near_dup_of": near_dup_of, "fetched": d["fetched"],
            }
            jsonl.write(json.dumps({**rec, "content_md": keep_content,
                                    "extra": extra or None}, ensure_ascii=False) + "\n")
            pq_batch.append({**rec, "content_md": keep_content,
                             "match_score": float(score) if score is not None else None})
            if len(pq_batch) >= batch_size:
                flush_pq()

            # FTS + tree only for the canonical copy of each unique write-up
            if not duplicate and content:
                fts_rows.append((
                    d["doc_id"], d["source"], event_id, year, d["role"], event or "",
                    d["category"] or "", d["task"] or "", d["title"] or "",
                    " ".join(str(t) for t in tags), d["author"] or "", d["team"] or "", content))
                if len(fts_rows) >= batch_size:
                    flush_fts()
                if tree:
                    if _write_tree_file(tree_dir, rec, content, extra):
                        st["tree_files"] += 1

        flush_pq()
        flush_fts()
    finally:
        jsonl.close()
        pqw.close()
        dd.commit()
        dd.close()
        fts.close()
        ro.close()

    # ---- finalize stats + manifest --------------------------------------------
    st["linked_distinct_events"] = len(st["linked_events"])
    del st["linked_events"]
    for k in ("by_source", "by_role", "by_category"):
        st[k] = dict(sorted(st[k].items(), key=lambda kv: -kv[1]))
    st["by_year"] = {str(y): n for y, n in sorted(st["by_year"].items())}
    st["elapsed_sec"] = round(time.time() - t0, 1)
    st["built_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    (index_dir / "stats.json").write_text(json.dumps(st, indent=2), encoding="utf-8")
    (index_dir / "manifest.json").write_text(json.dumps({
        "built_at": st["built_at"],
        "out_dir": str(out),
        "source_db": str(config.STATE_DB),
        "parameters": {"near_dup": near_dup, "tree": tree, "near_dup_threshold": near_dup_threshold,
                       "num_perm": num_perm, "limit": limit},
        "outputs": {
            "jsonl": "index/documents.jsonl",
            "parquet": "index/documents.parquet",
            "fts": "index/search.db  (FTS5 table `docs`)",
            "dedup": "index/dedup.db  (table `canonical`: sha1 -> doc_id)",
            "tree": "writeups/<year>/<event>/<category>/<task>-<id>.md" if tree else None,
        },
        "record_fields": schema.names,
    }, indent=2), encoding="utf-8")

    print(f"build: {st['documents']} docs ({st['unique']} unique, {st['exact_duplicates']} dup, "
          f"{st['near_duplicates']} near-dup); event_resolved={st['event_resolved']}, "
          f"linked={st['with_event_id']} ({st['linked_distinct_events']} events); "
          f"tree_files={st['tree_files']} in {st['elapsed_sec']}s -> {index_dir}")
    return st


# ---------------------------------------------------------------- tree writer

def _slug(s, fallback, maxlen=60):
    out = slugify(s, maxlen=maxlen) if s else ""
    return out if out and out != "_unknown" else fallback


def _write_tree_file(tree_dir: Path, rec: dict, content: str, extra: dict) -> Path | None:
    """Write one write-up as Markdown + YAML front-matter. Returns the file path, or None."""
    try:
        import yaml
        year = rec["year"]
        ydir = str(year) if year else "unknown-year"
        ev_slug = _slug(rec["event"], "_unaffiliated")
        if rec["event_id"]:
            ev_slug = f"{ev_slug}-{rec['event_id']}"
        cat = _slug(rec["category"], "uncategorized", maxlen=30)
        task = _slug(rec["task"] or rec["title"], "task")
        short = (rec["doc_id"].split(":", 1)[-1] or rec["doc_id"])[:16]
        d = tree_dir / ydir / ev_slug / cat
        if not year or ev_slug == "_unaffiliated":
            # catch-all folders collect files from every source and would pass GitHub's
            # 1,000-files-per-folder listing limit, so spread them over 256 hash buckets
            d = d / short[:2]
        d.mkdir(parents=True, exist_ok=True)
        path = d / f"{task}-{short}.md"

        front = {k: rec[k] for k in ("doc_id", "source", "source_url", "event", "event_id",
                                     "year", "category", "task", "title", "author", "team",
                                     "language", "license", "role", "tags", "n_chars",
                                     "content_sha1", "resolved", "match_score")
                 if rec[k] not in (None, "", [], {})}
        body = render_body(rec, content, extra)
        text = ("---\n" + yaml.safe_dump(front, allow_unicode=True, sort_keys=False)
                + "---\n\n" + body)
        path.write_text(text, encoding="utf-8")
        return path
    except Exception:  # noqa: BLE001 - a bad path/file must never abort the whole export
        return None
