#!/usr/bin/env python3
"""Generate kaggle/build/ctf-docs-build/ctf_docs_build.ipynb: a GPU Kaggle notebook that builds the docs reference
index (ctfml/docsindex.py) from the dataset with the brain's own encoder and pushes it to the brain repo
under docs/. Run it after a training run, so the docs vectors match the brain the runtime loads.

  python kaggle/make_docs_notebook.py
"""
import argparse
import os

from kernels import HERE, code, md, notebook, write_kernel

SRC = HERE.parent / "ctfml" / "docsindex.py"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--brain-repo", default=os.environ.get("CTF_BRAIN_REPO", "jeevithg/ctf-brain"))
    ap.add_argument("--dataset-repo", default=os.environ.get("CTF_HF_REPO", "jeevithg/ctf-writeups"))
    a = ap.parse_args()
    module = SRC.read_text(encoding="utf-8")
    cells = [
        md("""
# CTF Brain: build the docs reference index (GPU)

Picks official documentation pages out of the dataset (Windows API, MDN, Kubernetes, AWS CLI, debugger
manuals, file formats, ... — the sources the junk filter keeps out of the write-up brain), embeds them with
the **brain's own fine-tuned encoder** (no training), builds FAISS + FTS5 indexes and pushes them to the
brain repo under `docs/`. The runtime serves them through `ctf_docs_search` / `ctf_docs_fetch`.
Run after a training run: the vectors are tied to that brain build (`encoder_built`).
"""),
        code("""
import os, sys, time, glob, json, subprocess
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "faiss-cpu", "sentence-transformers>=3"], check=True)
BRAIN_REPO = "__BRAIN_REPO__"
DATASET_REPO = "__DATASET_REPO__"
WORK = "/kaggle/working"; OUT = f"{WORK}/docs"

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
""".replace("__BRAIN_REPO__", a.brain_repo).replace("__DATASET_REPO__", a.dataset_repo)),
        code("# the docs-index builder, embedded from ctfml/docsindex.py so this notebook is self-contained\n"
             f"open('/tmp/docsindex.py', 'w').write({module!r})\n"
             "sys.path.insert(0, '/tmp'); import docsindex as D\n"
             "print(len(D.DOCSETS), 'docsets')"),
        code("""
from huggingface_hub import snapshot_download, hf_hub_download, list_repo_files, HfApi
from sentence_transformers import SentenceTransformer
import torch
local = snapshot_download(BRAIN_REPO, repo_type="model", token=HF_TOKEN,
                          allow_patterns=["brain_config.json", "model/*", "model/**"], local_dir="/tmp/brain")
cfg = json.load(open("/tmp/brain/brain_config.json"))
dev = "cuda" if torch.cuda.is_available() else "cpu"
enc_model = SentenceTransformer("/tmp/brain/model", device=dev)
enc_model.max_seq_length = int(cfg.get("max_seq_len", 320))
if dev == "cuda": enc_model.half()
def encode(texts):
    return enc_model.encode(texts, batch_size=256, normalize_embeddings=True, convert_to_numpy=True,
                            show_progress_bar=False).astype("float32")
print("encoder from brain build", cfg["built"], "| n_writeups", cfg.get("n_writeups"), "| device", dev)
"""),
        code("""
import pyarrow.parquet as pq
files = sorted(f for f in list_repo_files(DATASET_REPO, repo_type="dataset", token=HF_TOKEN)
               if f.startswith("data/") and f.endswith(".parquet"))
def shards():
    for k, fn in enumerate(files):
        for attempt in range(4):
            try:
                p = hf_hub_download(DATASET_REPO, fn, repo_type="dataset", token=HF_TOKEN, local_dir="/tmp/shards"); break
            except Exception as e:
                print("retry", fn, e); time.sleep(15 * (attempt + 1))
        else:
            raise RuntimeError(f"could not download {fn}")
        cols = [c for c in ("doc_id", "source_url", "title", "content", "content_sha1") if c in pq.read_schema(p).names]
        yield pq.read_table(p, columns=cols)
        os.remove(p)
        if k % 20 == 0: print(f"  shard {k + 1}/{len(files)}", flush=True)
t0 = time.time()
rows = D.select_rows(shards())
print(f"selected {len(rows):,} documentation pages in {time.time() - t0:.0f}s")
"""),
        code("""
docs_cfg = D.build(rows, OUT, encode, encoder_built=cfg["built"], n_buckets=128, batch=1024)
HfApi(token=HF_TOKEN).upload_folder(folder_path=OUT, path_in_repo="docs", repo_id=BRAIN_REPO, repo_type="model",
                                    commit_message=f"docs reference index ({docs_cfg['n_docs']:,} pages)")
print("pushed docs/ to", BRAIN_REPO)
"""),
    ]
    write_kernel("ctf-docs-build", "ctf_docs_build.ipynb", notebook(cells), gpu=True)


if __name__ == "__main__":
    main()
