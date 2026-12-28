"""GitHub lanes.

gh_search  key=<query>|<created-range>  repository search, auto-splits date ranges until each
                                        slice has <=1000 results (the search API ceiling)
gh_repo    key=<owner/name lowercase>   metadata -> sparse, text-only shallow clone -> extract
                                        every write-up document + its solve scripts

Clones use `--filter=blob:none --no-checkout`, then a sparse checkout of only text/code files
under GIT_MAX_FILE_BYTES, so binaries/attachments are never downloaded.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path, PurePosixPath

import requests

from .. import config, db
from ..classify import category_of, year_of
from ..extract import content_hash, guess_lang, ipynb_to_md, page_to_md, short_id, tidy_md

API = "https://api.github.com"
_token_lock = threading.Lock()
_token: str | None = None
_pace_lock = threading.Lock()
_next_call = {"core": 0.0, "search": 0.0}
PACE = {"core": 0.75, "search": 2.2}


def token() -> str | None:
    global _token
    with _token_lock:
        if _token is None:
            _token = os.environ.get("GITHUB_TOKEN") or ""
            if not _token:
                try:
                    _token = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True,
                                            timeout=20).stdout.strip()
                except Exception:  # noqa: BLE001
                    _token = ""
        return _token or None


def gh_api(path: str, params: dict | None = None, bucket: str = "core") -> requests.Response:
    for attempt in range(8):
        with _pace_lock:
            wait = _next_call[bucket] - time.time()
            _next_call[bucket] = max(time.time(), _next_call[bucket]) + PACE[bucket]
        if wait > 0:
            time.sleep(wait)
        h = {"Accept": "application/vnd.github+json", "User-Agent": config.USER_AGENT,
             "X-GitHub-Api-Version": "2022-11-28"}
        if token():
            h["Authorization"] = f"Bearer {token()}"
        try:
            r = requests.get(API + path, params=params, headers=h, timeout=60)
        except requests.RequestException:
            time.sleep(10 * (attempt + 1))
            continue
        if r.status_code in (403, 429) and ("rate limit" in r.text.lower() or r.headers.get("X-RateLimit-Remaining") == "0"):
            reset = float(r.headers.get("X-RateLimit-Reset", time.time() + 60))
            sleep_for = max(5.0, reset - time.time() + 2) if r.headers.get("X-RateLimit-Remaining") == "0" else 60
            with _pace_lock:
                _next_call[bucket] = time.time() + sleep_for
            continue
        if r.status_code >= 500:
            time.sleep(5 * (attempt + 1))
            continue
        return r
    raise RuntimeError(f"GitHub API kept failing for {path}")


# ------------------------------------------------------------------ search / discovery
DEFAULT_QUERIES = [
    "topic:ctf-writeups", "topic:ctf-writeup", "topic:writeups", "topic:writeup", "topic:ctf-solutions",
    "topic:ctf", "topic:capture-the-flag", "topic:ctf-challenges", "topic:picoctf", "topic:ctf-writeups-2023",
    "topic:hackthebox-writeups", "topic:pwn", "topic:ctf-tasks",
    "ctf writeups in:name,description", "ctf write-ups in:name,description", "ctf writeup in:name,description",
    "ctf solutions in:name,description", "writeups in:name", "writeup in:name", "write-ups in:name",
    "ctf in:name", "ctf-challenges in:name", "ctf challenges solutions in:description",
]


def seed_search(queries: list[str] | None = None) -> int:
    today = dt.date.today().isoformat()
    rows = [("gh_search", f"{q}|2008-01-01..{today}", None, 45, "api.github.com") for q in (queries or DEFAULT_QUERIES)]
    return db.push_many(rows)


def seed_repos(full_names: list[str], found_by: str = "seed", priority: int = 70) -> int:
    rows = [("gh_repo", f.lower(), {"full_name": f, "found_by": found_by}, priority, "github.com")
            for f in full_names if re.match(r"^[\w.-]+/[\w.-]+$", f)]
    return db.push_many(rows)


def _split_range(rng: str) -> list[str] | None:
    a, b = rng.split("..")
    da, db_ = dt.date.fromisoformat(a), dt.date.fromisoformat(b)
    if (db_ - da).days < 1:
        return None
    mid = da + (db_ - da) / 2
    return [f"{da.isoformat()}..{mid.isoformat()}", f"{(mid + dt.timedelta(days=1)).isoformat()}..{db_.isoformat()}"]


def do_search(key: str) -> str:
    q, rng = key.rsplit("|", 1)
    full_q = f"{q} created:{rng}"
    r = gh_api("/search/repositories", {"q": full_q, "per_page": 100, "page": 1, "sort": "updated"}, "search")
    if r.status_code == 422:
        return "422 invalid query"
    r.raise_for_status()
    data = r.json()
    total = data.get("total_count", 0)
    if total > 1000:
        parts = _split_range(rng)
        if parts:
            db.push_many([("gh_search", f"{q}|{p}", None, 45, "api.github.com") for p in parts])
            return f"split total={total}"
    items = list(data.get("items", []))
    page = 1
    while len(items) < min(total, 1000) and page < 10:
        page += 1
        rr = gh_api("/search/repositories", {"q": full_q, "per_page": 100, "page": page, "sort": "updated"}, "search")
        if rr.status_code != 200:
            break
        batch = rr.json().get("items", [])
        if not batch:
            break
        items += batch
    for it in items:
        _save_repo_meta(it, found_by=f"search:{q}")
    db.push_many([("gh_repo", it["full_name"].lower(), {"full_name": it["full_name"], "found_by": f"search:{q}"},
                   _repo_priority(it), "github.com") for it in items])
    return f"ok total={total} got={len(items)}"


def _repo_priority(it: dict) -> int:
    stars = it.get("stargazers_count", 0) or 0
    name = (it.get("full_name", "") + " " + (it.get("description") or "")).lower()
    p = 30 + min(30, stars // 5)
    if re.search(r"write-?ups?|solution", name):
        p += 10
    return p


def _save_repo_meta(it: dict, found_by: str) -> None:
    with db.tx() as con:
        con.execute(
            "INSERT INTO gh_repos(full_name,stars,size_kb,license,description,topics,default_branch,pushed_at,"
            "created_at,fork,archived,found_by,json) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(full_name) DO UPDATE SET "
            "stars=excluded.stars,size_kb=excluded.size_kb,license=excluded.license,description=excluded.description,"
            "topics=excluded.topics,default_branch=excluded.default_branch,pushed_at=excluded.pushed_at",
            (it["full_name"], it.get("stargazers_count"), it.get("size"),
             ((it.get("license") or {}) or {}).get("spdx_id"), it.get("description"),
             json.dumps(it.get("topics") or []), it.get("default_branch"), it.get("pushed_at"), it.get("created_at"),
             int(bool(it.get("fork"))), int(bool(it.get("archived"))), found_by,
             json.dumps({"html_url": it.get("html_url"), "language": it.get("language"),
                         "homepage": it.get("homepage"), "owner": (it.get("owner") or {}).get("login")})))


# ------------------------------------------------------------------ clone + extract
SKIP_DIRS = {".git", "node_modules", "vendor", "venv", ".venv", "__pycache__", "site-packages", "dist-packages",
             ".github", "bower_components", "third_party", "thirdparty", "_site", "public/vendor", ".idea",
             ".vscode", "libc-database", "glibc", "linux", "include", "build", "target"}
SKIP_DOC_NAMES = re.compile(r"^(license|licence|copying|contributing|code_of_conduct|changelog|security|"
                            r"requirements|authors|notice|funding|codeowners|pull_request_template|"
                            r"issue_template|flag|output|out|ciphertext|cipher|enc|key|pubkey|hint)(\..*)?$", re.I)
DOC_HINT = re.compile(r"(readme|write-?up|wu|solution|solve|sol|notes?|exploit|walkthrough|explanation|"
                      r"report|analysis|index|post)", re.I)
SOLVE_HINT = re.compile(r"(solve|solver|sol|exploit|exp|pwn|attack|crack|decrypt|keygen|get_?flag|payload|xpl)", re.I)
GENERIC_DOC = re.compile(r"^(readme|write-?up|writeups?|wu|solution|solutions|solve|notes?|index|main|post|"
                         r"walkthrough|explanation|en|ko|zh|ja|cn|jp)$", re.I)


def _select_files(entries: list[tuple[str, int]]) -> list[str]:
    keep = []
    for path, size in entries:
        if size > config.GIT_MAX_FILE_BYTES or size == 0:
            continue
        pp = PurePosixPath(path)
        if any(part.lower() in SKIP_DIRS for part in pp.parts[:-1]):
            continue
        ext = pp.suffix.lower()
        name = pp.name.lower()
        if ext in config.GIT_TEXT_EXTS or ext in config.GIT_CODE_EXTS or pp.stem.lower() in config.GIT_SPECIAL_NAMES \
                or name in config.GIT_SPECIAL_NAMES:
            if name.endswith((".min.js", ".min.css", "package-lock.json", "yarn.lock")):
                continue
            keep.append(path)
        if len(keep) >= config.GIT_MAX_FILES_PER_REPO:
            break
    return keep


def _sparse_escape(p: str) -> str:
    p = re.sub(r"([\\*?\[\]!#])", r"\\\1", p)
    if p.endswith(" "):
        p = p[:-1] + "\\ "
    return "/" + p


def _git(args: list[str], cwd: Path | None = None, timeout: int = config.GIT_CLONE_TIMEOUT, input_: str | None = None):
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1", "GIT_ASKPASS": "true"}
    return subprocess.run(["git", "-c", "core.quotepath=false", "-c", "advice.detachedHead=false", *args],
                          cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout, input=input_)


def _rm(dest: Path) -> None:
    """Delete a checkout. shutil.rmtree silently gives up on paths past macOS PATH_MAX (e.g. a
    'folder flood' challenge nested 1000 levels deep) or read-only dirs; rm -rf walks those fine."""
    shutil.rmtree(dest, ignore_errors=True)
    if dest.exists():
        subprocess.run(["chmod", "-R", "u+rwx", str(dest)], capture_output=True)
        subprocess.run(["rm", "-rf", str(dest)], capture_output=True)


MAX_PATH_CHARS, MAX_PATH_DEPTH = 400, 40   # deeper paths are challenge artefacts, never write-ups


def repo_dir(full_name: str) -> Path:
    return config.REPOS / full_name.replace("/", "__")


def do_repo(job) -> str:
    payload = json.loads(job["payload"] or "{}")
    full = payload.get("full_name") or job["key"]
    con = db.connect()
    meta = con.execute("SELECT * FROM gh_repos WHERE lower(full_name)=lower(?)", (full,)).fetchone()
    if meta is None:
        r = gh_api(f"/repos/{full}")
        if r.status_code in (404, 451, 403):
            return f"skip api {r.status_code}"
        r.raise_for_status()
        it = r.json()
        _save_repo_meta(it, found_by=payload.get("found_by", "link"))
        full = it["full_name"]
        meta = con.execute("SELECT * FROM gh_repos WHERE full_name=?", (full,)).fetchone()
    else:
        full = meta["full_name"]
    dest = repo_dir(full)
    if dest.exists():
        _rm(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    p = _git(["clone", "--quiet", "--depth", "1", "--filter=blob:none", "--no-checkout",
              f"https://github.com/{full}.git", str(dest)])
    if p.returncode != 0:
        _rm(dest)
        err = (p.stderr or "").strip()[-300:]
        if "not found" in err.lower() or "could not read" in err.lower() or "terminal prompts disabled" in err.lower():
            return "skip clone: gone/private"
        raise RuntimeError(f"clone failed: {err}")
    sha = _git(["rev-parse", "HEAD"], cwd=dest, timeout=60).stdout.strip()
    entries = _tree_entries(full, sha, dest)
    files = [f for f in _select_files(entries) if len(f) <= MAX_PATH_CHARS and f.count("/") <= MAX_PATH_DEPTH]
    if not files:
        _rm(dest)
        _mark_repo(full, sha, 0)
        return "no text files"
    _git(["sparse-checkout", "init", "--no-cone"], cwd=dest, timeout=60)
    sp = _git(["sparse-checkout", "set", "--no-cone", "--stdin"], cwd=dest, timeout=300,
              input_="\n".join(_sparse_escape(f) for f in files) + "\n")
    co = _git(["checkout", "--quiet", "HEAD"], cwd=dest)
    shutil.rmtree(dest / ".git", ignore_errors=True)
    if co.returncode != 0 and not any(dest.iterdir()):
        raise RuntimeError(f"checkout failed: {(co.stderr or sp.stderr or '')[-300:]}")
    for f in dest.rglob("*"):
        try:
            if f.is_file() and f.stat().st_size > config.GIT_MAX_FILE_BYTES:
                f.unlink()
        except OSError:
            continue
    try:
        n = extract_repo(full, dest, sha, meta, hint_path=payload.get("hint_path") or "", parent=payload.get("parent"))
    finally:
        # The write-ups (and small solve scripts) are now in state.db, and source_url pins the
        # commit, so the checkout is never kept: it would only duplicate content GitHub already hosts.
        _rm(dest)
    _mark_repo(full, sha, n)
    return f"ok docs={n} files={len(files)}"


def _tree_entries(full: str, sha: str, dest: Path) -> list[tuple[str, int]]:
    """(path, size) for every blob. Sizes come from the trees API because `git ls-tree -l`
    would lazily download every blob of a blob-less clone."""
    try:
        r = gh_api(f"/repos/{full}/git/trees/{sha}", {"recursive": "1"})
        if r.status_code == 200:
            data = r.json()
            if not data.get("truncated"):
                return [(t["path"], int(t.get("size") or 0)) for t in data.get("tree", [])
                        if t.get("type") == "blob"]
    except Exception:  # noqa: BLE001
        pass
    # huge trees: names only (size unknown -> 1), oversized files are pruned after checkout
    ls = _git(["ls-tree", "-r", "-z", "--name-only", "HEAD"], cwd=dest, timeout=300)
    return [(p, 1) for p in ls.stdout.split("\0") if p]


def _mark_repo(full: str, sha: str, n: int) -> None:
    with db.tx() as con:
        con.execute("UPDATE gh_repos SET commit_sha=?, cloned=?, n_docs=? WHERE full_name=?", (sha, time.time(), n, full))


def _read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def path_context(full: str, rel: PurePosixPath) -> dict:
    """Infer year / category / event / task from repo name + directory layout."""
    repo_name = full.split("/")[1]
    dirs = list(rel.parts[:-1])
    stem = rel.stem
    task = dirs[-1] if (GENERIC_DOC.match(stem) and dirs) else stem
    cat_idx = None
    category = None
    for i in range(len(dirs) - 1, -1, -1):
        c = category_of(dirs[i])
        if c:
            category, cat_idx = c, i
            break
    if category is None:
        category = category_of(stem)
    event = None
    above = dirs[:cat_idx] if cat_idx is not None else dirs[:-1] if task == (dirs[-1] if dirs else None) else dirs
    for d in reversed(above):
        if not re.fullmatch(r"(19|20)\d\d", d) and not category_of(d) and d.lower() not in {"writeups", "ctf", "ctfs", "challenges", "src", "docs"}:
            event = d
            break
    if event is None and re.search(r"ctf|con|quals|hack", repo_name, re.I) and not re.fullmatch(
            r"(ctf-?)?write-?ups?|ctfs?|writeups?-?\w*", repo_name, re.I):
        event = repo_name
    year = year_of(*(dirs[::-1] + [repo_name]))
    return {"task": task if task else None, "category": category, "event_guess": event, "year": year}


def extract_repo(full: str, root: Path, sha: str, meta, hint_path: str = "", parent: str | None = None) -> int:
    license_ = (meta["license"] if meta is not None else None) or "NOASSERTION"
    all_files = [p for p in root.rglob("*") if p.is_file()]
    by_dir: dict[Path, list[Path]] = {}
    for p in all_files:
        by_dir.setdefault(p.parent, []).append(p)
    docs = []
    for p in all_files:
        rel = PurePosixPath(p.relative_to(root).as_posix())
        name, ext = p.name, p.suffix.lower()
        if ext not in config.GIT_TEXT_EXTS or SKIP_DOC_NAMES.match(name):
            continue
        if ext in (".txt", ".html", ".htm", ".tex") and not DOC_HINT.search(p.stem):
            continue
        docs.append((p, rel))
    n = 0
    dirs_with_docs = {p.parent for p, _ in docs}
    n_docs_total = len(docs)
    for p, rel in docs:
        raw = _read(p)
        ext = p.suffix.lower()
        if ext == ".ipynb":
            md = ipynb_to_md(raw)
        elif ext in (".html", ".htm"):
            md = page_to_md(raw)[0]
        else:
            md = tidy_md(raw)
        if len(md) < 150:
            continue
        ctx = path_context(full, rel)
        is_root_readme = len(rel.parts) == 1 and GENERIC_DOC.match(rel.stem)
        role = "index" if (is_root_readme and n_docs_total > 3) else "writeup"
        sol = _solution_files(root, p.parent, by_dir)
        doc_parent = parent if (parent and hint_path and str(rel).startswith(hint_path.strip("/"))) else None
        db.upsert_document({
            "doc_id": f"github:{short_id(full.lower(), str(rel))}", "source": "github",
            "source_url": f"https://github.com/{full}/blob/{sha}/{rel}", "parent": doc_parent or f"github:{full}",
            "title": _title_of(md) or ctx["task"], "event": ctx["event_guess"], "year": ctx["year"],
            "category": ctx["category"], "task": ctx["task"], "author": full.split("/")[0],
            "language": guess_lang(md), "license": license_, "role": role, "content_md": md,
            "content_sha1": content_hash(md), "n_chars": len(md),
            "files": [s["path"] for s in sol] or None,
            "extra": {"repo": full, "path": str(rel), "commit": sha, "event_guess": ctx["event_guess"],
                      "solution_code": sol or None, "linked_from": parent if doc_parent else None},
        })
        n += 1
    # directories that only contain solve scripts (no prose) are still valuable
    for d, files in by_dir.items():
        if d in dirs_with_docs:
            continue
        solvers = [f for f in files if f.suffix.lower() in (".py", ".sage", ".c", ".js", ".sh", ".rs", ".go", ".sol")
                   and SOLVE_HINT.search(f.stem)]
        if not solvers:
            continue
        parts = []
        for f in solvers[:4]:
            code = _read(f)[:60000]
            parts.append(f"### {f.name}\n\n```{f.suffix.lstrip('.')}\n{code}\n```")
        md = tidy_md("\n\n".join(parts))
        if len(md) < 200:
            continue
        rel = PurePosixPath(solvers[0].relative_to(root).as_posix())
        ctx = path_context(full, PurePosixPath(*rel.parts[:-1], "README.md") if len(rel.parts) > 1 else rel)
        db.upsert_document({
            "doc_id": f"github:{short_id(full.lower(), str(rel))}", "source": "github",
            "source_url": f"https://github.com/{full}/tree/{sha}/{rel.parent}", "parent": f"github:{full}",
            "title": ctx["task"], "event": ctx["event_guess"], "year": ctx["year"], "category": ctx["category"],
            "task": ctx["task"], "author": full.split("/")[0], "language": "code", "license": license_,
            "role": "solution-only", "content_md": md, "content_sha1": content_hash(md), "n_chars": len(md),
            "files": [str(PurePosixPath(f.relative_to(root).as_posix())) for f in solvers],
            "extra": {"repo": full, "path": str(rel.parent), "commit": sha, "event_guess": ctx["event_guess"]},
        })
        n += 1
    return n


def _solution_files(root: Path, d: Path, by_dir: dict) -> list[dict]:
    out = []
    cands = list(by_dir.get(d, []))
    for sub, files in by_dir.items():
        if sub.parent == d:
            cands += files
    for f in cands:
        if f.suffix.lower() in config.GIT_CODE_EXTS and f.suffix.lower() not in (".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf"):
            if f.stat().st_size <= 64 * 1024 and len(out) < 8:
                out.append({"path": str(PurePosixPath(f.relative_to(root).as_posix())), "code": _read(f)})
    return out


def _title_of(md: str) -> str | None:
    m = re.search(r"^#{1,3}\s+(.+)$", md, re.M)
    return m.group(1).strip()[:200] if m else None


def handle(job) -> str:
    if job["kind"] == "gh_search":
        return do_search(job["key"])
    return do_repo(job)
