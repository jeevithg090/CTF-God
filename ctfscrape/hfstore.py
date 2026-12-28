"""Hugging Face dataset storage.

Write-ups are stored as Parquet shards in a dataset repo (`CTF_HF_REPO`):
  data/<batch>.parquet         one row per unique write-up (metadata + full Markdown content)
  duplicates/<batch>.parquet   exact duplicates: metadata + canonical_id, no content
  stats.json                   running totals
  README.md                    dataset card (load instructions, schema, licensing)

Shards are built in memory and committed directly, so nothing is written to the local disk.
Authentication uses the token saved by `hf auth login` (~/.cache/huggingface/token).
"""
from __future__ import annotations

import io
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import requests
from huggingface_hub import CommitOperationAdd, HfApi
from huggingface_hub.utils import build_hf_headers, disable_progress_bars

from . import config

disable_progress_bars()  # keep logs/sync.log readable

CARD = Path(__file__).resolve().parent / "hf_dataset_card.md"

WRITEUP_SCHEMA = pa.schema([
    ("doc_id", pa.string()), ("source", pa.string()), ("source_url", pa.string()),
    ("parent", pa.string()), ("title", pa.string()), ("event", pa.string()),
    ("event_id", pa.int64()), ("year", pa.int32()), ("category", pa.string()),
    ("task", pa.string()), ("tags", pa.list_(pa.string())), ("author", pa.string()),
    ("team", pa.string()), ("language", pa.string()), ("license", pa.string()),
    ("role", pa.string()), ("content_sha1", pa.string()), ("n_chars", pa.int64()),
    ("files", pa.list_(pa.string())), ("resolved", pa.bool_()), ("match_score", pa.float64()),
    ("fetched", pa.float64()), ("content", pa.string()),
])

DUPLICATE_SCHEMA = pa.schema([
    ("doc_id", pa.string()), ("source", pa.string()), ("source_url", pa.string()),
    ("canonical_id", pa.string()), ("content_sha1", pa.string()), ("event", pa.string()),
    ("year", pa.int32()), ("category", pa.string()), ("task", pa.string()),
    ("author", pa.string()), ("license", pa.string()), ("fetched", pa.float64()),
])


def _to_int(v):
    try:
        return int(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _to_float(v):
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def clean_row(r: dict, schema: pa.Schema) -> dict:
    """Coerce one record to the schema's column types (unknown keys are dropped)."""
    out = {}
    for f in schema:
        v = r.get(f.name)
        if pa.types.is_list(f.type):
            v = [str(x) for x in v] if isinstance(v, list) else ([] if v in (None, "") else [str(v)])
        elif pa.types.is_integer(f.type):
            v = _to_int(v)
        elif pa.types.is_floating(f.type):
            v = _to_float(v)
        elif pa.types.is_boolean(f.type):
            v = None if v is None else bool(v)
        else:
            v = None if v is None else str(v)
        out[f.name] = v
    return out


def parquet_bytes(rows: list[dict], schema: pa.Schema) -> bytes:
    table = pa.Table.from_pylist([clean_row(r, schema) for r in rows], schema=schema)
    buf = io.BytesIO()
    pq.write_table(table, buf, compression="zstd", row_group_size=2000)
    return buf.getvalue()


def card_bytes() -> bytes:
    """The dataset card, with its examples pointing at the configured repo."""
    return CARD.read_text(encoding="utf-8").replace("jeevithg/ctf-writeups", config.HF_REPO).encode()


def read_remote_json(path: str) -> dict | None:
    r = requests.get(f"https://huggingface.co/datasets/{config.HF_REPO}/resolve/main/{path}",
                     headers=build_hf_headers(), timeout=60)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()


def commit(files: dict[str, bytes], message: str) -> str:
    """Add/replace several files in one commit. Returns the commit id."""
    info = HfApi().create_commit(
        repo_id=config.HF_REPO, repo_type="dataset",
        operations=[CommitOperationAdd(path_in_repo=p, path_or_fileobj=b) for p, b in files.items()],
        commit_message=message)
    return info.oid


def merge_stats(stats: dict, data_rows: list[dict], n_dups: int) -> dict:
    """Add one batch's counts to the running totals."""
    stats["writeups"] = stats.get("writeups", 0) + len(data_rows)
    stats["duplicates_collapsed"] = stats.get("duplicates_collapsed", 0) + n_dups
    stats["batches"] = stats.get("batches", 0) + 1
    for key, field, empty in (("by_category", "category", "uncategorized"), ("by_year", "year", "unknown"),
                              ("by_source", "source", "?"), ("by_role", "role", "?")):
        bucket = stats.setdefault(key, {})
        for r in data_rows:
            k = str(r.get(field) or empty)
            bucket[k] = bucket.get(k, 0) + 1
        stats[key] = dict(sorted(bucket.items())) if key == "by_year" else \
            dict(sorted(bucket.items(), key=lambda kv: -kv[1]))
    return stats
