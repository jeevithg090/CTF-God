"""CTF Brain runtime core: encode a query, search the index, classify, fetch full write-ups.

Supports v2 brains (hybrid search: FAISS dense + SQLite FTS5 BM25, fused with reciprocal-rank fusion;
per-label head thresholds; ONNX file named in brain_config.json) and still reads v1 brains.

No torch. Dependencies: onnxruntime, tokenizers, faiss-cpu, numpy, pyarrow, huggingface_hub.
Artifacts are pulled from the HF model repo in CTF_BRAIN_REPO and cached under ~/.cache/ctf-brain; the cache
re-syncs every CTF_BRAIN_REFRESH_DAYS days (default 7), so a new training run reaches you.
Auth: your `hf auth login` token (or HF_TOKEN in the environment).
Offline: a `.offline` file in the cache (written by `install.sh --brain-dir`) or CTF_BRAIN_OFFLINE=1 means
the bundled brain is used as-is and the Hub is never contacted.
"""
from __future__ import annotations

import functools
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
import unicodedata
from collections import defaultdict
from pathlib import Path

import numpy as np

from .safety import sanitize, sanitize_field  # untrusted-content defences (shared across the runtime)

DEFAULT_REPO = "jeevithg/ctf-brain"
CACHE = Path(os.environ.get("CTF_BRAIN_CACHE", Path.home() / ".cache" / "ctf-brain"))


def _model_repo(cache: Path) -> str:
    """CTF_BRAIN_REPO, else the repo install.sh saved, else the default. The saved copy matters because
    the hook and the MCP server are started by the agent, without the variables of the user's shell."""
    saved = cache / "model_repo"
    return os.environ.get("CTF_BRAIN_REPO") or (saved.read_text().strip() if saved.is_file() else "") or DEFAULT_REPO


MODEL_REPO = _model_repo(CACHE)
REFRESH_DAYS = float(os.environ.get("CTF_BRAIN_REFRESH_DAYS", "7"))
PATTERNS = ["brain_config.json", "heads.npz", "index.faiss", "meta.parquet", "fts.sqlite", "onnx/*",
            "docs/docs_config.json", "docs/index.faiss", "docs/meta.parquet", "docs/fts.sqlite"]

# ---- text cleaning (mirror of the training notebook; inline so the runtime is self-contained) -----
_CODE = re.compile(r"```.*?```|~~~.*?~~~", re.S)
_IMG = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_HTML = re.compile(r"<[^>]+>")
_URL = re.compile(r"https?://\S+")
_WS = re.compile(r"[ \t]+")
def _clean(t: str, keep_code: bool = True) -> str:
    t = unicodedata.normalize("NFKC", t or "").replace("\r\n", "\n").replace("\r", "\n")
    t = _IMG.sub(" ", t)
    t = _LINK.sub(r"\1", t)
    t = _CODE.sub((lambda m: " " + m.group(0)[3:-3][:400] + " ") if keep_code else " ", t)
    t = _HTML.sub(" ", t)
    t = _URL.sub(" ", t)
    t = _WS.sub(" ", t)
    return t.strip()


# ---- keyword query + rank fusion (identical to the notebook's fts_query / rrf) --------------------
_FTS_TOK = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}|\d{3,}")
_STOP = set("""the and for that this with from have has had are was were will would could should can
not but you your our out use used using into then than them they their there here what when where which
who how why all any each its it's also just like get got one two flag ctf challenge challenges solve
solved solution writeup write writeups task file files first next after before some more most very
query passage https http www com org html png jpg readme md let see now way need make made""".split())
_BM25_OK = re.compile(r"^bm25\(fts(\s*,\s*[0-9.]+)*\)$")


