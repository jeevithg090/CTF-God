"""Long-running lane workers. Each lane claims jobs from the shared frontier forever,
so newly discovered URLs/repos are picked up automatically.

  ctftime : 1 thread  (CTFtime asks for 10 s between requests)
  web     : N threads (host-diverse claiming, per-host pacing via robots.txt)
  github  : N threads (search slices + sparse clones)
  archive : N threads (CTFtime write-up pages from Wayback Machine snapshots; no load on CTFtime)
"""
from __future__ import annotations

import logging
import shutil
import signal
import threading
import time
import traceback

from . import config, db
from .http import FetchError, RobotsDenied
from .sources.archive import HandBack

LANES = {
    "ctftime": ["ctftime_events", "ctftime_list", "ctftime_writeup", "ctftime_task"],
    "web": ["url"],
    "github": ["gh_search", "gh_repo"],
    "archive": ["ctftime_writeup"],
}

_stop = threading.Event()
_busy_hosts: set[str] = set()
_busy_lock = threading.Lock()
# GitHub allows ~30 search requests/min per account, so extra search threads only queue on that
# limit. One search slot per process keeps every other GitHub thread cloning repos.
_search_slot = threading.Lock()


def _handler(kind: str):
    if kind.startswith("ctftime"):
        from .sources import ctftime
        return ctftime.handle
    if kind == "url":
        from .sources import web
        return web.handle
    if kind.startswith("gh_"):
        from .sources import github
        return github.handle
    raise ValueError(kind)


def _claim(lane: str):
    kinds = LANES[lane]
    if lane == "archive":
        from .sources import archive
        return archive.claim()
    if lane == "web":
        with _busy_lock:
            excl = set(_busy_hosts)
        job = db.claim("url", exclude_hosts=excl or None)
        if job is not None:
            with _busy_lock:
                _busy_hosts.add(job["host"] or "")
        return job
    if lane == "github":
        if _search_slot.acquire(blocking=False):
            # this thread may search: take the highest-priority job of either kind
            job = db.claim_any(kinds)
            if job is None or job["kind"] != "gh_search":
                _search_slot.release()
            return job
        return db.claim("gh_repo")    # a search is already running: clone instead
    # ctftime: pick the globally highest-priority job across the lane's kinds
    return db.claim_any(kinds)


def _run_thread(lane: str, log: logging.Logger, idle_exit: float | None):
    idle_since = None
    while not _stop.is_set():
        if (config.DATA / f"STOP_{lane}").exists():
            log.info("stop file found; exiting thread")
            return
        free_gb = shutil.disk_usage(config.DATA).free / 1e9
        if free_gb < config.MIN_FREE_GB:
            log.warning("only %.1f GB free (< %.0f GB); pausing lane", free_gb, config.MIN_FREE_GB)
            time.sleep(600)
            continue
        job = _claim(lane)
        if job is None:
            idle_since = idle_since or time.time()
            if idle_exit and time.time() - idle_since > idle_exit:
                return
            time.sleep(5)
            continue
        idle_since = None
        t0 = time.time()
        try:
            if lane == "archive":
                from .sources.archive import handle as handler
            else:
                handler = _handler(job["kind"])
            res = handler(job)
            status = "skipped" if str(res).startswith(("skip", "404", "thin", "no text", "422")) else "done"
            db.finish(job["id"], status, None if status == "done" else str(res))
            log.info("%s %s %s -> %s (%.1fs)", status.upper(), job["kind"], job["key"][:120], res, time.time() - t0)
        except HandBack as e:
            db.release(job["id"], str(e))
            log.info("HANDBACK %s %s: %s", job["kind"], job["key"][:120], e)
        except RobotsDenied:
            db.finish(job["id"], "skipped", "robots.txt disallow")
            log.info("ROBOTS %s %s", job["kind"], job["key"][:120])
        except FetchError as e:
            delay = e.retry_after or (120 * job["attempts"])
            db.retry_later(job["id"], delay, str(e), max_attempts=5)
            log.warning("RETRY %s %s: %s", job["kind"], job["key"][:120], e)
        except Exception as e:  # noqa: BLE001
            db.retry_later(job["id"], 300 * job["attempts"], f"{type(e).__name__}: {e}", max_attempts=3)
            log.warning("ERROR %s %s: %s\n%s", job["kind"], job["key"][:120], e,
                        traceback.format_exc(limit=3))
        finally:
            if lane == "web":
                with _busy_lock:
                    _busy_hosts.discard(job["host"] or "")
            elif job["kind"] == "gh_search":
                _search_slot.release()


def run(lane: str, threads: int = 1, idle_exit: float | None = None) -> None:
    config.LOGS.mkdir(parents=True, exist_ok=True)
    log = logging.getLogger(lane)
    log.setLevel(logging.INFO)
    fh = logging.FileHandler(config.LOGS / f"{lane}.log")
    fh.setFormatter(logging.Formatter("%(asctime)s %(threadName)s %(message)s"))
    log.addHandler(fh)
    n = db.reset_running(LANES[lane])
    log.info("lane %s starting with %d threads (requeued %d orphaned jobs)", lane, threads, n)
    signal.signal(signal.SIGTERM, lambda *_: _stop.set())
    signal.signal(signal.SIGINT, lambda *_: _stop.set())
    ts = [threading.Thread(target=_run_thread, args=(lane, log, idle_exit), name=f"{lane}-{i}", daemon=True)
          for i in range(threads)]
    for t in ts:
        t.start()
    while any(t.is_alive() for t in ts):
        time.sleep(2)
    log.info("lane %s stopped", lane)
