# CTF Brain — from dataset to an agent skill

Turn the ~900k-write-up dataset into a **grounded retrieval brain** that any AI agent can use to
solve CTFs faster without hallucinating. Two parts:

1. **Train** (`notebooks/ctf_brain_train.ipynb`) — a Kaggle GPU notebook that fine-tunes a small
   multilingual encoder on the write-ups, trains category / technique / tool heads, builds a FAISS
   index, exports an int8 ONNX encoder, and pushes everything to a private HF model repo.
2. **Serve** (`../ctfbrain/`) — a tiny, torch-free runtime that loads those artifacts and exposes
   them to agents as a **CLI**, an **MCP server**, and a **Claude Code prompt hook**.

Full rationale in [docs/design.md](../docs/design.md). Why retrieval and not a fine-tuned chat model: every
answer cites real write-ups the agent can open and verify, which is what stops hallucination; it's
cheap to train and re-index as the dataset grows; and it works with *any* model, because the agent's
own LLM does the reasoning over the evidence the brain retrieves.

## 1. Train on Kaggle

1. New Kaggle Notebook → **File → Import Notebook** → upload
   `ctfml/notebooks/ctf_brain_train.ipynb`.
2. **Settings:** Accelerator = **GPU T4 x2**, **Internet = On**.
3. **Add-ons → Secrets:** add `HF_TOKEN` = a Hugging Face token with **read** on the dataset and
   **write** on the model repo (created automatically). Set `DATASET_REPO` and `MODEL_REPO` in cell 0 to
   your own repositories: the defaults, `jeevithg/ctf-writeups` and `jeevithg/ctf-brain`, are private.
4. **Run All.** ~1.5–2.5 h. It prints Recall@k (base vs fine-tuned) and an ONNX parity check, then
   pushes artifacts to `MODEL_REPO`.
   - Smoke test first: set `CFG["MAX_ROWS"] = 40000` in cell 0 for a ~15-minute end-to-end dry run.

Artifacts produced: `onnx/model_int8.onnx`, `heads.npz`, `index.faiss`, `meta.parquet`,
`content/bucket_*.parquet`, `brain_config.json`, the full `model/` checkpoint, and **`skills/`** —
a `ctf` router plus one `ctf-<category>/SKILL.md` per category, written from the whole corpus with
real technique rankings, tools ranked by write-up mentions, and links to representative past solves.
`install.sh` drops these into `~/.claude/skills` so Claude Code picks them up.

From the command line instead: `kaggle/store_hf_token.sh` once, then `kaggle/push.sh smoke` or
`kaggle/push.sh full`. These start runs on your own Kaggle account.

## 2. Install the agent runtime

```bash
export CTF_BRAIN_REPO=<you>/ctf-brain   # the MODEL_REPO you trained into
hf auth login
cd ../ctfbrain && ./install.sh  # venv + MCP server + Claude Code hook
```

See [../ctfbrain/README.md](../ctfbrain/README.md). After this, in Claude Code / Cursor:
`ctf_brief` → `ctf_fetch` the closest write-ups → solve, citing doc_ids.

## 3. Keep it fresh

The crawler keeps adding write-ups. Re-run the notebook whenever you want to re-index; the runtime
picks up the new artifacts on its next cache refresh. Technique/tool label space lives in
`ctfml/taxonomy.py` (and an inlined copy in the notebook) — add patterns there to teach new labels.

## Layout

```
ctfml/
  taxonomy.py                    categories, technique patterns, tool lexicon
  textutil.py                    description extraction + cleaning
  fastlabel.py                   fast weak-labeler (literal prefilter)
  docsindex.py                   index of official documentation pages
  skillpack.py, skillpack_data.py   detailed skill pack builder
  notebooks/ctf_brain_train.ipynb   ← the Kaggle training notebook
ctfbrain/
  ctf_brain/{core,cli,mcp_server,hook,daemon,format}.py
  install.sh  pyproject.toml  README.md
```

For authorized CTF practice, learning and defensive research.
