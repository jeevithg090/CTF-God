"""Query the full-text index written by ``ctfscrape build`` (data/index/search.db, FTS5 table `docs`)."""
from __future__ import annotations

import sqlite3

from .config import INDEX


def search(text: str = "", *, category: str | None = None, event: str | None = None, year: int | None = None,
           source: str | None = None, role: str | None = None, limit: int = 25) -> list[sqlite3.Row]:
    """Rows matching an FTS5 query and/or metadata filters, best match first."""
    path = INDEX / "search.db"
    if not path.exists():
        raise SystemExit(f"no index at {path}: run `ctfscrape build` first")
    where, args = [], []
    if text:
        where.append("docs MATCH ?")
        args.append(text)
    for col, val in (("category", category), ("year", year), ("source", source), ("role", role)):
        if val is not None:
            where.append(f"{col} = ?")
            # `year` is stored as an integer; the other columns are text
            args.append(val)
    if event:
        where.append("event LIKE ?")
        args.append(f"%{event}%")
    sql = "SELECT doc_id, source, year, category, event, task, title FROM docs"
    if where:
        sql += " WHERE " + " AND ".join(where)
    if text:
        sql += " ORDER BY rank"
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    try:
        return con.execute(sql + " LIMIT ?", (*args, limit)).fetchall()
    finally:
        con.close()


def print_rows(rows: list[sqlite3.Row]) -> None:
    for r in rows:
        print(f"[{r['source']:8}] {r['year'] or '----'} {(r['category'] or '-'):13} "
              f"{(r['event'] or '')[:30]:30} {(r['task'] or r['title'] or '')[:42]:42} {r['doc_id']}")
    print(f"\n{len(rows)} results")
