#!/usr/bin/env python3
"""Copy CTF Brain skill snapshots into ~/Downloads while a Kaggle training run is still going.

The notebook uploads a full skill set to the Hub every SKILL_SNAPSHOT_EVERY indexed write-ups
(snapshots/<RUN_ID>/skills_<N>/). This polls the model repo, downloads each new snapshot to
  ~/Downloads/ctf-brain-skills/<RUN_ID>/<N>-writeups/ctf-*/SKILL.md
and, when the Kaggle run finishes, also the final skill pack (.../<RUN_ID>/final/), then exits.

  python kaggle/watch_skills.py <kaggle-user>/ctf-brain-full
  python kaggle/watch_skills.py <kaggle-user>/ctf-brain-smoke --since 2026-01-31T13:00:00Z

Uses your local Hugging Face login (`hf auth login`) and Kaggle login (`kaggle auth login`).
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone

from huggingface_hub import HfApi, snapshot_download

KAGGLE = os.environ.get("KAGGLE", "kaggle")


def kernel_status(kernel):
    try:
        out = subprocess.run([KAGGLE, "kernels", "status", kernel], capture_output=True, text=True, timeout=60).stdout
    except Exception as e:
        return f"unknown ({type(e).__name__})"
    m = re.search(r"KernelWorkerStatus\.([A-Z_]+)", out)
    return m.group(1) if m else "unknown"


def fetch(repo, prefix, dest):
    """Download repo files under `prefix` and place them (without the prefix) in `dest`."""
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with tempfile.TemporaryDirectory(dir=os.path.dirname(dest)) as tmp:
        snapshot_download(repo, repo_type="model", local_dir=tmp, allow_patterns=[f"{prefix}/*", f"{prefix}/**"])
        src = os.path.join(tmp, prefix)
        if not os.path.isdir(src):
            return 0
        if os.path.exists(dest):
            shutil.rmtree(dest)
        shutil.copytree(src, dest)
    return sum(1 for _, _, fs in os.walk(dest) for f in fs if f == "SKILL.md")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kernel", help="Kaggle kernel id, e.g. <kaggle-user>/ctf-brain-full")
    ap.add_argument("--repo", default=os.environ.get("CTF_BRAIN_REPO", "jeevithg/ctf-brain"))
    ap.add_argument("--dest", default=os.path.expanduser("~/Downloads/ctf-brain-skills"))
    ap.add_argument("--every", type=int, default=90, help="seconds between checks")
    ap.add_argument("--since", help="only runs whose RUN_ID (UTC start time) is at or after this, "
                                    "e.g. 2026-01-31T13:00:00Z (default: 30 minutes ago)")
    a = ap.parse_args()
    since = (datetime.strptime(a.since, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) if a.since
             else datetime.now(timezone.utc) - timedelta(minutes=30))
    os.makedirs(a.dest, exist_ok=True)
    api = HfApi()
    got, runs = set(), set()
    print(f"watching {a.kernel} -> {a.dest} (runs started after {since:%Y-%m-%d %H:%M} UTC)", flush=True)
    while True:
        status = kernel_status(a.kernel)
        try:
            files = api.list_repo_files(a.repo, repo_type="model")
        except Exception as e:
            print("  hub listing failed:", type(e).__name__, flush=True); files = []
        snaps = sorted({m.group(1, 2) for f in files if (m := re.match(r"snapshots/([^/]+)/(skills_\d+)/", f))})
        for run, snap in snaps:
            try:
                started = datetime.strptime(run, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            if started < since or (run, snap) in got:
                continue
            n = int(snap.split("_")[1])
            dest = os.path.join(a.dest, run, f"{n:07d}-writeups")
            k = fetch(a.repo, f"snapshots/{run}/{snap}", dest)
            got.add((run, snap)); runs.add(run)
            print(f"[{time.strftime('%H:%M:%S')}] saved skills at {n:,} write-ups ({k} SKILL.md) -> {dest}", flush=True)
        if status in ("COMPLETE", "ERROR", "CANCEL_ACKNOWLEDGED", "CANCEL_REQUESTED"):
            if status == "COMPLETE":
                run = max(runs) if runs else "latest"
                dest = os.path.join(a.dest, run, "final")
                k = fetch(a.repo, "skills", dest)
                print(f"[{time.strftime('%H:%M:%S')}] run COMPLETE: saved final skills ({k} SKILL.md) -> {dest}", flush=True)
            else:
                print(f"[{time.strftime('%H:%M:%S')}] run ended with status {status}; "
                      f"{len(got)} snapshot(s) saved in {a.dest}", flush=True)
            return 0 if status == "COMPLETE" else 1
        time.sleep(a.every)


if __name__ == "__main__":
    sys.exit(main())
