# CTF skill pack

A portable CTF assistant toolkit distilled from **~88,000 public CTF write-ups**. It plugs into
**Claude Code**, **Cursor**, and any agent that reads `AGENTS.md`. For **authorized** CTF
practice, learning, and defensive security research.

It gives an agent three things:
- **Category playbooks** (`skills/ctf-<cat>/SKILL.md`) — for each category (pwn, rev, web, crypto,
  forensics, stego, osint, misc, ppc, cloud, ai, pentest, mobile, hardware, blockchain, game): how
  to triage, the recurring challenge archetypes, the standard toolchain *ranked by how often the
  dataset uses each tool*, and links to real past write-ups.
- **A retrieval tool** (`tools/ctf_recall.py`) — rank all 88k write-ups by relevance to the
  challenge in front of you and get the closest past solves, with links and snippets.
- **A router + setup skill** (`skills/ctf`, `skills/ctf-toolchain`).

## Install

### Claude Code
Copy the skills where Claude Code looks for them:

```bash
# project-local (this repo only)
mkdir -p .claude && cp -r skills .claude/skills && cp -r tools .claude/

# or user-global (every project)
cp -r skills/* ~/.claude/skills/
```
Then in a CTF repo just say what you're working on ("here's a pwn binary and a nc service"); the
`ctf` skill routes to the right playbook. Skills load by their `description`, so you don't invoke
them by name.

### Cursor
```bash
cp -r .cursor /path/to/your/ctf-project/
cp -r tools   /path/to/your/ctf-project/
```
`.cursor/rules/ctf.mdc` loads automatically when relevant. The category playbooks in `skills/`
are plain Markdown — point Cursor at them or `@`-mention one.

### Any other agent
Drop `AGENTS.md`, `skills/`, and `tools/` into the project root.

## The retrieval tool

```bash
pip install huggingface_hub pyarrow
hf auth login
export CTF_HF_REPO=<you>/ctf-writeups   # the default dataset is private: use one you built with ctfscrape

python tools/ctf_recall.py "RSA small exponent three related moduli" --category crypto -k 8
python tools/ctf_recall.py "$(cat chal.c)" --category pwn -k 10
python tools/ctf_recall.py "pyjail blacklist builtins escape" --full
```

First run downloads the dataset's Parquet shards to `~/.cache/ctf-recall` (~200 MB); later runs
are offline. Ranking is BM25-style keyword relevance over title/task/tags/content, with a boost
for matches in the short fields. Set `CTF_HF_REPO` to point at a different dataset.

## How it was built

`ctfskills/mine.py` reads the dataset and, per category, counts tool mentions, collects tags and
events, and picks permissively-licensed representative write-ups. `ctfskills/generate.py` merges
those signals with a curated, reference-level playbook into the `skills/ctf-<cat>/SKILL.md` files.
Re-run both to refresh the pack as the dataset grows.

## Scope & licensing

For authorized CTF competitions, personal practice ranges, coursework, and defensive research.
The playbooks are orientation and pointers, not exploit cookbooks — the depth lives in the linked
write-ups, each under its own license (respect it before reusing text or code). Don't point these
techniques at systems you aren't authorized to test.
