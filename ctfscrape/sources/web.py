"""Web lane: fetch an arbitrary write-up URL (blog post, Medium, HackMD, gist, raw file),
extract the main content as Markdown, and discover further write-ups linked from it.

Expansion rule ("the crawl keeps going"): from a page at depth d < MAX_DEPTH we follow
  * any GitHub repo link (-> gh_repo lane), and
  * same-site links whose URL or anchor text looks like a CTF write-up,
with a per-host cap so one large blog cannot swallow the crawl.
"""
from __future__ import annotations

import json
import re
from urllib.parse import urljoin, urlsplit

from lxml import html as lh

from .. import db
from ..classify import category_from_tags, category_of, year_of
from ..extract import content_hash, guess_lang, ipynb_to_md, page_to_md, short_id, tidy_md
from ..http import fetch
from .routing import GH_REPO_RE, route_url

MAX_DEPTH = 2
PER_HOST_CAP = 3000
MIN_CHARS = 300
WRITEUP_HINT = re.compile(r"(write-?ups?|\bwu\b|ctf|solution|solve|challenge|pwn|crypto|reversing|"
                          r"\brev\b|forensics|\bweb\b|misc|osint|stego|picoctf|hackthebox|htb|tryhackme)", re.I)
NOT_POST = re.compile(r"/(tag|tags|category|categories|author|page|search|feed|rss|login|signup|"
                      r"share|comment|wp-admin|wp-login)(/|$)|\?(replytocom|share)=", re.I)


def handle(job) -> str:
    url = job["key"]
    payload = json.loads(job["payload"] or "{}")
    parent = payload.get("parent")
    depth = int(payload.get("depth", 0))
    r = fetch(url)
    if r.status != 200:
        return f"http {r.status}"
    ct = r.content_type.lower()
    title = None
    meta: dict = {}
    if payload.get("gist"):
        md, title = _gist_to_md(r.text)
    elif url.endswith(".ipynb"):
        md = ipynb_to_md(r.text)
    elif "html" in ct or r.body.lstrip()[:15].lower().startswith((b"<!doctype", b"<html")):
        md, meta = page_to_md(r.text, r.final_url)
        title = meta.get("title")
        if depth < MAX_DEPTH:
            _expand(r.text, r.final_url, parent, depth)
    elif ct.startswith("text/") or "markdown" in ct or "json" in ct or ct == "":
        md = tidy_md(r.text)
    else:
        return f"skip content-type {ct[:40]}"
    if len(md) < MIN_CHARS:
        return f"thin {len(md)}"
    ctx = _parent_context(parent)
    tags = (ctx.get("tags") or []) + (meta.get("tags") or [])
    path_bits = urlsplit(r.final_url).path.split("/")
    cat = ctx.get("category") or category_from_tags(tags) or next(
        (c for c in (category_of(b) for b in path_bits) if c), None)
    db.upsert_document({
        "doc_id": f"web:{short_id(url)}", "source": "web", "source_url": url, "parent": parent,
        "title": title or ctx.get("task"), "content_md": md, "content_sha1": content_hash(md),
        "n_chars": len(md), "language": guess_lang(md), "license": "unknown (third-party web page)",
        "role": "writeup", "tags": tags or None, "category": cat,
        "year": ctx.get("year") or year_of(r.final_url, title, meta.get("date")),
        "event": ctx.get("event"), "event_id": ctx.get("event_id"), "task": ctx.get("task"),
        "author": ctx.get("author") or meta.get("author"), "team": ctx.get("team"),
        "extra": {**(ctx.get("extra") or {}), "final_url": r.final_url, "site": meta.get("sitename"),
                  "date": meta.get("date"), "depth": depth},
    })
    return f"ok {len(md)}"


def _gist_to_md(raw: str) -> tuple[str, str | None]:
    g = json.loads(raw)
    parts = []
    for name, f in (g.get("files") or {}).items():
        content = f.get("content") or ""
        lang = (f.get("language") or "").lower()
        if name.lower().endswith((".md", ".markdown", ".txt")):
            parts.append(content)
        elif name.lower().endswith(".ipynb"):
            parts.append(ipynb_to_md(content))
        else:
            parts.append(f"### {name}\n\n```{lang}\n{content}\n```")
    return tidy_md("\n\n".join(parts)), g.get("description") or None


def _parent_context(parent: str | None) -> dict:
    if parent and parent.startswith("ctftime:"):
        from .ctftime import ctftime_context
        try:
            return ctftime_context(int(parent.split(":")[1]))
        except ValueError:
            return {}
    return {}


def _expand(html_text: str, base: str, parent: str | None, depth: int) -> None:
    try:
        doc = lh.fromstring(html_text)
    except Exception:  # noqa: BLE001
        return
    host = db.host_of(base)
    con = db.connect()
    n_host = con.execute("SELECT COUNT(*) FROM jobs WHERE kind='url' AND host=?", (host,)).fetchone()[0]
    seen = set()
    for a in doc.xpath("//a[@href]"):
        href = urljoin(base, a.get("href"))
        href = href.split("#")[0]
        if href in seen or not href.startswith("http"):
            continue
        seen.add(href)
        h = db.host_of(href)
        if GH_REPO_RE.match(href) and h in ("github.com", "www.github.com"):
            route_url(href, parent=parent, priority=15, depth=depth + 1)
            continue
        if h != host or n_host >= PER_HOST_CAP or NOT_POST.search(href):
            continue
        text = (a.text_content() or "")[:200]
        if WRITEUP_HINT.search(urlsplit(href).path) or WRITEUP_HINT.search(text):
            if route_url(href, parent=None, priority=5 - depth, depth=depth + 1):
                n_host += 1
