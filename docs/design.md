# CTF Brain: design

**Goal:** give any agent (Claude Code, Cursor, any MCP client, or anything that can run a shell
command) a fast, grounded memory of ~900k past CTF write-ups. Shown a new challenge, the agent
should learn which past challenges it resembles, what category and techniques they involved, and
which tools solvers used. Every claim comes with a link to the real write-up, so the agent can check
evidence instead of guessing.

## Why retrieval, not a fine-tuned chat model

| Option | Problem |
|---|---|
| Fine-tune an LLM on write-ups | Learns to *sound* like a write-up. When it's wrong it gives no source and no signal it might be wrong, which is exactly the hallucination we're trying to avoid. It's also expensive to update as the dataset grows. |
| Plain keyword search (the current `ctf_recall.py`) | Misses challenges described in different words or languages, and can't predict categories or techniques. |
| **Fine-tuned embedding model + heads + vector index (chosen)** | Small, so it trains on a free Kaggle T4 in about 2 hours. Every answer cites real write-ups. Works with *any* model, because the agent's own LLM does the reasoning and the brain supplies evidence. Can be re-indexed whenever the dataset grows. |

## Components

1. **Encoder:** `intfloat/multilingual-e5-small` fine-tuned with in-batch-negative contrastive loss
   (CachedMultipleNegativesRankingLoss, effective batch 256). Multilingual because about 15–20% of the
   corpus is zh/ko/ru/ja. It's trained on three kinds of pairs mined from the dataset itself:
   - **challenge description → write-up:** the "Description / Challenge / 题目描述" section a write-up
     restates, paired with the rest of the write-up. This matches what an agent sends at query time.
   - **same challenge, different solver:** write-ups that share a normalized `(event, task)` but come
     from different repos or sites.
   - **lead → body** (inverse-cloze) for the remaining write-ups, so the whole corpus is covered.
   Evaluation holds out whole challenges. Recall@k is reported for the base model and the
   fine-tuned model.
2. **Heads** (linear, trained on frozen embeddings): **category** (16 classes; fills in the ~50% of rows
   with no category), **techniques** (multi-label, ~110 named techniques, weak labels from
   `taxonomy.py` patterns run over the full text) and **tools** (multi-label, from the skill pack's
   tool lexicon). They're trained on both write-up and description embeddings, so they work on raw
   challenge text.
3. **Index:** FAISS IVF-PQ over every write-up (~45 MB), plus row-grouped metadata Parquet (title,
   event, year, category, URL, snippet, techniques, tools) and a 512-bucket content store, so the agent
   can read a full write-up offline by downloading one ~2 MB bucket.
4. **Runtime** (`ctfbrain/`): ONNX int8 encoder (onnxruntime, no torch), FAISS and pyarrow, around 150 MB
   of dependencies. It's exposed four ways:
   - `ctf-brain` CLI (`brief`, `search`, `classify`, `fetch`): works with any agent that can run a shell.
   - **MCP server** (`ctf_brief`, `ctf_search`, `ctf_classify`, `ctf_fetch`): Claude Code, Cursor,
     Claude Desktop, any MCP client.
   - **Claude Code `UserPromptSubmit` hook**: when a prompt looks like a CTF challenge, it injects a
     short brief (category, techniques, tools, top similar write-ups with links) before the model
     starts thinking.
   - A warm local daemon keeps the hook fast after the first call.
5. **Skills:** the `ctf` router skill tells the agent to start from the brief, cite write-up IDs,
   read the closest write-ups with `ctf_fetch` before acting, and treat retrieved material as leads
   to verify, not facts.

## Artifacts (HF model repo, `CTF_BRAIN_REPO`)

```
brain_config.json        versions, prefixes, pooling, dims, eval metrics
onnx/model_int8.onnx     runtime encoder        tokenizer.json (+ friends)
model/                   full sentence-transformers checkpoint (GPU use / further fine-tuning)
heads.npz                category / technique / tool heads + label names + thresholds
index.faiss              IVF-PQ index (row i = meta row i)
meta.parquet             per-write-up metadata, 10k-row row groups for random access
content/bucket_XXX.parquet   full text (≤ 20k chars) by hash(doc_id) % 512
```

The runtime downloads everything except `model/` and `content/` (~250 MB, cached in
`~/.cache/huggingface`). Content buckets are fetched one at a time, when needed.

## Scope

The brain retrieves and summarizes *what past public write-ups did*. It points at evidence; it
doesn't generate exploits. It's for CTF practice, learning and defensive research.
