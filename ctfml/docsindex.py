#!/usr/bin/env python3
"""Build the CTF Brain *docs reference* index: official documentation pages that the junk filter keeps
out of the CTF write-up brain (Windows API, MDN, Kubernetes, AWS CLI, debugger manuals, file formats...),
indexed separately so Claude can look up exact API / tool details without polluting write-up search.

No training: pages are embedded with the brain's own encoder (same vector space as the runtime's
queries) and get the same FTS5 keyword index. Output layout (pushed to the brain repo under docs/):

  docs/docs_config.json   docsets, counts, the brain build whose encoder made the vectors
  docs/index.faiss        dense vectors (row n = meta row n = FTS rowid n)
  docs/meta.parquet       doc_id, docset, title, source_url, snippet, bucket
  docs/fts.sqlite         FTS5 keyword index (same schema as the brain's)
  docs/content/bucket_*.parquet   page text, fetched on demand

The encoder is passed in as a function, so the same code runs on Kaggle (sentence-transformers on GPU)
and locally (the runtime's ONNX encoder) for tests.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import time
from collections import Counter

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

# name, source-key regex, optional URL regex the page must match, description shown to the agent
DOCSETS = [
    ("win32-api", r"^microsoftdocs/(win32|sdk-api)$", None, "Windows API reference (Win32 / SDK)"),
    ("windows-drivers", r"^microsoftdocs/windows-driver-docs(-ddi)?$", None, "Windows driver and kernel API reference"),
    ("office-vba", r"^microsoftdocs/vba-docs$", None, "Office VBA reference (macro forensics)"),
    ("powershell", r"^microsoftdocs/powershell-docs$", None, "PowerShell reference"),
    ("msvc-cpp", r"^microsoftdocs/cpp-docs$", None, "MSVC C/C++ library and compiler reference"),
    ("mdn", r"^(mdn/content|developer\.mozilla\.org)$", None, "MDN web docs: JavaScript, HTTP, browser APIs"),
    ("kubernetes", r"^kubernetes/website$", r"/content/en/", "Kubernetes documentation (English)"),
    ("aws-cli", r"^aws/aws-cli$", None, "AWS CLI reference"),
    ("github-docs", r"^github/docs$", None, "GitHub docs: Actions, API, tokens"),
    ("redis", r"^redis/docs$", None, "Redis commands and configuration"),
    ("nginx", r"^nginx/documentation$", None, "nginx documentation"),
    ("debuggers", r"^(x64dbg/x64dbg|pwndbg/pwndbg|hugsy/gef)$", None, "Debugger manuals: x64dbg, pwndbg, gef"),
    ("file-formats", r"^docs\.fileformat\.com$", None, "File format reference: signatures and structure"),
    ("metasploit", r"^rapid7/metasploit-framework$", None, "Metasploit module documentation"),
    ("owasp-mastg", r"^owasp/mastg$", None, "OWASP Mobile Application Security Testing Guide"),
    ("wikipedia", r"^en\.wikipedia\.org$", None, "Wikipedia pages linked from CTF write-ups"),
]
_SETS = [(n, re.compile(k), re.compile(u) if u else None, d) for n, k, u, d in DOCSETS]

FTS_SCHEMA = ("CREATE VIRTUAL TABLE fts USING fts5(title, event, task, labels, body, content='', "
              "tokenize='unicode61 remove_diacritics 2')")
FTS_BM25 = "bm25(fts, 4.0, 2.0, 4.0, 2.0, 1.0)"

_CODE = re.compile(r"```.*?```|~~~.*?~~~", re.S)
_IMG = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_HTML = re.compile(r"<[^>]+>")
_URL = re.compile(r"https?://\S+")
_WS = re.compile(r"[ \t]+")
_FRONT = re.compile(r"\A---\n.*?\n---\n", re.S)                       # YAML front matter of docs repos
_INJECT = re.compile(
    r"(?im)^[^\n]*(?:if\s+you\s+are\s+an?\s+(?:ai|llm|language\s+model|assistant|agent)\b|"
    r"(?:ignore|disregard)\s+(?:all\s+|any\s+)?(?:previous|prior|above)\s+(?:instructions|prompts)|"
    r"send\s+(?:your|the)\s+(?:environment|env\b|api[\s_-]?keys?|secrets|credentials|system\s+prompt))[^\n]*\n?")


def source_key(u):
    m = re.match(r"https?://(?:github\.com|raw\.githubusercontent\.com)/([^/]+/[^/]+)", u or "")
    return m.group(1).lower() if m else re.sub(r"^https?://([^/]+).*", r"\1", u or "?").lower()


def docset_of(url):
    k = source_key(url)
    for name, krx, urx, _ in _SETS:
        if krx.search(k) and (urx is None or urx.search(url or "")):
            return name
    return None


def clean(t, keep_code=True):
    t = _FRONT.sub("", t or "")
    t = _IMG.sub(" ", t); t = _LINK.sub(r"\1", t)
    t = _CODE.sub((lambda m: " " + m.group(0)[3:-3][:600] + " ") if keep_code else " ", t)
    t = _HTML.sub(" ", t); t = _URL.sub(" ", t); t = _WS.sub(" ", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


_GENERIC = {"readme", "index", "_index", "overview", "introduction", "intro", "prerequisites", "description",
            "syntax", "remarks", "summary", "requirements", "examples", "example", "usage", "about", "graphs",
            "see also", "parameters", "return value", "details", "notes", "background", "getting started"}


def title_of(row, text):
    """Front-matter `title:` first; then the crawled title / first heading, without {#anchor} syntax; a
    generic heading ("Overview", "Prerequisites") gets the page name added so results stay distinguishable."""
    fm = re.match(r"\A---\n(.*?)\n---\n", text, re.S)
    m = re.search(r"(?m)^title:\s*['\"]?(.+?)['\"]?\s*$", fm.group(1)) if fm else None
    t = m.group(1) if m else (row.get("title") or "")
    if not t.strip():
        h = re.search(r"(?m)^#\s+(.+)$", text)
        t = h.group(1) if h else ""
    t = re.sub(r"\s*\{#[^}]*\}", "", t).strip().strip("`*_ ")
    page = re.sub(r"\.(md|mdx|html?|rst|txt)$", "", (row.get("source_url") or "").rstrip("/").rsplit("/", 1)[-1])
    if not t or t.lower() in _GENERIC:
        t = f"{page} — {t}" if t else page
    return t[:200]


def select_rows(tables):
    """Pick documentation pages from dataset shards (pyarrow tables). Returns a list of row dicts."""
    out, seen_id, seen_sha = [], set(), set()
    for t in tables:
        urls = t["source_url"].to_pylist()
        keep = [i for i, u in enumerate(urls) if docset_of(u)]
        if not keep:
            continue
        sub = t.take(pa.array(keep)).to_pylist()
        for r in sub:
            c = r.get("content") or ""
            sha = r.get("content_sha1") or hashlib.sha1(c.encode()).hexdigest()
            if len(c) < 200 or r["doc_id"] in seen_id or sha in seen_sha:
                continue
            seen_id.add(r["doc_id"]); seen_sha.add(sha)
            ds = docset_of(r["source_url"])
            text = _INJECT.sub("", c)[:20000]
            out.append({"doc_id": r["doc_id"], "docset": ds, "title": title_of(r, text),
                        "source_url": r["source_url"] or "", "content": text})
    return out


def build(rows, out_dir, encode, encoder_built, n_buckets=128, batch=256, log=print):
    """rows: from select_rows. encode(list_of_passage_strings) -> float32 [n, d] L2-normalised."""
    import faiss
    t0 = time.time()
    os.makedirs(f"{out_dir}/content", exist_ok=True)
    n = len(rows)
    sets = {name: desc for name, _, _, desc in DOCSETS}
    passages = [f"passage: {r['title']} ({sets[r['docset']]})\n{clean(r['content'])}"[:2000] for r in rows]
    vecs = []
    for s in range(0, n, batch):
        vecs.append(np.asarray(encode(passages[s:s + batch]), dtype="float32"))
        if (s // batch) % 50 == 0:
            log(f"  encoded {min(n, s + batch):,}/{n:,}  {time.time() - t0:.0f}s")
    emb = np.concatenate(vecs) if vecs else np.zeros((0, 384), "float32"); del vecs
    d = emb.shape[1]
    nlist = int(min(1024, max(16, n // 64)))
    index = faiss.index_factory(d, f"IVF{nlist},SQ8", faiss.METRIC_INNER_PRODUCT)
    samp = np.random.RandomState(13).choice(n, min(n, 131072), replace=False)
    index.train(emb[samp]); index.add(emb); index.nprobe = 32
    faiss.write_index(index, f"{out_dir}/index.faiss")
    bucket = [int(hashlib.md5(r["doc_id"].encode()).hexdigest(), 16) % n_buckets for r in rows]
    snippet = [(lambda s: (s[:240] + "…") if len(s) > 240 else s)(clean(r["content"], keep_code=False).replace("\n", " "))
               for r in rows]
    pq.write_table(pa.table({"doc_id": [r["doc_id"] for r in rows], "docset": [r["docset"] for r in rows],
                             "title": [r["title"] for r in rows], "source_url": [r["source_url"] for r in rows],
                             "snippet": snippet, "bucket": bucket}), f"{out_dir}/meta.parquet", compression="zstd")
    by_b = {}
    for i, b in enumerate(bucket): by_b.setdefault(b, []).append(i)
    for b, ids in by_b.items():
        pq.write_table(pa.table({"doc_id": [rows[i]["doc_id"] for i in ids], "content": [rows[i]["content"] for i in ids]}),
                       f"{out_dir}/content/bucket_{b:03d}.parquet", compression="zstd")
    fp = f"{out_dir}/fts.sqlite"
    if os.path.exists(fp): os.remove(fp)
    db = sqlite3.connect(fp); db.execute("PRAGMA journal_mode=OFF"); db.execute("PRAGMA synchronous=OFF")
    db.execute(FTS_SCHEMA)
    db.executemany("INSERT INTO fts(rowid,title,event,task,labels,body) VALUES (?,?,?,?,?,?)",
                   [(i, r["title"], sets[r["docset"]], r["docset"], r["docset"].replace("-", " "),
                     clean(r["content"])[:12000]) for i, r in enumerate(rows)])
    db.execute("INSERT INTO fts(fts) VALUES('optimize')"); db.commit(); db.execute("VACUUM"); db.close()
    counts = Counter(r["docset"] for r in rows)
    cfg = {"version": 1, "n_docs": n, "dim": int(d), "encoder_built": encoder_built,
           "query_prefix": "query: ", "faiss_nprobe": 32, "fts": True, "fts_bm25": FTS_BM25, "rrf_k": 60,
           "n_content_buckets": n_buckets,
           "docsets": [{"name": nm, "description": sets[nm], "pages": counts.get(nm, 0)} for nm, *_ in DOCSETS if counts.get(nm)],
           "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    json.dump(cfg, open(f"{out_dir}/docs_config.json", "w"), indent=2)
    log(f"docs index: {n:,} pages in {len(cfg['docsets'])} docsets, {time.time() - t0:.0f}s | "
        + ", ".join(f"{x['name']} {x['pages']:,}" for x in cfg["docsets"]))
    return cfg
