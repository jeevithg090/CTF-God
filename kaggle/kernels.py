"""Build the Kaggle kernel folders (notebook + kernel-metadata.json) that push.sh uploads.

  python kaggle/kernels.py smoke|full     # training kernels, from ctfml/notebooks/ctf_brain_train.ipynb

Output goes to kaggle/build/<kernel>/, which is git-ignored. The two CPU/GPU build kernels (skills, docs)
have their own generators, make_skills_notebook.py and make_docs_notebook.py, and share these helpers.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = HERE / "build"
TRAIN_NOTEBOOK = HERE.parent / "ctfml" / "notebooks" / "ctf_brain_train.ipynb"
TOKEN_DATASET = "hf-token-ctfbrain"      # private Kaggle dataset made by store_hf_token.sh

# Config overrides for a quick end-to-end check on a small sample.
SMOKE = {"MAX_ROWS": 40000, "SKILL_SNAPSHOT_EVERY": 10000}


def code(s: str) -> dict:
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": s.strip("\n").splitlines(keepends=True)}


def md(s: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": s.strip("\n").splitlines(keepends=True)}


def notebook(cells: list[dict]) -> dict:
    return {"cells": cells,
            "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                         "language_info": {"name": "python"}},
            "nbformat": 4, "nbformat_minor": 5}


def override_config(nb: dict, values: dict) -> dict:
    """Change `KEY = value` entries in the notebook's CFG cell. Fails if a key is not there."""
    for key, value in values.items():
        pat = re.compile(rf"^(\s*{key}\s*=\s*)[^,]+,")
        hits = 0
        for cell in nb["cells"]:
            for i, line in enumerate(cell["source"]):
                new = pat.sub(lambda m, v=value: f"{m.group(1)}{v!r},", line)
                if new != line:
                    cell["source"][i] = new
                    hits += 1
        if hits != 1:
            raise ValueError(f"expected exactly one CFG entry for {key}, found {hits}")
    return nb


def write_kernel(slug: str, notebook_name: str, nb: dict, *, gpu: bool, build: Path = BUILD) -> Path:
    """Write one kernel folder. KAGGLE_USERNAME names the owner."""
    user = os.environ.get("KAGGLE_USERNAME", "KAGGLE_USERNAME")
    out = build / slug
    out.mkdir(parents=True, exist_ok=True)
    (out / notebook_name).write_text(json.dumps(nb, indent=1, ensure_ascii=False), encoding="utf-8")
    meta = {"id": f"{user}/{slug}", "title": slug, "code_file": notebook_name, "language": "python",
            "kernel_type": "notebook", "is_private": True, "enable_gpu": gpu, "enable_internet": True,
            "enable_tpu": False, "dataset_sources": [f"{user}/{TOKEN_DATASET}"], "competition_sources": [],
            "kernel_sources": [], "model_sources": []}
    (out / "kernel-metadata.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print("wrote", out / notebook_name)
    return out


def main(argv: list[str]) -> None:
    if argv not in (["smoke"], ["full"]):
        raise SystemExit(__doc__)
    nb = json.loads(TRAIN_NOTEBOOK.read_text(encoding="utf-8"))
    if argv == ["smoke"]:
        override_config(nb, SMOKE)
    write_kernel(f"ctf-brain-{argv[0]}", "ctf_brain_train.ipynb", nb, gpu=True)


if __name__ == "__main__":
    main(sys.argv[1:])