def fts_query(text: str, max_terms: int = 32):
    seen, toks = set(), []
    for t in _FTS_TOK.findall(text or ""):
        tl = t.lower()
        if tl in _STOP or tl in seen:
            continue
        seen.add(tl); toks.append(tl)
    # distinctive tokens first: identifiers (underscore / digits), then longer words
    toks.sort(key=lambda t: (not ("_" in t or any(c.isdigit() for c in t)), -len(t)))
    toks = [t.replace('"', "") for t in toks[:max_terms]]
    return " OR ".join(f'"{t}"' for t in toks) if toks else None


def rrf(rank_lists, k: int = 60, weights=None):
    """Reciprocal-rank fusion. `weights` (one per list) lets a stronger signal count for more; the
    default is equal weights. We weight the dense list above keyword search because, on this brain's
    own eval, dense alone beats equal-weight hybrid at rank 1 — equal RRF dilutes a strong exact hit.
    Ties break toward the earlier (dense) list so its top result is never pushed down by a keyword tie."""
    sc, first = defaultdict(float), {}
    for li, lst in enumerate(rank_lists):
        w = 1.0 if weights is None else float(weights[li])
        for r, i in enumerate(lst):
            sc[i] += w / (k + r + 1)
            first.setdefault(i, (li, r))
    return [i for i, _ in sorted(sc.items(), key=lambda x: (-x[1], first[x[0]]))]


def _fuse(dense: list[int], kw: list[int], cfg: dict) -> list[int]:
    """Fuse dense (semantic) and keyword (BM25) rankings. Two guards over plain RRF, both tunable via
    brain_config, keep the top of the list from regressing while keyword search still improves deeper recall:
      - fuse_weights [dense, keyword] (default [2.0, 1.0]): the stronger signal counts for more;
      - fuse_anchor (default 1): pin the top-N dense hits at the front, so the best semantic match is never
        displaced by a keyword tie. On this brain's eval, dense alone beats equal-weight hybrid at rank 1,
        so anchoring makes hybrid's recall@1 at least match dense's by construction."""
    k = int(cfg.get("rrf_k", 60))
    weights = cfg.get("fuse_weights", [2.0, 1.0])
    anchor = int(cfg.get("fuse_anchor", 1))
    order = rrf([dense, kw], k, weights=weights)
    if anchor > 0 and dense:
        head = dense[:anchor]
        hset = set(head)
        order = head + [i for i in order if i not in hset]
    return order


def _keyword(db, cfg: dict, text: str, depth: int) -> list[int]:
    q = fts_query(text)
    if db is None or not q:
        return []
    bm25 = cfg.get("fts_bm25") or "bm25(fts)"
    if not _BM25_OK.match(bm25):
        bm25 = "bm25(fts)"
    try:
        return [r[0] for r in db.execute(f"SELECT rowid FROM fts WHERE fts MATCH ? ORDER BY {bm25} LIMIT ?", (q, depth))]
    except sqlite3.Error:
        return []


def _open_fts(path: Path):
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True, check_same_thread=False) if path.exists() else None


# ---- download / cache ---------------------------------------------------------------------------
def _token():
    return os.environ.get("HF_TOKEN") or os.environ.get("HUGGINGFACE_TOKEN") or None   # None: use hf login


def _sync(root: Path):
    from huggingface_hub import snapshot_download
    snapshot_download(MODEL_REPO, repo_type="model", token=_token(), local_dir=root, allow_patterns=PATTERNS)
    (root / ".synced").write_text(str(time.time()))


def _required(root: Path, cfg: dict) -> list[Path]:
    req = [root / "heads.npz", root / "index.faiss", root / "meta.parquet", root / "onnx" / "tokenizer.json"]
    if cfg.get("onnx_file"):
        req.append(root / cfg["onnx_file"])
    if cfg.get("fts"):
        req.append(root / "fts.sqlite")
    return req


