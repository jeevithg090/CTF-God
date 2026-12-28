"""CTFtime.org adapter.

Job kinds (all on host ctftime.org, paced at the robots.txt Crawl-delay of 10s):
  ctftime_events  key=<year>      bulk events API window          -> ctftime_events
  ctftime_list    key=<page>      /writeups?page=N (30 rows/page)  -> ctftime_writeups (listing metadata)
  ctftime_writeup key=<id>        /writeup/<id>                    -> content + original URL
  ctftime_task    key=<id>        /task/<id>                       -> challenge statement, points, tags

A writeup's "Original writeup" link is routed to the web / GitHub lanes, which is how the
crawl keeps expanding beyond CTFtime.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import time

from lxml import html as lh

from .. import db
from ..classify import category_from_tags, year_of
from ..extract import content_hash, guess_lang, html_fragment_to_md
from ..http import fetch
from .routing import route_url

BASE = "https://ctftime.org"
KINDS = ["ctftime_events", "ctftime_list", "ctftime_writeup", "ctftime_task"]
PRIO = {"ctftime_events": 100, "ctftime_list": 25, "ctftime_writeup": 50, "ctftime_task": 10}
PER_PAGE = 30


def _int(s):
    try:
        return int(s)
    except (TypeError, ValueError):
        return None


# ------------------------------------------------------------------ seeding
def seed(max_writeup_id: int | None = None, pages: int | None = None) -> dict:
    """Queue the whole CTFtime corpus. Safe to call repeatedly (jobs are de-duplicated)."""
    this_year = dt.date.today().year
    rows = [("ctftime_events", str(y), None, PRIO["ctftime_events"], "ctftime.org")
            for y in range(2011, this_year + 2)]
    if max_writeup_id is None:
        r = fetch(f"{BASE}/writeups", use_cache=False)
        ids = [int(x) for x in re.findall(r'href="/writeup/(\d+)"', r.text)]
        max_writeup_id = max(ids) if ids else 45000
    n_pages = pages or (max_writeup_id // PER_PAGE + 40)
    rows += [("ctftime_list", str(p), None, PRIO["ctftime_list"], "ctftime.org")
             for p in range(1, n_pages + 1)]
    added = db.push_many(rows)
    return {"max_writeup_id": max_writeup_id, "list_pages": n_pages, "jobs_added": added}


def seed_gaps(max_writeup_id: int) -> int:
    """After the listing pass, queue every writeup id that the listing did not show
    (pagination shifts while new writeups are posted). Missing ids simply 404."""
    con = db.connect()
    have = {r[0] for r in con.execute("SELECT CAST(key AS INTEGER) FROM jobs WHERE kind='ctftime_writeup'")}
    rows = [("ctftime_writeup", str(i), None, PRIO["ctftime_writeup"] - 5, "ctftime.org")
            for i in range(1, max_writeup_id + 1) if i not in have]
    return db.push_many(rows)


def seed_tasks() -> int:
    con = db.connect()
    ids = [r[0] for r in con.execute(
        "SELECT DISTINCT task_id FROM ctftime_writeups WHERE task_id IS NOT NULL")]
    return db.push_many([("ctftime_task", str(i), None, PRIO["ctftime_task"], "ctftime.org") for i in ids])


# ------------------------------------------------------------------ handlers
def handle(job) -> str:
    kind, key = job["kind"], job["key"]
    if kind == "ctftime_events":
        return do_events(int(key))
    if kind == "ctftime_list":
        return do_list(int(key))
    if kind == "ctftime_writeup":
        return do_writeup(int(key))
    if kind == "ctftime_task":
        return do_task(int(key))
    raise ValueError(kind)


def do_events(year: int) -> str:
    start = int(dt.datetime(year, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    finish = int(dt.datetime(year + 1, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    r = fetch(f"{BASE}/api/v1/events/?limit=3000&start={start}&finish={finish}", use_cache=False)
    if r.status != 200:
        return f"http {r.status}"
    events = json.loads(r.text)
    with db.tx() as con:
        for e in events:
            con.execute(
                "INSERT OR REPLACE INTO ctftime_events(id,ctf_id,title,start,finish,format,weight,url,organizers,json) "
                "VALUES(?,?,?,?,?,?,?,?,?,?)",
                (e["id"], e.get("ctf_id"), e.get("title"), e.get("start"), e.get("finish"), e.get("format"),
                 e.get("weight"), e.get("url"), json.dumps([o.get("name") for o in e.get("organizers", [])]),
                 json.dumps(e, ensure_ascii=False)))
    return f"{len(events)} events"


def do_list(page: int) -> str:
    r = fetch(f"{BASE}/writeups?page={page}", use_cache=False)
    if r.status != 200:
        return f"http {r.status}"
    doc = lh.fromstring(r.text)
    rows = doc.xpath('//table[@id="writeups_table"]/tbody/tr')
    now = time.time()
    jobs = []
    with db.tx() as con:
        for tr in rows:
            tds = tr.xpath("./td")
            if len(tds) < 5:
                continue
            ev = tds[0].xpath(".//a")
            tk = tds[1].xpath(".//a")
            tm = tds[3].xpath(".//a")
            wu = tds[4].xpath(".//a/@href")
            wid = _int(re.sub(r"\D", "", wu[0])) if wu else None
            if not wid:
                continue
            tags = [t.strip() for t in tds[2].xpath('.//span[contains(@class,"label")]/text()') if t.strip()]
            con.execute(
                "INSERT INTO ctftime_writeups(id,event_id,event_name,task_id,task_name,team_id,team_name,tags,listed) "
                "VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET event_id=excluded.event_id, "
                "event_name=excluded.event_name, task_id=excluded.task_id, task_name=excluded.task_name, "
                "team_id=excluded.team_id, team_name=excluded.team_name, tags=excluded.tags, listed=excluded.listed",
                (wid,
                 _int(re.sub(r"\D", "", ev[0].get("href"))) if ev else None, ev[0].text_content().strip() if ev else None,
                 _int(re.sub(r"\D", "", tk[0].get("href"))) if tk else None, tk[0].text_content().strip() if tk else None,
                 _int(re.sub(r"\D", "", tm[0].get("href"))) if tm else None, tm[0].text_content().strip() if tm else None,
                 json.dumps(tags), now))
            jobs.append(("ctftime_writeup", str(wid), None, PRIO["ctftime_writeup"], "ctftime.org"))
    db.push_many(jobs)
    return f"{len(jobs)} rows"


def parse_writeup(text: str) -> dict:
    doc = lh.fromstring(text)
    out: dict = {}
    for a in doc.xpath('//ul[contains(@class,"breadcrumb")]//a'):
        href = a.get("href", "")
        m = re.match(r"^/event/(\d+)/?$", href)
        if m:
            out["event_id"], out["event_name"] = int(m.group(1)), a.text_content().strip()
        m = re.match(r"^/task/(\d+)/?$", href)
        if m:
            out["task_id"], out["task_name"] = int(m.group(1)), a.text_content().strip()
    hdr = doc.xpath('//div[contains(@class,"container")]//div[@class="page-header"][1]')
    if hdr:
        h2 = hdr[0].xpath(".//h2")
        out["title"] = h2[0].text_content().strip() if h2 else None
        for a in hdr[0].xpath(".//a"):
            href = a.get("href", "")
            if href.startswith("/user/"):
                out["user_id"], out["user_name"] = _int(href.split("/")[2]), a.text_content().strip()
            elif href.startswith("/team/"):
                out["team_id"], out["team_name"] = _int(href.split("/")[2]), a.text_content().strip()
    tags = doc.xpath('//p[b[contains(text(),"Tags")]]/span[contains(@class,"label")]/text()')
    out["tags"] = [t.strip() for t in tags if t.strip()]
    body = doc.xpath('//div[@id="id_description"]')
    if body:
        out["content_html"] = lh.tostring(body[0], encoding="unicode")
        out["content_md"] = html_fragment_to_md(out["content_html"])
    orig = doc.xpath('//div[@class="well"]/a[contains(text(),"Original writeup")]/@href')
    out["original_url"] = orig[0].strip() if orig else None
    return out


def _is_link_only(md: str, original: str | None) -> bool:
    stripped = re.sub(r"https?://\S+", "", md or "")
    stripped = re.sub(r"[\[\]()<>*_`#\-\s]", "", stripped)
    return len(stripped) < 200


def do_writeup(wid: int) -> str:
    r = fetch(f"{BASE}/writeup/{wid}")
    if r.status == 404:
        return "404"
    if r.status != 200:
        return f"http {r.status}"
    return store_writeup(wid, parse_writeup(r.text))


def store_writeup(wid: int, w: dict, via: dict | None = None) -> str:
    """Persist a parsed /writeup/<id> page (fetched live or from an archive) and follow its links."""
    now = time.time()
    with db.tx() as con:
        con.execute(
            "INSERT INTO ctftime_writeups(id,event_id,event_name,task_id,task_name,team_id,team_name,user_id,user_name,"
            "tags,original_url,content_html,content_md,fetched) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET event_id=excluded.event_id, event_name=excluded.event_name, "
            "task_id=excluded.task_id, task_name=excluded.task_name, team_id=excluded.team_id, "
            "team_name=excluded.team_name, user_id=excluded.user_id, user_name=excluded.user_name, "
            "tags=excluded.tags, original_url=excluded.original_url, content_html=excluded.content_html, "
            "content_md=excluded.content_md, fetched=excluded.fetched",
            (wid, w.get("event_id"), w.get("event_name"), w.get("task_id"), w.get("task_name"), w.get("team_id"),
             w.get("team_name"), w.get("user_id"), w.get("user_name"), json.dumps(w.get("tags", [])),
             w.get("original_url"), w.get("content_html"), w.get("content_md"), now))
    ctx = ctftime_context(wid)
    if via and ctx:
        ctx["extra"].update(via)
    md = w.get("content_md") or ""
    if not _is_link_only(md, w.get("original_url")):
        db.upsert_document({
            "doc_id": f"ctftime:{wid}", "source": "ctftime", "source_url": f"{BASE}/writeup/{wid}",
            "parent": f"ctftime:{wid}", "title": w.get("title") or w.get("task_name"),
            "content_md": md, "content_sha1": content_hash(md), "n_chars": len(md),
            "language": guess_lang(md), "license": "CTFtime: copyrighted by author; content-signal ai-train=no",
            "role": "writeup", **ctx})
    # follow the original writeup (and any other outbound links in the body)
    links = set()
    if w.get("original_url"):
        links.add(w["original_url"])
    for href in lh.fromstring(w.get("content_html") or "<div/>").xpath("//a/@href"):
        if href.startswith("http") and "ctftime.org" not in href:
            links.add(href)
    for u in links:
        route_url(u, parent=f"ctftime:{wid}", priority=60 if u == w.get("original_url") else 20, depth=0)
    return f"ok links={len(links)} inline={len(md)}"


def ctftime_context(wid: int) -> dict:
    """Event / task / tag metadata for a CTFtime writeup id, shaped as document fields."""
    con = db.connect()
    row = con.execute("SELECT * FROM ctftime_writeups WHERE id=?", (wid,)).fetchone()
    if not row:
        return {}
    tags = json.loads(row["tags"] or "[]")
    ev = con.execute("SELECT start FROM ctftime_events WHERE id=?", (row["event_id"],)).fetchone()
    year = _int(ev["start"][:4]) if ev and ev["start"] else year_of(row["event_name"])
    return {"event": row["event_name"], "event_id": row["event_id"], "task": row["task_name"],
            "tags": tags, "category": category_from_tags(tags), "author": row["user_name"],
            "team": row["team_name"], "year": year,
            "extra": {"ctftime_writeup_id": wid, "ctftime_task_id": row["task_id"],
                      "ctftime_team_id": row["team_id"]}}


def do_task(tid: int) -> str:
    r = fetch(f"{BASE}/task/{tid}")
    if r.status == 404:
        return "404"
    if r.status != 200:
        return f"http {r.status}"
    doc = lh.fromstring(r.text)
    ev_id = ev_name = None
    for a in doc.xpath('//ul[contains(@class,"breadcrumb")]//a'):
        m = re.match(r"^/event/(\d+)/?$", a.get("href", ""))
        if m:
            ev_id, ev_name = int(m.group(1)), a.text_content().strip()
    h2 = doc.xpath('//div[@class="page-header"]//h2')
    name = h2[0].text_content().strip() if h2 else None
    pts = doc.xpath('//p[b[contains(text(),"Points")]]/text()')
    tags = [t.strip() for t in doc.xpath('//p[b[contains(text(),"Tags")]]/span[contains(@class,"label")]/text()')]
    desc = doc.xpath('//div[@id="id_description"]')
    desc_md = html_fragment_to_md(lh.tostring(desc[0], encoding="unicode")) if desc else None
    wids = sorted({int(x) for x in re.findall(r'href="/writeup/(\d+)"', r.text)})
    with db.tx() as con:
        con.execute("INSERT OR REPLACE INTO ctftime_tasks(id,event_id,event_name,name,points,tags,description_md,"
                    "writeup_ids,fetched) VALUES(?,?,?,?,?,?,?,?,?)",
                    (tid, ev_id, ev_name, name, " ".join(p.strip() for p in pts if p.strip()) or None,
                     json.dumps(tags), desc_md, json.dumps(wids), time.time()))
    db.push_many([("ctftime_writeup", str(w), None, PRIO["ctftime_writeup"], "ctftime.org") for w in wids])
    return f"ok writeups={len(wids)}"
