#!/usr/bin/env python3
"""Generate kaggle/build/ctf-skills-build/ctf_skills_build.ipynb: a CPU-only Kaggle notebook that downloads a
CTF Brain run from the Hub, builds the detailed skill pack with ctfml/skillpack.py, and pushes it back
(skills/ plus one snapshot per SNAPSHOT_EVERY write-ups under snapshots/<RUN_ID>/skills_<N>/).

  python kaggle/make_skills_notebook.py [--snapshot-every 150000]
"""
import argparse
import os

from kernels import HERE, code, md, notebook, write_kernel

SRC = HERE.parent / "ctfml"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot-every", type=int, default=150000)
    ap.add_argument("--brain-repo", default=os.environ.get("CTF_BRAIN_REPO", "jeevithg/ctf-brain"))
    a = ap.parse_args()
    modules = {n: (SRC / n).read_text(encoding="utf-8") for n in ("textutil.py", "skillpack_data.py", "skillpack.py")}
    cells = [
        md("""
# CTF Brain: build the detailed skill pack (CPU)

Downloads a finished CTF Brain run (`meta.parquet` + `content/`) from the Hub, mines every indexed
write-up with `ctfml/skillpack.py`, and pushes the pack back to the same repo:
`skills/` (installed by `ctfbrain/install.sh`) and `snapshots/<RUN_ID>/skills_<N>/` every
`SNAPSHOT_EVERY` write-ups (`kaggle/watch_skills.py` copies those to ~/Downloads). No GPU needed.
"""),
        code(f"""
import os, sys, time, glob, json, subprocess, shutil
BRAIN_REPO     = {a.brain_repo!r}
SNAPSHOT_EVERY = {a.snapshot_every}
RUN_ID = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
WORK, BRAIN, OUT = "/kaggle/working", "/tmp/brain", "/tmp/skillpack"
print("run", RUN_ID, "| repo", BRAIN_REPO, "| snapshot every", SNAPSHOT_EVERY, "| cpus", os.cpu_count())

def secret(name):
    try:
        from kaggle_secrets import UserSecretsClient
        v = UserSecretsClient().get_secret(name)
        if v: return v
    except Exception:
        pass
    v = os.environ.get(name)
    if v: return v
    # Runs started with `kaggle kernels push` don't receive UI Secrets: read the token from the
    # attached PRIVATE dataset made by kaggle/store_hf_token.sh (file hf_token.txt).
    if name == "HF_TOKEN":
        for path in sorted(glob.glob("/kaggle/input/**/hf_token.txt", recursive=True)):
            tok = open(path).read().strip()
            if tok: return tok
    return None
HF_TOKEN = secret("HF_TOKEN"); assert HF_TOKEN, "HF_TOKEN required (attach the hf-token dataset)"
os.environ["HF_TOKEN"] = HF_TOKEN
"""),
        code("# the builder, embedded from ctfml/ so this notebook is self-contained\n"
             "os.makedirs('/tmp/ctfml', exist_ok=True)\n"
             + "".join(f"open('/tmp/ctfml/{n}', 'w').write({src!r})\n" for n, src in modules.items())
             + "print(sorted(os.listdir('/tmp/ctfml')))"),
        code("""
from huggingface_hub import snapshot_download, HfApi
t0 = time.time()
snapshot_download(BRAIN_REPO, repo_type="model", local_dir=BRAIN, token=HF_TOKEN,
                  allow_patterns=["meta.parquet", "content/*", "brain_config.json"])
cfg = json.load(open(f"{BRAIN}/brain_config.json"))
print("brain:", cfg.get("n_writeups"), "write-ups, built", cfg.get("built"), "| downloaded in", round(time.time() - t0), "s")
"""),
        code("""
cmd = [sys.executable, "/tmp/ctfml/skillpack.py", "--brain", BRAIN, "--out", OUT,
       "--snapshot-every", str(SNAPSHOT_EVERY), "--workers", str(max(1, os.cpu_count()))]
subprocess.run(cmd, check=True)
n = sum(1 for _ in glob.glob(f"{OUT}/skills/**/*.md", recursive=True))
print("skill pack:", n, "markdown files")
"""),
        code("""
api = HfApi(token=HF_TOKEN)
for d in sorted(glob.glob(f"{OUT}/snapshots/*-writeups")):
    k = int(os.path.basename(d).split("-")[0])
    api.upload_folder(folder_path=d, path_in_repo=f"snapshots/{RUN_ID}/skills_{k:07d}", repo_id=BRAIN_REPO,
                      repo_type="model", commit_message=f"skill pack snapshot at {k:,} write-ups")
    print("pushed snapshot", k)
api.upload_folder(folder_path=f"{OUT}/skills", path_in_repo="skills", repo_id=BRAIN_REPO, repo_type="model",
                  commit_message=f"detailed skill pack ({RUN_ID})")
shutil.make_archive(f"{WORK}/ctf-skillpack", "zip", f"{OUT}/skills")
print("pushed skills/ and wrote", f"{WORK}/ctf-skillpack.zip")
"""),
    ]
    write_kernel("ctf-skills-build", "ctf_skills_build.ipynb", notebook(cells), gpu=False)


if __name__ == "__main__":
    main()