class Brain:
    def __init__(self, refresh: bool = False):
        self.root = CACHE / "repo"
        cfgp = self.root / "brain_config.json"
        stamp = self.root / ".synced"
        cfg = json.load(open(cfgp)) if cfgp.exists() else None
        self.offline = (self.root / ".offline").exists() or bool(os.environ.get("CTF_BRAIN_OFFLINE"))
        if self.offline and cfg is None:
            raise FileNotFoundError(f"offline mode but no brain in {self.root} (install with install.sh --brain-dir)")
        stale = not self.offline and (cfg is None or any(not p.exists() for p in _required(self.root, cfg))
                 or (REFRESH_DAYS > 0 and (not stamp.exists()
                                           or time.time() - float(stamp.read_text() or 0) > REFRESH_DAYS * 86400)))
        if (refresh and not self.offline) or stale:
            try:
                _sync(self.root)
            except Exception as e:  # offline with a usable cache: carry on with what we have
                if cfg is None:
                    raise
                print(f"ctf-brain: could not refresh the brain ({type(e).__name__}); using the cached copy",
                      file=sys.stderr)
        self.cfg = json.load(open(cfgp))
        self.version = int(self.cfg.get("version", 1))
        self._enc = self._tok = self._index = self._meta = self._heads = self._fts = self._docs = None

    # ---- lazy loaders ------------------------------------------------------
    @property
    def tok(self):
        if self._tok is None:
            from tokenizers import Tokenizer
            self._tok = Tokenizer.from_file(str(self.root / "onnx" / "tokenizer.json"))
            self._tok.enable_truncation(max_length=int(self.cfg.get("max_seq_len", 256)))
        return self._tok

    def _onnx_path(self) -> Path:
        for rel in (self.cfg.get("onnx_file"), "onnx/model_int8.onnx", "onnx/model_fp32.onnx"):
            if rel and (self.root / rel).exists():
                return self.root / rel
        raise FileNotFoundError(f"no ONNX encoder under {self.root / 'onnx'}")

    @property
    def enc(self):
        if self._enc is None:
            import onnxruntime as ort
            so = ort.SessionOptions()
            so.intra_op_num_threads = int(os.environ.get("CTF_BRAIN_THREADS", "4"))
            self._enc = ort.InferenceSession(str(self._onnx_path()), sess_options=so,
                                             providers=["CPUExecutionProvider"])
            self._enc_inputs = {i.name for i in self._enc.get_inputs()}
        return self._enc

    @property
    def index(self):
        if self._index is None:
            import faiss
            self._index = faiss.read_index(str(self.root / "index.faiss"))
            if hasattr(self._index, "nprobe"):
                self._index.nprobe = int(self.cfg.get("faiss_nprobe", 16))
        return self._index

    @property
    def meta(self):
        """pyarrow Table (row n = FAISS id n = FTS rowid n). Kept columnar: a full brain has ~1M rows."""
        if self._meta is None:
            import pyarrow.parquet as pq
            self._meta = pq.read_table(self.root / "meta.parquet")
        return self._meta

    def rows(self, ids) -> list[dict]:
        import pyarrow as pa
        return self.meta.take(pa.array(list(ids), pa.int64())).to_pylist() if len(ids) else []

    @property
    def heads(self):
        if self._heads is None:
            self._heads = np.load(self.root / "heads.npz", allow_pickle=False)
        return self._heads

    @property
    def fts(self):
        if self._fts is None and self.cfg.get("fts") and (self.root / "fts.sqlite").exists():
            self._fts = sqlite3.connect(f"file:{self.root / 'fts.sqlite'}?mode=ro", uri=True, check_same_thread=False)
        return self._fts

    # ---- encoding ----------------------------------------------------------
    def _embed(self, texts: list[str]) -> np.ndarray:
        enc_b = self.tok.encode_batch(texts)
        maxlen = max(len(e.ids) for e in enc_b)
        ids = np.array([e.ids + [0] * (maxlen - len(e.ids)) for e in enc_b], dtype="int64")
        mask = np.array([e.attention_mask + [0] * (maxlen - len(e.ids)) for e in enc_b], dtype="int64")
        sess = self.enc
        feed = {"input_ids": ids, "attention_mask": mask}
        if "token_type_ids" in self._enc_inputs:        # BERT-family encoders need this (zeros)
            feed["token_type_ids"] = np.zeros_like(ids)
        hidden = sess.run(None, {k: v for k, v in feed.items() if k in self._enc_inputs})[0]
        m = mask[:, :, None].astype("float32")          # e5: mean pooling, then L2 normalize
        vec = (hidden * m).sum(1) / np.clip(m.sum(1), 1e-9, None)
        vec /= np.clip(np.linalg.norm(vec, axis=1, keepdims=True), 1e-9, None)
        return vec.astype("float32")

    def embed_query(self, text: str) -> np.ndarray:
        return self._embed([self.cfg.get("query_prefix", "query: ") + _clean(text)])[0]

    # ---- public ops --------------------------------------------------------
    def classify(self, text: str, k_tech: int = 6, k_tool: int = 6, v: np.ndarray | None = None):
        v = self.embed_query(text) if v is None else v
        H = self.heads
        cats = [str(c) for c in H["categories"]]
        logits = H["Wcat"] @ v + H["bcat"]
        probs = _softmax(logits)
        category = [{"category": cats[i], "score": round(float(probs[i]), 3)} for i in np.argsort(-logits)[:3]]
        tech = _ml_topk(v, H["Wtech"], H["btech"], [str(x) for x in H["techniques"]], H["tech_keep"], k_tech,
                        H["tech_thr"] if "tech_thr" in H.files else None)
        tools = _ml_topk(v, H["Wtool"], H["btool"], [str(x) for x in H["tools"]], H["tool_keep"], k_tool,
                         H["tool_thr"] if "tool_thr" in H.files else None)
        urls = {str(t): str(u) for t, u in zip(H["tools"], H["tool_urls"])} if "tool_urls" in H.files else {}
        for t in tools:
            t["url"] = urls.get(t["label"], "")
        return {"category": category, "techniques": tech, "tools": tools}

    def keyword_ids(self, text: str, depth: int) -> list[int]:
        return _keyword(self.fts, self.cfg, text, depth)

    @property
    def docs(self):
        """The docs reference index (official documentation pages), or None if this brain has none."""
        if self._docs is None and (self.root / "docs" / "docs_config.json").exists():
            self._docs = Docs(self)
        return self._docs

    def search(self, text: str, k: int = 8, category: str | None = None, v: np.ndarray | None = None):
        """Hybrid search: dense (FAISS) + keyword (FTS5 BM25), fused with reciprocal-rank fusion."""
        v = self.embed_query(text) if v is None else v
        depth = 50 if not category else 400
        D, I = self.index.search(v.reshape(1, -1), depth)
        dense = [int(i) for i in I[0] if i >= 0]
        cos = {int(i): float(s) for s, i in zip(D[0], I[0]) if i >= 0}
        kw = self.keyword_ids(text, depth)
        kwset = set(kw)
        order = _fuse(dense, kw, self.cfg) if kw else dense
        out = []
        for start in range(0, len(order), 64):         # fetch metadata in small batches
            chunk = order[start:start + 64]
            for i, r in zip(chunk, self.rows(chunk)):
                if category and r.get("category") != category:
                    continue
                how = "both" if (i in cos and i in kwset) else ("meaning" if i in cos else "keyword")
                out.append({
                    "rank": len(out) + 1, "doc_id": r["doc_id"], "score": round(cos[i], 3) if i in cos else None,
                    "match": how, "title": sanitize_field(r.get("title", "")), "event": sanitize_field(r.get("event", "")),
                    "task": sanitize_field(r.get("task", "")), "year": r.get("year"), "category": r.get("category", ""),
                    "techniques": sanitize_field(r.get("techniques", "")), "tools": sanitize_field(r.get("tools", "")),
                    "url": sanitize_field(r.get("source_url", "")),
                    "snippet": re.sub(r"\s+", " ", sanitize(r.get("snippet", ""))).strip(),
                })
                if len(out) >= k:
                    return out
        return out

    _FETCH_COLS = ("doc_id", "source_url", "event", "task", "category", "techniques", "license", "bucket")

    def _meta_row(self, doc_id: str) -> dict:
        """Metadata for one write-up. Uses the in-memory table if a search already loaded it; otherwise
        reads only a few columns for that doc_id (a one-off `fetch` doesn't load ~1M rows of metadata)."""
        import pyarrow.compute as pc
        import pyarrow.parquet as pq
        if self._meta is not None:
            pos = pc.index(self._meta["doc_id"], doc_id).as_py()
            return self._meta.slice(pos, 1).to_pylist()[0] if pos is not None and pos >= 0 else {}
        path = self.root / "meta.parquet"
        cols = [c for c in self._FETCH_COLS if c in pq.read_schema(path).names]
        t = pq.read_table(path, columns=cols, filters=[("doc_id", "==", doc_id)])
        return t.to_pylist()[0] if t.num_rows else {}

    def fetch(self, doc_id: str, grep: str | None = None, context: int = 4) -> dict | None:
        """Full text of one write-up (content bucket downloaded on demand), optionally only the lines
        matching `grep` with `context` lines around each match."""
        import pyarrow.parquet as pq
        meta = self._meta_row(doc_id)
        b = meta.get("bucket")
        if b is None:
            b = int(hashlib.md5(doc_id.encode()).hexdigest(), 16) % int(self.cfg["n_content_buckets"])
        path = self.root / "content" / f"bucket_{int(b):03d}.parquet"      # bundled / already downloaded
        if not path.exists():
            if self.offline:
                return None
            from huggingface_hub import hf_hub_download  # slow import: only when we must download
            path = hf_hub_download(MODEL_REPO, f"content/bucket_{int(b):03d}.parquet", repo_type="model",
                                   token=_token(), local_dir=self.root)
        hit = pq.read_table(path, filters=[("doc_id", "==", doc_id)])
        if not hit.num_rows:
            return None
        content = sanitize(hit["content"][0].as_py() or "")
        res = {"doc_id": doc_id, "url": sanitize_field(meta.get("source_url", "")), "event": sanitize_field(meta.get("event", "")),
               "task": sanitize_field(meta.get("task", "")), "category": meta.get("category", ""),
               "techniques": sanitize_field(meta.get("techniques", "")), "license": sanitize_field(meta.get("license", "")), "content": content}
        if grep:
            res["matches"] = grep_lines(content, grep, context)
        return res

    def _bucket_of(self, doc_id: str, meta: dict | None = None) -> int:
        b = (meta or {}).get("bucket")
        if b is None:
            b = int(hashlib.md5(doc_id.encode()).hexdigest(), 16) % int(self.cfg["n_content_buckets"])
        return int(b)

    def fetch_many(self, doc_ids, grep: str | None = None, context: int = 4) -> list[dict]:
        """Fetch several write-ups in one go. Groups ids by content bucket so each parquet file is read
        once and each missing bucket is downloaded at most once — reading the 3 closest solves costs one
        call, not three. Returns results in the requested order; missing ids are skipped."""
        import pyarrow.parquet as pq
        seen, ordered = set(), []
        for d in doc_ids:                                   # de-dup, preserve order
            if d and d not in seen:
                seen.add(d); ordered.append(d)
        by_bucket: dict[int, list[str]] = defaultdict(list)
        metas = {d: self._meta_row(d) for d in ordered}
        for d in ordered:
            by_bucket[self._bucket_of(d, metas[d])].append(d)
        found: dict[str, dict] = {}
        for bucket, ids in by_bucket.items():
            path = self.root / "content" / f"bucket_{bucket:03d}.parquet"
            if not path.exists():
                if self.offline:
                    continue
                from huggingface_hub import hf_hub_download
                path = Path(hf_hub_download(MODEL_REPO, f"content/bucket_{bucket:03d}.parquet",
                                            repo_type="model", token=_token(), local_dir=self.root))
            hit = pq.read_table(path, filters=[("doc_id", "in", ids)])
            for row in hit.to_pylist():
                d, meta = row["doc_id"], metas.get(row["doc_id"], {})
                content = sanitize(row.get("content") or "")
                res = {"doc_id": d, "url": sanitize_field(meta.get("source_url", "")), "event": sanitize_field(meta.get("event", "")),
                       "task": sanitize_field(meta.get("task", "")), "category": meta.get("category", ""),
                       "techniques": sanitize_field(meta.get("techniques", "")), "license": sanitize_field(meta.get("license", "")),
                       "content": content}
                if grep:
                    res["matches"] = grep_lines(content, grep, context)
                found[d] = res
        return [found[d] for d in ordered if d in found]

    def brief(self, text: str, k: int = 6, excerpt: int = 0, excerpt_chars: int = 1200) -> dict:
        v = self.embed_query(text)                     # encode once, reuse for both
        out = {"classify": self.classify(text, v=v), "similar": self.search(text, k=k, v=v),
               "n_writeups": self.cfg.get("n_writeups"), "version": self.version}
        if excerpt > 0 and out["similar"]:
            # pull the opening of the closest write-ups so the agent can start reading real solves from
            # the same call — bounded so it never floods context. Best-effort: skip silently if offline.
            try:
                docs = self.fetch_many([h["doc_id"] for h in out["similar"][:excerpt]])
                for d in docs:
                    body = (d.get("content") or "").strip()
                    d["excerpt"] = body[:excerpt_chars] + (" …[truncated]" if len(body) > excerpt_chars else "")
                    d.pop("content", None)
                out["excerpts"] = docs
            except Exception as e:                     # best-effort: surface, don't fail the brief
                out["_excerpt_error"] = type(e).__name__
        return out

    def status(self) -> dict:
        c = self.cfg
        return {"repo": "(offline bundle)" if self.offline else MODEL_REPO, "cache": str(self.root),
                "version": self.version, "built": c.get("built"),
                "n_writeups": c.get("n_writeups"), "onnx": str(self._onnx_path().relative_to(self.root)),
                "hybrid": bool(c.get("fts")) and (self.root / "fts.sqlite").exists(),
                "docs": ({"pages": self.docs.cfg.get("n_docs"), "meaning_search": self.docs.dense_ok,
                          "docsets": [d["name"] for d in self.docs.cfg.get("docsets", [])]} if self.docs else None),
                "metrics": {k: v for k, v in (c.get("metrics") or {}).items() if k in ("tuned_hybrid", "tuned_dense")}}


