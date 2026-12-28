"""Helpers for rows of the ``documents`` table, shared by the local export and the Hub sync."""
from __future__ import annotations

import json
from pathlib import Path

from .events import EventResolver

DOC_COLS = ["doc_id", "source", "source_url", "parent", "title", "event", "event_id", "year",
             "category", "task", "tags", "author", "team", "language", "license", "role",
             "content_md", "content_sha1", "n_chars", "files", "extra", "fetched"]


def loads(s, default):
    if not s:
        return default
    if not isinstance(s, str):
        return s
    try:
        return json.loads(s)
    except (ValueError, TypeError):
        return default


def as_int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def repo_name(extra: dict) -> str | None:
    repo = extra.get("repo") or ""
    return repo.split("/")[-1] if "/" in repo else (repo or None)


def render_body(rec: dict, content: str, extra: dict) -> str:
    """The write-up text, made self-contained by appending its repo's solve scripts."""
    body = content
    sols = extra.get("solution_code") if isinstance(extra, dict) else None
    if sols and rec.get("role") != "solution-only":
        blocks = []
        for sfile in sols[:6]:
            if not isinstance(sfile, dict):
                continue
            code = (sfile.get("code") or "")[:60000]
            if not code.strip():
                continue
            lang = Path(sfile.get("path", "")).suffix.lstrip(".") or ""
            blocks.append(f"### {sfile.get('path', 'solve')}\n\n```{lang}\n{code}\n```")
        if blocks:
            body = body.rstrip() + "\n\n## Solve scripts\n\n" + "\n\n".join(blocks) + "\n"
    return body


def link_event(doc: dict, extra: dict, resolver: EventResolver) -> dict:
    """The event fields of a record, resolving the CTFtime event when the crawler did not link one.

    Returns ``event_id``, ``event``, ``year``, ``resolved`` and ``match_score``.
    """
    event_id, event, year = as_int(doc["event_id"]), doc["event"], as_int(doc["year"])
    if event_id is None:
        hit = resolver.resolve([extra.get("event_guess"), event, repo_name(extra)], year)
        if hit:
            return {"event_id": hit["event_id"], "event": hit["event"], "year": hit["year"] or year,
                    "resolved": True, "match_score": hit["score"]}
    return {"event_id": event_id, "event": event, "year": year, "resolved": False, "match_score": None}
