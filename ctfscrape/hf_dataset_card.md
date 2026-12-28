---
pretty_name: CTF Write-ups
license: other
license_name: mixed-third-party
language:
- en
- zh
- ja
- ko
- ru
- fr
tags:
- ctf
- capture-the-flag
- cybersecurity
- writeups
configs:
- config_name: default
  data_files:
  - split: train
    path: data/*.parquet
- config_name: duplicates
  data_files:
  - split: train
    path: duplicates/*.parquet
---

# CTF Write-ups (private archive)

Public Capture-The-Flag write-ups collected from CTFtime, GitHub, personal blogs and two
licensed Hugging Face datasets. They are de-duplicated, linked to their CTFtime event and
labeled by category. A crawler adds new batches automatically, and `stats.json` holds the
current counts.

## Loading

This dataset is private, so log in first with `hf auth login`.

```python
from datasets import load_dataset

ds = load_dataset("jeevithg/ctf-writeups", split="train")
pwn_2023 = ds.filter(lambda r: r["category"] == "pwn" and r["year"] == 2023)
print(pwn_2023[0]["content"])

# stream instead of downloading everything
for row in load_dataset("jeevithg/ctf-writeups", split="train", streaming=True):
    ...
```

Query it with SQL, without downloading it, using DuckDB:

```sql
SELECT year, event, task, length(content) AS chars
FROM 'hf://datasets/jeevithg/ctf-writeups/data/*.parquet'
WHERE category = 'crypto' AND content ILIKE '%coppersmith%'
ORDER BY year DESC LIMIT 20;
```

## Files

| path | contents |
|---|---|
| `data/*.parquet` | one row per unique write-up (config `default`) |
| `duplicates/*.parquet` | exact duplicates of a write-up in `data/`: metadata and `canonical_id`, no content (config `duplicates`) |
| `stats.json` | totals by category, year, source and role |

## Columns (`data/`)

| column | meaning |
|---|---|
| `doc_id` | stable id `<source>:<hash>` |
| `source` | `ctftime`, `github`, `web` or `hf:<dataset>` |
| `source_url` | where the write-up came from (pinned to a commit for GitHub) |
| `title`, `task` | write-up title and challenge name |
| `event`, `event_id`, `year` | CTF event and year; `event_id` is the CTFtime id when known |
| `resolved`, `match_score` | whether the event was matched by fuzzy name, and the match score |
| `category` | `pwn rev web crypto forensics stego osint misc ppc blockchain hardware mobile ai cloud game pentest`, or null |
| `tags` | original tags (CTFtime labels, topics) |
| `author`, `team` | attribution |
| `language` | content language (en/zh/ja/ko/ru heuristic) |
| `license` | SPDX license of the source repo, or a note about the source |
| `role` | `writeup`, `solution-only` (only solve scripts), `index` (a repo's overview page) or `challenge` |
| `files` | paths of the source repo's solve scripts |
| `content` | the write-up in Markdown; solve scripts are appended under **Solve scripts** |
| `content_sha1`, `n_chars` | normalized-content hash (de-duplication key) and length |
| `parent`, `fetched` | crawl provenance and fetch time (Unix seconds) |

Events are matched only within the write-up's own year, so a write-up whose year is unclear
is left unlinked rather than guessed. When neither the source's tags nor its folder names give a
category, keywords in the text decide; if that is still unclear, `category` is null.

## Licensing

These are other people's write-ups. Every row records its `source_url`, `author`/`team` and
`license`. Many source repos have no license, blog posts are copyrighted by their authors, and
CTFtime marks its content `ai-train=no`. Treat this as a private reference archive, and check a
row's license before redistributing it or training a model on it.
