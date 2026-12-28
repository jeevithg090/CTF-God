"""Import public Hugging Face datasets of CTF write-ups / challenge descriptions
into the unified ``documents`` store.

Discovery (done offline, see the project notes) turned up ~70 ``ctf``-tagged HF
datasets; almost all are synthetic instruction-tuning dumps, medical/robotics
noise that merely share the ``ctf`` token, or straight scrapes of CTFtime /
GitHub that the live crawler already covers.  The two that carry *real* write-up
or challenge text under a permissive licence are wired up in :data:`REGISTRY`:

  ``osint-ctf-corpus-fr``  bouddah/osint-ctf-corpus-fr   MIT         201 rows
                           full French OSINT CTF write-ups + agent playbooks
  ``alibaba-ctf``          Alibaba-AAIG/alibaba-ctf      Apache-2.0   87 rows
                           Tianchi "AI-vs-CTF" challenge tasks (harbor format)

Each entry is a :class:`Spec` describing the HF id, config, split, licence,
default role, and a ``map_row`` callable that turns one dataset row into kwargs
for :func:`ctfscrape.db.upsert_document`.  Rows are pulled over plain HTTP from
the datasets-server ``/rows`` JSON API (polite: sequential, paginated 100 at a
time, a short pause between pages); if that endpoint is unavailable the parquet
files under ``/api/datasets/<id>/parquet`` are downloaded and read with pyarrow
instead.

Run directly::

    CTF_DATA=/path/to/store python -m ctfscrape.sources.datasets --list
    CTF_DATA=/path/to/store python -m ctfscrape.sources.datasets osint-ctf-corpus-fr
    CTF_DATA=/path/to/store python -m ctfscrape.sources.datasets alibaba-ctf 20
"""
from __future__ import annotations

import io
import json
import sys
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass

import requests

from .. import config, db
from ..classify import category_of, year_of
from ..extract import content_hash, guess_lang, short_id, tidy_md

DS_SERVER = "https://datasets-server.huggingface.co"
HUB_API = "https://huggingface.co/api"
PAGE = 100          # datasets-server /rows hard caps length at 100
PAUSE = 0.7         # seconds between successive requests (be polite)
_TIMEOUT = 60


# --------------------------------------------------------------------------- spec
@dataclass
class Spec:
    hf_id: str                                   # canonical Hugging Face dataset id
    license: str                                 # SPDX-ish licence string stored on each doc
    role: str                                    # default documents.role for this source
    map_row: Callable[[Spec, dict], dict | None]
    config: str = "default"
    split: str = "train"
    note: str = ""


def _normalize_category(raw: str | None, fallback: str | None = None) -> str | None:
    if not raw:
        return fallback
    return category_of(raw) or fallback


# --------------------------------------------------------------- per-dataset mappers
def _map_osint_fr(spec: Spec, row: dict) -> dict | None:
    """bouddah/osint-ctf-corpus-fr: full French OSINT write-ups + skills/playbooks."""
    content = tidy_md(row.get("content") or "")
    if len(content) < 120:
        return None
    rtype = (row.get("type") or "").lower()
    role = {"writeup": "writeup", "challenge": "challenge", "task": "challenge",
            "skill": "index", "playbook": "index", "reference": "index"}.get(rtype, "writeup")
    orig_id = str(row.get("id") or short_id(spec.hf_id, content[:200]))
    title = row.get("title") or orig_id
    # the whole corpus is OSINT; keep the finer dataset label in extra
    category = _normalize_category(row.get("category"), "osint")
    lang = row.get("language") or guess_lang(content)
    return {
        "doc_id": f"hf:{short_id(spec.hf_id, orig_id)}",
        "source": f"hf:{spec.hf_id}",
        "source_url": f"https://huggingface.co/datasets/{spec.hf_id}",
        "parent": f"hf:{spec.hf_id}",
        "title": title,
        "category": category,
        "task": title,
        "year": year_of(title, content),
        "language": lang,
        "license": spec.license,
        "role": role,
        "content_md": content,
        "content_sha1": content_hash(content),
        "n_chars": len(content),
        "extra": {"hf_id": spec.hf_id, "orig_id": orig_id, "row_type": row.get("type"),
                  "dataset_category": row.get("category"), "src": row.get("source"),
                  "source_file": row.get("source_file")},
    }


def _map_harbor(spec: Spec, row: dict) -> dict | None:
    """Harbor-format challenge task (Alibaba-AAIG/alibaba-ctf and compatible repos).

    One row == one challenge: an ``instruction`` (the task statement handed to a
    solver agent), a free-text ``description`` and a ``metadata`` struct carrying
    category / difficulty / flag / source event.
    """
    meta = row.get("metadata") or {}
    if isinstance(meta, str):
        try:
            meta = json.loads(meta)
        except Exception:  # noqa: BLE001
            meta = {}
    name = row.get("name") or row.get("location") or ""
    location = row.get("location") or name
    description = (row.get("description") or "").strip()
    instruction = (row.get("instruction") or "").strip()
    parts = [f"# {name}" if name else ""]
    if description:
        parts.append(description)
    if instruction:
        parts.append("## Task\n\n" + instruction)
    content = tidy_md("\n\n".join(p for p in parts if p))
    if len(content) < 80:
        return None
    files = row.get("files") or []
    solve = [f for f in files if isinstance(f, str) and ("solve" in f.lower() or "solution" in f.lower())]
    event = meta.get("source") or (name.split("-")[0] if "-" in name else None)
    category = _normalize_category(meta.get("category") or meta.get("challenge_type"), "misc")
    return {
        "doc_id": f"hf:{short_id(spec.hf_id, location or name)}",
        "source": f"hf:{spec.hf_id}",
        "source_url": f"https://huggingface.co/datasets/{spec.hf_id}",
        "parent": f"hf:{spec.hf_id}",
        "title": name or location,
        "event": event,
        "category": category,
        "task": location or name,
        "year": year_of(name, location, str(meta.get("source"))),
        "language": guess_lang(content),
        "license": spec.license,
        "role": spec.role,
        "content_md": content,
        "content_sha1": content_hash(content),
        "n_chars": len(content),
        "files": solve or None,
        "extra": {"hf_id": spec.hf_id, "orig_name": name, "location": location,
                  "difficulty": meta.get("difficulty"), "flag": meta.get("flag"),
                  "challenge_source": meta.get("source"), "all_files": files or None},
    }


