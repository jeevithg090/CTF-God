# CTF God

[![CI](https://github.com/jeevithg090/CTF-God/actions/workflows/ci.yml/badge.svg)](https://github.com/jeevithg090/CTF-God/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)

CTF God collects public Capture-The-Flag write-ups, turns them into a clean dataset, and gives AI agents
a way to search them. Shown a new challenge, an agent gets the likely category, techniques and tools, plus
links to the closest past solves. Every result points at a real write-up you can open and check.

```mermaid
flowchart LR
    S[CTFtime, GitHub,<br/>blogs, Wayback] --> C[ctfscrape<br/>crawl, clean, dedupe]
    C --> D[(Dataset<br/>Parquet)]
    D --> M[ctfml<br/>train encoder, build index]
    D --> K[ctfskills<br/>category playbooks]
    M --> B[ctfbrain<br/>CLI, MCP server, hook]
    K --> A[AI agent]
    B --> A
```

| Component | What it does |
|---|---|
| [`ctfscrape/`](ctfscrape) | Resumable crawler. Follows `robots.txt`, matches write-ups to CTFtime events, removes duplicates, exports or uploads Parquet |
| [`ctfml/`](ctfml) | Technique and tool labels, the training notebook, the documentation index and the detailed skill pack builder |
| [`ctfbrain/`](ctfbrain) | Search runtime without PyTorch: `ctf-brain` command, MCP server and Claude Code hook |
| [`ctfskills/`](ctfskills) | Ready-to-use playbooks for Claude Code, Cursor and any agent that reads `AGENTS.md` |
| [`kaggle/`](kaggle) | Scripts that run the GPU jobs on Kaggle |

## What you can use today

The code and the playbooks in this repository are open. **The hosted dataset and the trained model are
not public**, because they contain other people's write-ups, many without a license that allows
redistribution. So:

| You want to | You need |
|---|---|
| Use the category playbooks | This repository |
| Crawl write-ups and search them locally | This repository |
| Use `ctf-brain` semantic search | A model you train yourself with [`ctfml/`](ctfml/README.md) |

## Quick start

### Add the playbooks to Claude Code

```bash
git clone https://github.com/jeevithg090/CTF-God.git
cd CTF-God
mkdir -p ~/.claude/skills
cp -r ctfskills/pack/skills/* ~/.claude/skills/
```

This replaces any skills of the same name (`ctf`, `ctf-pwn`, ...). For Cursor and other agents, see the
[skill pack README](ctfskills/pack/README.md).

### Crawl and search write-ups locally

Needs [uv](https://docs.astral.sh/uv/) and `git`. Sign in with `gh auth login` or set `GITHUB_TOKEN`: without a
token, GitHub allows only a few API requests per hour.

```bash
uv sync
uv run ctfscrape seed seeds       # queue the 340 curated repositories
uv run ctfscrape work github 4    # crawl; stop any time with Ctrl-C and resume later
uv run ctfscrape stats
uv run ctfscrape build            # write JSONL, Parquet, Markdown and a search index to data/
uv run ctfscrape search "tcache poisoning" --category pwn
```

Crawling follows links, so the queue keeps growing. Lanes pause when free disk space drops below 30 GB
(`CTF_MIN_FREE_GB`).

To run every lane in the background, use `scripts/start_all.sh` and `scripts/stop_all.sh`. To keep the data
in your own Hugging Face dataset instead of on disk, set `CTF_HF_REPO` and add `--sync`:

```bash
export CTF_HF_REPO=<you>/ctf-writeups      # create it first, and keep it private
scripts/start_all.sh --sync
```

Once an upload succeeds, those write-ups are deleted from the local database.

### Search with the trained model

Train the model as described in [`ctfml/README.md`](ctfml/README.md), then:

```bash
export CTF_BRAIN_REPO=<you>/ctf-brain
./ctfbrain/install.sh
ctf-brain brief "The server AES-ECB encrypts our input plus a secret flag."
```

The installer registers an MCP server, adds a prompt hook to `~/.claude/settings.json` (it keeps a backup) and
installs skills. `--mcp-only` skips the last two. See the [runtime README](ctfbrain/README.md).

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `CTF_DATA` | `data/` | Crawl database, page cache and local exports |
| `CTF_LOGS` | `logs/` | Log files |
| `CTF_HF_REPO` | `jeevithg/ctf-writeups` | Dataset repository to upload to and read from |
| `CTF_BRAIN_REPO` | `jeevithg/ctf-brain` | Model repository used by `ctf-brain` |
| `CTF_MIN_FREE_GB` | `30` | Free disk space below which crawling pauses |
| `GITHUB_TOKEN` | from `gh` | GitHub API access |

The two default repositories are private. Set your own.

## Documentation

- [Architecture](docs/architecture.md): how the crawler and its queue work
- [Dataset](docs/dataset.md): size, schema and known limits
- [CTF Brain design](docs/design.md): why retrieval instead of a fine-tuned chat model
- [Roadmap](docs/roadmap.md)
- Background: [what a CTF is](docs/knowledge/01-what-is-a-ctf.md) and
  [categories and techniques](docs/knowledge/02-categories-and-techniques.md)

## Responsible use

- This project is for authorized CTF competitions, practice, learning and defensive research. Do not use the
  techniques on systems you have no permission to test.
- Write-ups belong to their authors. The MIT license covers this repository's code, not the content you
  crawl. Check the `license` field before you redistribute or train on a write-up. CTFtime marks its content
  `ai-train=no`, and the training notebook leaves it out of training.
- Keep the crawler polite. Do not lower the per-host delays or work around `robots.txt`.
- Retrieved write-ups are untrusted text. The runtime removes lines that try to instruct an AI reader, but no
  filter catches everything.

## Contributing

Bug reports, new seed repositories and better technique patterns are welcome. Start with
[CONTRIBUTING.md](CONTRIBUTING.md). Report security problems through [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE)
