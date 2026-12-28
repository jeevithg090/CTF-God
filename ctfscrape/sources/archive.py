"""CTFtime write-up pages fetched from the Internet Archive's Wayback Machine.

CTFtime's robots.txt asks for 10 s between requests, which caps the live lane at ~360 pages/hour.
Most /writeup/<id> pages already have a Wayback snapshot; fetching those loads web.archive.org
instead of CTFtime, so this lane drains the same `ctftime_writeup` jobs in parallel with the
live lane. A page without a usable snapshot is handed back to the live lane.

  seed()   one CDX query lists every archived /writeup/<id> (HTTP 200) -> table ctftime_archive;
           pending ids with no snapshot are bumped so the live lane fetches those first.
  handle() fetches the raw snapshot (`id_` mode = original HTML, no Wayback toolbar) and stores it
           exactly like a live fetch (ctftime.store_writeup), tagged extra.fetched_via="wayback".
"""
from __future__ import annotations

import re
import time

from .. import db
from ..http import fetch
from . import ctftime

CDX = ("https://web.archive.org/cdx/search/cdx?url=ctftime.org/writeup/&matchType=prefix"
       "&collapse=urlkey&filter=statuscode:200&fl=original,timestamp&output=txt")
SNAP = "https://web.archive.org/web/{ts}id_/https://ctftime.org/writeup/{wid}"
LIVE_FIRST_PRIO = 55          # pending ids with no snapshot: live lane takes these before anything else

TABLE = ("CREATE TABLE IF NOT EXISTS ctftime_archive("
         "wid INTEGER PRIMARY KEY, ts TEXT NOT NULL, state TEXT, updated REAL)")


class HandBack(Exception):
    """No usable snapshot: put the job back in the queue for the live ctftime lane."""


def _ensure(con) -> None:
    con.execute(TABLE)


def _cdx_text(path: str | None) -> str:
    if path:                                   # a saved copy of the CDX listing (the CDX API 503s at times)
        return open(path, encoding="utf-8").read()
    for attempt in range(6):
        try:
            r = fetch(CDX, use_cache=False, max_bytes=256 * 1024 * 1024)
            if r.status == 200:
                return r.text
        except Exception:                      # noqa: BLE001 - 503s are common, just retry
            pass
        time.sleep(30 * (attempt + 1))
    raise RuntimeError("Wayback CDX query kept failing; retry later or pass a saved listing")


def seed(path: str | None = None) -> dict:
    snaps: dict[int, str] = {}
    for line in _cdx_text(path).splitlines():
        parts = line.split()
        if len(parts) != 2:
            continue
        m = re.match(r"https?://(?:www\.)?ctftime\.org(?::\d+)?/writeup/(\d+)/?$", parts[0])
        if m:
            wid = int(m.group(1))
            snaps[wid] = min(snaps.get(wid, parts[1]), parts[1])
    with db.tx() as con:
        _ensure(con)
        con.executemany("INSERT OR IGNORE INTO ctftime_archive(wid, ts) VALUES(?,?)", sorted(snaps.items()))
        pending = [int(k) for (k,) in con.execute(
            "SELECT key FROM jobs WHERE kind='ctftime_writeup' AND status='pending'")]
        live_only = [w for w in pending if w not in snaps]
        con.executemany("UPDATE jobs SET priority=? WHERE kind='ctftime_writeup' AND key=?",
                        [(LIVE_FIRST_PRIO, str(w)) for w in live_only])
    return {"archived_ids": len(snaps), "pending": len(pending),
            "pending_with_snapshot": len(pending) - len(live_only), "pending_live_only": len(live_only)}


def claim():
    """Take a pending ctftime_writeup job that has an untried snapshot (newest ids first, so this
    lane and the live lane, which goes oldest-first, rarely want the same page)."""
    now = time.time()
    with db.tx() as con:
        _ensure(con)
        row = con.execute(
            "SELECT j.id FROM jobs j JOIN ctftime_archive a ON a.wid = CAST(j.key AS INTEGER) "
            "WHERE j.kind='ctftime_writeup' AND j.status='pending' AND j.not_before<=? AND a.state IS NULL "
            "ORDER BY j.id DESC LIMIT 1", (now,)).fetchone()
        if not row:
            return None
        con.execute("UPDATE jobs SET status='running', attempts=attempts+1, updated=? WHERE id=?", (now, row["id"]))
        return con.execute("SELECT * FROM jobs WHERE id=?", (row["id"],)).fetchone()


def _html(r) -> str:
    """Snapshot body as text. Wayback replays the archived bytes with their original Content-Encoding,
    and some captures are brotli/zstd/gzip; decode by magic bytes if the HTTP layer left them encoded."""
    body = r.body
    if body.lstrip()[:1] in (b"<", b""):
        return r.text
    for name in ("zstd", "gzip", "brotli"):
        try:
            if name == "zstd" and body[:4] == b"\x28\xb5\x2f\xfd":
                import zstandard
                body = zstandard.ZstdDecompressor().decompressobj().decompress(body)
            elif name == "gzip" and body[:2] == b"\x1f\x8b":
                import gzip
                body = gzip.decompress(body)
            elif name == "brotli":
                import brotli
                body = brotli.decompress(body)
            else:
                continue
            break
        except Exception:                      # noqa: BLE001 - try the next codec
            continue
    return body.decode("utf-8", errors="replace")


def _mark(wid: int, state: str) -> None:
    with db.tx() as con:
        con.execute("UPDATE ctftime_archive SET state=?, updated=? WHERE wid=?", (state, time.time(), wid))


def handle(job) -> str:
    wid = int(job["key"])
    row = db.connect().execute("SELECT ts FROM ctftime_archive WHERE wid=?", (wid,)).fetchone()
    if row is None:
        raise HandBack("no snapshot")
    r = fetch(SNAP.format(ts=row["ts"], wid=wid), use_cache=False)
    if r.status != 200:
        _mark(wid, f"http {r.status}")
        raise HandBack(f"snapshot http {r.status}")
    w = ctftime.parse_writeup(_html(r))
    if not (w.get("event_id") or w.get("task_id")):     # login wall, error page, or a different layout
        _mark(wid, "unparsed")
        raise HandBack("snapshot did not parse as a write-up page")
    res = ctftime.store_writeup(wid, w, via={"fetched_via": "wayback", "wayback_snapshot": row["ts"]})
    _mark(wid, "ok")
    return f"wayback {row['ts'][:8]} {res}"
