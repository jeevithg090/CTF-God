import json
import random

import kernels
import pytest
from ctf_brain.playbooks import TECH_PLAY as RUNTIME_PLAY

from ctfml import taxonomy, textutil
from ctfml.docsindex import docset_of
from ctfml.fastlabel import Labeler
from ctfml.skillpack_data import TECH_PLAY
from ctfscrape.classify import CATEGORY_ALIASES
from ctfskills.mine import TOOLS


def test_categories_agree_across_packages():
    assert set(taxonomy.CATEGORIES) == set(CATEGORY_ALIASES)
    assert {name.lower() for tools in TOOLS.values() for name in tools} == set(taxonomy.TOOLS)


def test_playbooks_are_in_sync():
    # ctf_brain ships its own copy so it can be installed alone; edit both together
    assert RUNTIME_PLAY == TECH_PLAY


SAMPLES = [
    "RSA with a small exponent, e = 3, take the cube root", "coppersmith on a partial key with sagemath",
    "ret2libc after leaking the canary, then a one_gadget; %n write", "blind sqli with sqlmap and a UNION select",
    "volatility on the memory dump, then binwalk and foremost", "solidity reentrancy, foundry cast send, evm",
    "nothing to see here", "",
]


@pytest.mark.parametrize("pairs", [taxonomy._TECH_PATTERNS, taxonomy.TOOL_PATTERNS], ids=["techniques", "tools"])
def test_fast_labeler_matches_brute_force(pairs):
    fast = Labeler(pairs)
    vocab = sorted({w for s in SAMPLES for w in s.split()}
                   | {b for _, p in pairs for b in p.pattern.replace(r"\b", "").split("|")})
    rng = random.Random(0)
    texts = SAMPLES + [" ".join(rng.choices(vocab, k=30)) for _ in range(400)]
    for t in texts:
        assert fast(t) == sorted(name for name, p in pairs if p.search(t)), t


def test_extract_description_hides_the_flag():
    md = "# Baby XOR\n## Description\nDecrypt this message for me: flag{secret_value}\n\n## Solution\nxor"
    desc = textutil.extract_description(md)
    assert desc.startswith("Decrypt this message") and "secret_value" not in desc
    assert textutil.extract_description("# Only a title") is None


def test_docset_routing():
    assert docset_of("https://developer.mozilla.org/en-US/docs/Web") == "mdn"
    assert docset_of("https://github.com/someone/ctf-writeups/blob/main/a.md") is None


def test_smoke_kernel_overrides_the_training_config(tmp_path, monkeypatch):
    monkeypatch.setenv("KAGGLE_USERNAME", "someone")
    nb = kernels.override_config(json.loads(kernels.TRAIN_NOTEBOOK.read_text(encoding="utf-8")), kernels.SMOKE)
    source = "".join(line for c in nb["cells"] for line in c["source"])
    assert "MAX_ROWS       = 40000," in source and "SKILL_SNAPSHOT_EVERY = 10000," in source
    out = kernels.write_kernel("k", "n.ipynb", nb, gpu=True, build=tmp_path)
    meta = json.loads((out / "kernel-metadata.json").read_text())
    assert meta["id"] == "someone/k" and meta["is_private"] is True
    with pytest.raises(ValueError):
        kernels.override_config(nb, {"NO_SUCH_KEY": 1})
