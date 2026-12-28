"""Polite HTTP client.

* robots.txt is fetched once per host and obeyed (Disallow + Crawl-delay).
* A per-host minimum interval is enforced across all threads of a process.
* 429 / 5xx responses back off (Retry-After honoured).
* Every successful body is cached gzip'd under data/raw/<host>/, so parsers can be
  re-run offline without touching the network again.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import threading
import time
import urllib.robotparser
from dataclasses import dataclass
from pathlib import Path

import requests

from . import config
from .db import host_of

CACHE_HOSTS = {"ctftime.org"}


class RobotsDenied(Exception):
    pass


class FetchError(Exception):
    def __init__(self, msg: str, status: int | None = None, retry_after: float | None = None):
        super().__init__(msg)
        self.status = status
        self.retry_after = retry_after


@dataclass
class Response:
    url: str
    final_url: str
    status: int
    content_type: str
    body: bytes
    from_cache: bool = False

    @property
    def text(self) -> str:
        enc = "utf-8"
        ct = self.content_type.lower()
        if "charset=" in ct:
            enc = ct.split("charset=")[-1].split(";")[0].strip() or "utf-8"
        try:
            return self.body.decode(enc, errors="replace")
        except LookupError:
            return self.body.decode("utf-8", errors="replace")


_session_local = threading.local()


def session() -> requests.Session:
    s = getattr(_session_local, "s", None)
    if s is None:
        s = requests.Session()
        s.headers.update({"User-Agent": config.USER_AGENT,
                          "Accept": "text/html,application/xhtml+xml,application/json,text/plain,*/*;q=0.8",
                          "Accept-Language": "en;q=0.9,*;q=0.5"})
        _session_local.s = s
    return s


class HostGate:
    """Process-wide per-host pacing + robots cache."""

    def __init__(self):
        self._lock = threading.Lock()
        self._next: dict[str, float] = {}
        self._host_locks: dict[str, threading.Lock] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}
        self._delay: dict[str, float] = {}

    def _hlock(self, host: str) -> threading.Lock:
        with self._lock:
            return self._host_locks.setdefault(host, threading.Lock())

    def robots(self, scheme: str, host: str):
        if host in self._robots:
            return self._robots[host]
        rp = urllib.robotparser.RobotFileParser()
        delay = config.HOST_DELAY_OVERRIDES.get(host, config.DEFAULT_HOST_DELAY)
        try:
            r = session().get(f"{scheme}://{host}/robots.txt", timeout=20)
            if r.status_code == 200 and len(r.content) < 512 * 1024:
                rp.parse(r.text.splitlines())
                cd = rp.crawl_delay(config.USER_AGENT) or rp.crawl_delay("*")
                if cd:
                    delay = max(delay, float(cd))
            else:
                rp = None  # no robots.txt => allow all
        except requests.RequestException:
            rp = None
        self._robots[host] = rp
        self._delay[host] = min(delay, 60.0)
        return rp

    def allowed(self, url: str) -> bool:
        scheme = "https" if url.startswith("https") else "http"
        host = host_of(url)
        rp = self.robots(scheme, host)
        if rp is None:
            return True
        return rp.can_fetch(config.USER_AGENT, url)

    def delay(self, host: str) -> float:
        return self._delay.get(host, config.HOST_DELAY_OVERRIDES.get(host, config.DEFAULT_HOST_DELAY))

    def wait_turn(self, host: str) -> None:
        with self._hlock(host):
            now = time.time()
            nxt = self._next.get(host, 0)
            if nxt > now:
                time.sleep(nxt - now)
            self._next[host] = time.time() + self.delay(host)

    def penalize(self, host: str, seconds: float) -> None:
        with self._lock:
            self._next[host] = max(self._next.get(host, 0), time.time() + seconds)

    def ready_in(self, host: str) -> float:
        return max(0.0, self._next.get(host, 0) - time.time())


GATE = HostGate()


def cache_path(url: str) -> Path:
    h = hashlib.sha1(url.encode()).hexdigest()
    host = host_of(url) or "_"
    return config.RAW / host / h[:2] / f"{h}.json.gz"


def cached(url: str) -> Response | None:
    p = cache_path(url)
    if not p.exists():
        return None
    try:
        with gzip.open(p, "rb") as f:
            meta_len = int(f.readline())
            meta = json.loads(f.read(meta_len))
            body = f.read()
        return Response(url, meta["final_url"], meta["status"], meta["content_type"], body, True)
    except Exception:
        return None


def _store(resp: Response) -> None:
    p = cache_path(resp.url)
    p.parent.mkdir(parents=True, exist_ok=True)
    meta = json.dumps({"url": resp.url, "final_url": resp.final_url, "status": resp.status,
                       "content_type": resp.content_type, "fetched": time.time()}).encode()
    tmp = p.with_suffix(".tmp")
    with gzip.open(tmp, "wb", compresslevel=6) as f:
        f.write(str(len(meta)).encode() + b"\n" + meta + resp.body)
    tmp.replace(p)


def fetch(url: str, *, use_cache: bool = True, check_robots: bool = True,
          headers: dict | None = None, max_bytes: int = config.MAX_BODY_BYTES) -> Response:
    if use_cache:
        c = cached(url)
        if c is not None:
            return c
    host = host_of(url)
    if check_robots and not GATE.allowed(url):
        raise RobotsDenied(url)
    GATE.wait_turn(host)
    try:
        r = session().get(url, timeout=config.HTTP_TIMEOUT, headers=headers or {},
                          stream=True, allow_redirects=True)
        chunks, size = [], 0
        for chunk in r.iter_content(65536):
            chunks.append(chunk)
            size += len(chunk)
            if size > max_bytes:
                break
        body = b"".join(chunks)
    except requests.RequestException as e:
        raise FetchError(f"{type(e).__name__}: {e}") from e
    if r.status_code in (429, 503) or r.status_code >= 500:
        ra = r.headers.get("Retry-After")
        try:
            ra_s = float(ra) if ra else None
        except ValueError:
            ra_s = None
        GATE.penalize(host, ra_s or 60)
        raise FetchError(f"HTTP {r.status_code}", r.status_code, ra_s)
    resp = Response(url, r.url, r.status_code, r.headers.get("Content-Type", ""), body)
    # Only cache hosts that are slow to re-fetch (CTFtime: 10 s Crawl-delay). Everything else
    # is extracted straight into state.db, so caching its raw HTML would just use disk.
    if r.status_code == 200 and host in CACHE_HOSTS:
        _store(resp)
    return resp