REGISTRY: dict[str, Spec] = {
    "osint-ctf-corpus-fr": Spec(
        hf_id="bouddah/osint-ctf-corpus-fr", license="MIT", role="writeup",
        map_row=_map_osint_fr, config="default", split="train",
        note="Real francophone OSINT CTF write-ups + agent playbooks; full text."),
    "alibaba-ctf": Spec(
        hf_id="Alibaba-AAIG/alibaba-ctf", license="Apache-2.0", role="challenge",
        map_row=_map_harbor, config="default", split="test",
        note="Tianchi AI-vs-CTF 2023 challenge tasks (harbor format)."),
}
# accept either the short key or the full HF id on the command line / in code
_BY_HF_ID = {s.hf_id.lower(): s for s in REGISTRY.values()}


def resolve(name: str) -> Spec:
    if name in REGISTRY:
        return REGISTRY[name]
    s = _BY_HF_ID.get(name.lower())
    if s is None:
        raise KeyError(f"unknown dataset {name!r}; known: {', '.join(sorted(REGISTRY))}")
    return s


# ------------------------------------------------------------------- row fetching
_session: requests.Session | None = None


def _get() -> requests.Session:
    global _session
    if _session is None:
        _session = requests.Session()
        _session.headers.update({"User-Agent": config.USER_AGENT, "Accept": "application/json"})
    return _session


def _rows_api(spec: Spec, limit: int | None) -> Iterator[dict]:
    """Primary path: datasets-server /rows (JSON, already-decoded cell values)."""
    offset, yielded = 0, 0
    while True:
        want = PAGE if limit is None else min(PAGE, limit - yielded)
        if want <= 0:
            return
        r = _get().get(f"{DS_SERVER}/rows", params={
            "dataset": spec.hf_id, "config": spec.config, "split": spec.split,
            "offset": offset, "length": want}, timeout=_TIMEOUT)
        if r.status_code != 200:
            raise RuntimeError(f"/rows HTTP {r.status_code}: {r.text[:200]}")
        data = r.json()
        rows = data.get("rows") or []
        if not rows:
            return
        for rr in rows:
            yield rr.get("row") or {}
            yielded += 1
            if limit is not None and yielded >= limit:
                return
        total = data.get("num_rows_total")
        offset += len(rows)
        if total is not None and offset >= total:
            return
        time.sleep(PAUSE)


def _rows_parquet(spec: Spec, limit: int | None) -> Iterator[dict]:
    """Fallback path: download the auto-converted parquet shards and read them."""
    import pyarrow.parquet as pq  # local import so the module loads without pyarrow

    r = _get().get(f"{HUB_API}/datasets/{spec.hf_id}/parquet", timeout=_TIMEOUT)
    r.raise_for_status()
    tree = r.json()
    urls = ((tree.get(spec.config) or {}).get(spec.split)) or []
    if not urls:
        raise RuntimeError(f"no parquet for {spec.hf_id} [{spec.config}/{spec.split}]")
    yielded = 0
    for u in urls:
        body = _get().get(u, timeout=_TIMEOUT)
        body.raise_for_status()
        table = pq.read_table(io.BytesIO(body.content))
        for rec in table.to_pylist():
            yield rec
            yielded += 1
            if limit is not None and yielded >= limit:
                return
        time.sleep(PAUSE)


def iter_rows(spec: Spec, limit: int | None) -> Iterator[dict]:
    try:
        yield from _rows_api(spec, limit)
        return
    except Exception as e:  # noqa: BLE001 - viewer is sometimes down; fall back to parquet
        sys.stderr.write(f"[datasets] /rows failed for {spec.hf_id} ({e}); trying parquet\n")
    yield from _rows_parquet(spec, limit)


# --------------------------------------------------------------------- public API
def import_dataset(name: str, limit: int | None = None) -> int:
    """Download a registered HF dataset and upsert its rows into ``documents``.

    Returns the number of documents written.  ``name`` is a REGISTRY key or a
    full ``owner/dataset`` HF id that is registered.
    """
    spec = resolve(name)
    n = 0
    for row in iter_rows(spec, limit):
        try:
            doc = spec.map_row(spec, row)
        except Exception as e:  # noqa: BLE001 - one bad row must not abort the import
            sys.stderr.write(f"[datasets] map error in {spec.hf_id}: {e!r}\n")
            continue
        if not doc:
            continue
        db.upsert_document(doc)
        n += 1
    return n


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        print("supported:", ", ".join(sorted(REGISTRY)))
        return 0
    if argv[0] in ("--list", "list"):
        for key, s in sorted(REGISTRY.items()):
            print(f"{key:24} {s.hf_id:34} {s.license:11} role={s.role:9} {s.note}")
        return 0
    name = argv[0]
    limit = int(argv[1]) if len(argv) > 1 else None
    n = import_dataset(name, limit)
    print(f"{name}: imported {n} documents into {db.STATE_DB}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
