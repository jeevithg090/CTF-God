#!/usr/bin/env python3
"""ctf_recall — find the past CTF write-ups most similar to the challenge in front of you.

    python tools/ctf_recall.py "RSA with small e and three related moduli" --category crypto -k 8
    python tools/ctf_recall.py "$(cat chal.py)" -k 10
    python tools/ctf_recall.py "ret2libc aslr pie leak" --category pwn --full   # print the full write-up

It ranks the write-ups in the Hugging Face dataset `jeevithg/ctf-writeups` by BM25-style keyword
relevance to your query, so a new challenge's keywords/strings surface the closest known solves.
First run downloads the Parquet shards to a local cache (~200 MB); later runs are offline and fast.

Deps:  pip install huggingface_hub pyarrow    (and `hf auth login`, the dataset is private)
Env:   CTF_HF_REPO (default jeevithg/ctf-writeups), CTF_RECALL_CACHE (default ~/.cache/ctf-recall)
"""
from __future__ import annotations

import argparse
import math
import os
import re
import sys
from collections import Counter
from pathlib import Path

REPO = os.environ.get("CTF_HF_REPO", "jeevithg/ctf-writeups")
CACHE = Path(os.environ.get("CTF_RECALL_CACHE", Path.home() / ".cache" / "ctf-recall"))
_WORD = re.compile(r"[a-z0-9_]{2,}")
_STOP = set("the a an and or of to in is it for with on as be this that from are was you your "
            "we our can not but if then so by at we i he she they them use used using get got "
            "one two flag ctf chall challenge writeup solve solution".split())


def tokens(text: str) -> list[str]:
    return [w for w in _WORD.findall((text or "").lower()) if w not in _STOP and not w.isdigit()]


def ensure_data() -> list[Path]:
    """Download the dataset's data/*.parquet shards into the local cache (once)."""
    from huggingface_hub import HfApi, hf_hub_download
    CACHE.mkdir(parents=True, exist_ok=True)
    files = [f for f in HfApi().list_repo_files(REPO, repo_type="dataset")
             if f.startswith("data/") and f.endswith(".parquet")]
    if not files:
        sys.exit(f"no data shards in {REPO} (is it the right repo, and are you logged in?)")
    local = []
    for i, f in enumerate(files, 1):
        print(f"\r[recall] fetching shards {i}/{len(files)} ...", end="", file=sys.stderr, flush=True)
        local.append(Path(hf_hub_download(REPO, f, repo_type="dataset", local_dir=CACHE)))
    print(" done", file=sys.stderr)
    return local


def load_rows(shards: list[Path], category: str | None):
    import pyarrow.parquet as pq
    cols = ["doc_id", "source_url", "title", "task", "event", "year", "category", "tags",
            "n_chars", "content"]
    for sh in shards:
        t = pq.read_table(sh, columns=cols)
        if category:
            import pyarrow.compute as pc
            t = t.filter(pc.equal(t["category"], category))
        yield from t.to_pylist()


def search(query: str, category: str | None, k: int) -> list[tuple[float, dict]]:
    q = Counter(tokens(query))
    if not q:
        sys.exit("query has no usable keywords")
    shards = ensure_data()
    rows = list(load_rows(shards, category))
    N = len(rows)
    if not N:
        sys.exit(f"no write-ups found (category={category!r})")
    # document frequency for IDF over the query terms only (cheap, single pass)
    doc_terms = []
    df = Counter()
    for r in rows:
        tf = Counter(t for t in tokens((r["title"] or "") + " " + (r["task"] or "") + " "
                                        + " ".join(r["tags"] or []) + " " + (r["content"] or "")[:8000])
                     if t in q)
        doc_terms.append(tf)
        for t in tf:
            df[t] += 1
    idf = {t: math.log(1 + (N - df[t] + 0.5) / (df[t] + 0.5)) for t in q}
    avg_len = sum(sum(tf.values()) for tf in doc_terms) / max(N, 1) or 1
    scored = []
    for r, tf in zip(rows, doc_terms):
        if not tf:
            continue
        dl = sum(tf.values())
        s = 0.0
        for t, qn in q.items():
            f = tf.get(t, 0)
            if f:
                s += idf[t] * (f * 2.5) / (f + 1.5 * (0.25 + 0.75 * dl / avg_len)) * (1 + 0.3 * (qn > 1))
        # a light boost for matches in the short fields (title/task/event/tags)
        head = (r["title"] or "") + " " + (r["task"] or "") + " " + (r["event"] or "") + " " + " ".join(r["tags"] or [])
        s += 1.5 * sum(1 for t in q if t in set(tokens(head)))
        if s > 0:
            scored.append((s, r))
    scored.sort(key=lambda x: -x[0])
    return scored[:k]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("query", help="challenge prompt, notable strings, or source — more is better")
    ap.add_argument("--category", "-c", help="restrict to one category (pwn, crypto, web, rev, ...)")
    ap.add_argument("-k", type=int, default=8, help="how many write-ups to return (default 8)")
    ap.add_argument("--full", action="store_true", help="print each match's full write-up, not just a snippet")
    a = ap.parse_args()
    hits = search(a.query, a.category, a.k)
    if not hits:
        print("no matching write-ups", file=sys.stderr)
        return
    qset = set(tokens(a.query))
    for rank, (score, r) in enumerate(hits, 1):
        head = f"{rank:>2}. [{score:5.1f}] {r['year'] or '----'} {r['category'] or '-':10} "
        print(f"{head}{(r['event'] or '')[:34]:34} {(r['task'] or r['title'] or '')[:40]}")
        print(f"      {r['source_url']}")
        if a.full:
            print("\n" + (r["content"] or "") + "\n" + "-" * 100)
        else:
            print(f"      {snippet(r['content'] or '', qset)}\n")


def snippet(content: str, qset: set[str], width: int = 220) -> str:
    """A short window of the write-up around the densest cluster of query terms."""
    low = content.lower()
    best_i, best_hits = 0, -1
    step = 120
    for i in range(0, max(len(low) - width, 1), step):
        window = low[i:i + width]
        h = sum(1 for t in qset if t in window)
        if h > best_hits:
            best_hits, best_i = h, i
    s = re.sub(r"\s+", " ", content[best_i:best_i + width]).strip()
    return ("…" + s + "…") if s else "(no preview)"


if __name__ == "__main__":
    main()