class Docs:
    """Official documentation pages (Windows API, MDN, Kubernetes, AWS CLI, debugger manuals, file formats...)
    kept out of the write-up index and searched separately, with the brain's encoder + FTS5 keywords."""

    def __init__(self, brain: Brain):
        self.b, self.root = brain, brain.root / "docs"
        self.cfg = json.load(open(self.root / "docs_config.json"))
        # vectors are only comparable with queries from the same encoder build; otherwise keywords only
        self.dense_ok = bool(self.cfg.get("encoder_built")) and self.cfg.get("encoder_built") == brain.cfg.get("built") \
            and (self.root / "index.faiss").exists()
        self._index = self._meta = self._fts = None

    @property
    def index(self):
        if self._index is None:
            import faiss
            self._index = faiss.read_index(str(self.root / "index.faiss"))
            if hasattr(self._index, "nprobe"):
                self._index.nprobe = int(self.cfg.get("faiss_nprobe", 32))
        return self._index

    @property
    def meta(self):
        if self._meta is None:
            import pyarrow.parquet as pq
            self._meta = pq.read_table(self.root / "meta.parquet")
        return self._meta

    @property
    def fts(self):
        if self._fts is None:
            self._fts = _open_fts(self.root / "fts.sqlite")
        return self._fts

    def search(self, text: str, k: int = 6, docset: str | None = None) -> list[dict]:
        import pyarrow as pa
        depth = 50 if not docset else 400
        dense, cos = [], {}
        if self.dense_ok:
            D, I = self.index.search(self.b.embed_query(text).reshape(1, -1), depth)
            dense = [int(i) for i in I[0] if i >= 0]
            cos = {int(i): float(s) for s, i in zip(D[0], I[0]) if i >= 0}
        kw = _keyword(self.fts, self.cfg, text, depth)
        kwset = set(kw)
        order = _fuse(dense, kw, self.cfg) if (dense and kw) else (dense or kw)
        out = []
        for start in range(0, len(order), 64):
            chunk = order[start:start + 64]
            for i, r in zip(chunk, self.meta.take(pa.array(chunk, pa.int64())).to_pylist()):
                if docset and r["docset"] != docset:
                    continue
                how = "both" if (i in cos and i in kwset) else ("meaning" if i in cos else "keyword")
                out.append({"rank": len(out) + 1, "doc_id": r["doc_id"], "docset": r["docset"], "title": r["title"],
                            "url": r["source_url"], "score": round(cos[i], 3) if i in cos else None, "match": how,
                            "snippet": re.sub(r"\s+", " ", sanitize(r.get("snippet", ""))).strip()})
                if len(out) >= k:
                    return out
        return out

    def fetch(self, doc_id: str, grep: str | None = None, context: int = 4) -> dict | None:
        import pyarrow.parquet as pq
        m = pq.read_table(self.root / "meta.parquet", filters=[("doc_id", "==", doc_id)])
        if not m.num_rows:
            return None
        meta = m.to_pylist()[0]
        rel = f"docs/content/bucket_{int(meta['bucket']):03d}.parquet"
        path = self.b.root / rel
        if not path.exists():
            if self.b.offline:
                return None
            from huggingface_hub import hf_hub_download
            path = hf_hub_download(MODEL_REPO, rel, repo_type="model", token=_token(), local_dir=self.b.root)
        hit = pq.read_table(path, filters=[("doc_id", "==", doc_id)])
        if not hit.num_rows:
            return None
        content = sanitize(hit["content"][0].as_py() or "")
        res = {"doc_id": doc_id, "docset": meta["docset"], "title": meta["title"], "url": meta["source_url"],
               "content": content}
        if grep:
            res["matches"] = grep_lines(content, grep, context)
        return res


def grep_lines(text: str, pattern: str, context: int = 4) -> str:
    try:
        rx = re.compile(pattern, re.I)
    except re.error:
        rx = re.compile(re.escape(pattern), re.I)
    lines, keep = text.splitlines(), set()
    for i, ln in enumerate(lines):
        if rx.search(ln):
            keep.update(range(max(0, i - context), min(len(lines), i + context + 1)))
    out, last = [], -2
    for i in sorted(keep):
        if i != last + 1:
            out.append("---")
        out.append(f"{i + 1:5d}: {lines[i]}"); last = i
    return "\n".join(out) if out else f"(no lines match {pattern!r})"


def _softmax(x):
    e = np.exp(x - x.max())
    return e / e.sum()


def _ml_topk(v, W, b, names, keep, k, thr=None):
    s = 1 / (1 + np.exp(-(W @ v + b)))
    cand = [{"label": str(names[int(j)]), "score": round(float(s[int(j)]), 3)}
            for j in keep if s[int(j)] >= (float(thr[int(j)]) if thr is not None else 0.5)]
    cand.sort(key=lambda x: -x["score"])
    return cand[:k]


@functools.lru_cache(maxsize=1)
def get_brain() -> Brain:
    return Brain()
