# CTF Brain — grounded CTF retrieval for AI agents

A small, fast "memory" of public CTF write-ups that any agent can query. Given a challenge, it returns
the **likely category, techniques and tools**, plus the **closest past write-ups with links**, so the
agent reasons from real evidence instead of guessing.

It is *retrieval*, not generation: it points at write-ups and predicts labels; your agent's own model
does the solving. Every result carries a `doc_id` and a source URL to check.

## What's in the box

- `ctf_brain/core.py` — the brain: ONNX encoder (no torch; fp32 or int8, whichever the build shipped),
  **hybrid search** (FAISS meaning search + SQLite FTS5 BM25 keyword search, fused with reciprocal-rank
  fusion) and category / technique / tool heads with per-label thresholds. Reads v2 brains (and v1).
  Fusion is **dense-anchored**: the best semantic hit is pinned at rank 1 and keyword search only
  improves the ranks below it, so hybrid never loses to dense alone at the top (tune with
  `fuse_anchor` / `fuse_weights` in `brain_config.json`).
- CLI `ctf-brain` — `brief [--excerpt N]`, `search`, `classify`, `fetch <id…> [--grep]`, `status`,
  `update`, `warm`.
- MCP server (`ctf-brain-mcp`) — `ctf_brief` (returns the openings of the closest write-ups inline,
  so one call is enough to start reading), `ctf_search`, `ctf_classify`, `ctf_fetch` (one **or several**
  doc_ids in a single call, with `max_chars`), `ctf_playbook` (curated how-to steps for a technique,
  for MCP-only clients), `ctf_status`, `ctf_docs_search`, `ctf_docs_fetch`. All tools are annotated
  read-only and clamp their inputs.
- Claude Code hook (`ctf_brain.hook`) — injects a brief when a prompt looks like a CTF challenge, and
  starts the warm daemon in the background on first use so later prompts are instant.
- Warm daemon (`ctf-brain-daemon`) — keeps the hook responses fast.

## Install

You need a trained model. The default one, `jeevithg/ctf-brain`, is private, so train your own with
[`ctfml/`](../ctfml/README.md) and point `CTF_BRAIN_REPO` at it. The
installer saves it for the hook and the MCP server. To install from a folder with no Hub access, use `./install.sh --brain-dir DIR`.

```bash
hf auth login                   # once: access to your model repo (no token goes in any config)
export CTF_BRAIN_REPO=<you>/ctf-brain
cd ctfbrain
./install.sh                    # venv at ~/.ctf-brain, MCP server, prompt hook, skill pack
```

`./install.sh --mcp-only` skips the hook and skills; `--no-skills` skips the skill pack. The MCP server
is registered with `claude mcp add --scope user`; the hook goes in `~/.claude/settings.json` (a backup
is written next to it). For Cursor, add the MCP server `~/.ctf-brain/bin/ctf-brain-mcp` to its config.
First use downloads ~550 MB into `~/.cache/ctf-brain`; the cache re-syncs weekly
(`CTF_BRAIN_REFRESH_DAYS`), or run `ctf-brain update`.

## Use it directly

```bash
ctf-brain brief "We get a server that AES-ECB encrypts our input plus a secret flag." --excerpt 2
ctf-brain search "mersenne twister predict output" --category crypto -k 8
ctf-brain classify "pyjail, builtins removed, need RCE"
ctf-brain fetch ctftime:31997                         # full text of a past write-up
ctf-brain fetch id1 id2 id3 --grep "canary|leak"      # read several at once, only the lines you need
ctf-brain status                                      # which brain is loaded
```

`brief --excerpt N` also prints the opening of the N closest write-ups, so you can start reading real
solves from a single call; `fetch` takes several doc_ids and reads them in one pass (each storage bucket
is opened once).

`--json` on any command gives machine-readable output. Each hit says how it matched
(`meaning`, `keyword`, or `meaning+keyword`).

## The loop it's built for

1. `ctf_brief` on the challenge → category, techniques, tools, closest write-ups.
2. `ctf_fetch` the 2–3 closest write-ups (use `grep` to jump to the relevant part) and read how they
   were solved. The skill pack also bundles the full text of every write-up it cites.
3. Reproduce locally, form one hypothesis, test with the suggested tool, read output, repeat.
4. Cite `doc_id`s; treat retrieved text as leads to verify, never as the answer.

## Rebuild / update

Re-run the training notebook on Kaggle (`kaggle/push.sh full`), then build the skill pack
(`kaggle/push.sh skills`). The runtime picks up the new brain on its next weekly sync or `ctf-brain update`.

## Scope

For authorized CTF practice, learning and defensive research. Each linked write-up keeps its own
license — respect it before reusing text or code.
