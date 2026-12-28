"""Command line for the crawler: ``ctfscrape <command>`` (or ``python -m ctfscrape <command>``)."""
from __future__ import annotations

import argparse
import json

from . import config, db


def cmd_seed(a: argparse.Namespace) -> None:
    if a.what in ("ctftime", "all"):
        from .sources import ctftime
        print("ctftime:", ctftime.seed())
    if a.what in ("github", "all"):
        from .sources import github
        print("github search slices:", github.seed_search())
    if a.what in ("seeds", "all"):
        seed_files()


def cmd_seed_gaps(a: argparse.Namespace) -> None:
    from .sources import ctftime
    print("gap writeups queued:", ctftime.seed_gaps(a.max_id))


def cmd_seed_tasks(a: argparse.Namespace) -> None:
    from .sources import ctftime
    print("tasks queued:", ctftime.seed_tasks())


def cmd_seed_archive(a: argparse.Namespace) -> None:
    from .sources import archive
    print(json.dumps(archive.seed(a.cdx_file), indent=2))


def cmd_import_dataset(a: argparse.Namespace) -> None:
    from .sources import datasets
    if a.name is None:
        datasets.main(["--list"])
    else:
        print(f"{a.name}: imported {datasets.import_dataset(a.name, a.limit)} documents into {config.STATE_DB}")


def cmd_work(a: argparse.Namespace) -> None:
    from .worker import run
    run(a.lane, a.threads)


def cmd_stats(a: argparse.Namespace) -> None:
    print_stats()


def cmd_build(a: argparse.Namespace) -> None:
    con = db.connect()
    has_synced = con.execute("SELECT name FROM sqlite_master WHERE name='synced_docs'").fetchone()
    if has_synced and con.execute("SELECT COUNT(*) FROM synced_docs").fetchone()[0]:
        raise SystemExit(
            "Some write-ups were already synced to Hugging Face, and synced write-ups no longer keep their\n"
            "text locally, so a local build would be incomplete. Load the dataset instead:\n"
            f"  datasets.load_dataset({config.HF_REPO!r}, split='train')")
    from .build import build
    build()


def cmd_search(a: argparse.Namespace) -> None:
    from .query import print_rows, search
    print_rows(search(a.text, category=a.category, event=a.event, year=a.year, source=a.source,
                      role=a.role, limit=a.limit))


def cmd_sync(a: argparse.Namespace) -> None:
    from .sync import BATCH_DOCS, sync_once
    total = 0
    while True:
        n = sync_once(a.batch or BATCH_DOCS)
        total += n
        if n == 0 or a.batch:
            break
    print(f"synced {total} documents")


def cmd_sync_loop(a: argparse.Namespace) -> None:
    from .sync import loop
    loop(a.seconds)


def seed_files() -> None:
    """Load the curated seed lists in seeds/*.json (GitHub repos, URLs)."""
    from .sources import github
    from .sources.routing import route_url
    for p in sorted(config.SEEDS.glob("*.json")):
        data = json.loads(p.read_text())
        repos = [r["repo"] if isinstance(r, dict) else r for r in data.get("github_repos", [])]
        urls = [u["url"] if isinstance(u, dict) else u for u in data.get("urls", [])]
        n = github.seed_repos(repos, found_by=f"seedfile:{p.name}", priority=75)
        for u in urls:
            route_url(u, parent=None, priority=40)
        print(f"{p.name}: {n} repos, {len(urls)} urls")


def print_stats() -> None:
    from .sync import SCHEMA
    con = db.connect()
    con.executescript(SCHEMA)      # the sync tables do not exist until the first sync
    print(f"{'kind':18} {'status':9} {'count':>9}")
    for r in db.stats():
        print(f"{r['kind']:18} {r['status']:9} {r['n']:>9}")
    print()
    for q, label in [("SELECT COUNT(*) FROM ctftime_events", "ctftime events"),
                     ("SELECT COUNT(*) FROM ctftime_writeups", "ctftime writeups (listed)"),
                     ("SELECT COUNT(*) FROM ctftime_writeups WHERE fetched IS NOT NULL", "ctftime writeups (fetched)"),
                     ("SELECT COUNT(*) FROM ctftime_tasks", "ctftime tasks"),
                     ("SELECT COUNT(*) FROM gh_repos", "github repos known"),
                     ("SELECT COUNT(*) FROM gh_repos WHERE cloned IS NOT NULL", "github repos cloned"),
                     ("SELECT COUNT(*) FROM synced_sha", "write-ups on Hugging Face (unique)"),
                     ("SELECT COUNT(*) FROM synced_docs WHERE canonical_id IS NOT NULL", "duplicates collapsed"),
                     ("SELECT COUNT(*) FROM documents WHERE content_md IS NOT NULL", "waiting to sync to Hugging Face")]:
        print(f"{label:30} {con.execute(q).fetchone()[0]:>9}")
    print()
    for r in con.execute("SELECT source, role, COUNT(*) n, SUM(n_chars)/1e6 mchars FROM documents "
                         "GROUP BY source, role ORDER BY n DESC"):
        print(f"  {r['source']:10} {r['role'] or '-':14} {r['n']:>8} docs  {r['mchars'] or 0:8.1f} M chars")


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="ctfscrape", description="Resumable crawler for public CTF write-ups.")
    sub = ap.add_subparsers(dest="command", required=True, metavar="<command>")

    def add(name: str, func, help: str) -> argparse.ArgumentParser:
        p = sub.add_parser(name, help=help, description=help)
        p.set_defaults(func=func)
        return p

    p = add("seed", cmd_seed, "queue the initial jobs (safe to repeat)")
    p.add_argument("what", nargs="?", default="all", choices=("ctftime", "github", "seeds", "all"))
    p = add("seed-gaps", cmd_seed_gaps, "queue CTFtime write-up ids the listing missed")
    p.add_argument("max_id", type=int)
    add("seed-tasks", cmd_seed_tasks, "queue the CTFtime task page of every known task id")
    p = add("seed-archive", cmd_seed_archive, "find Wayback snapshots of queued CTFtime write-ups")
    p.add_argument("cdx_file", nargs="?", help="use a saved CDX listing instead of querying the Wayback Machine")
    p = add("import-dataset", cmd_import_dataset, "import a licensed Hugging Face dataset (no name: list them)")
    p.add_argument("name", nargs="?")
    p.add_argument("--limit", type=int)
    p = add("work", cmd_work, "run one crawl lane until it is stopped")
    p.add_argument("lane", choices=("ctftime", "web", "github", "archive"))
    p.add_argument("threads", nargs="?", type=int, default=1)
    add("stats", cmd_stats, "show queue and dataset counters")
    add("build", cmd_build, "export the crawled write-ups locally (JSONL, Parquet, search index, Markdown)")
    p = add("search", cmd_search, "search the index made by `build`")
    p.add_argument("text", nargs="?", default="", help="FTS5 query")
    for flag in ("--category", "--event", "--source", "--role"):
        p.add_argument(flag)
    p.add_argument("--year", type=int)
    p.add_argument("--limit", type=int, default=25)
    p = add("sync", cmd_sync, "upload new write-ups to Hugging Face, then free them locally")
    p.add_argument("batch", nargs="?", type=int, help="upload a single batch of this size (default: everything)")
    p = add("sync-loop", cmd_sync_loop, "keep syncing: backlog first, then every N seconds")
    p.add_argument("seconds", nargs="?", type=int, default=1800)
    return ap


def main(argv: list[str] | None = None) -> None:
    args = parser().parse_args(argv)
    args.func(args)
