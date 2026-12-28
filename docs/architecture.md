# Crawler architecture

Four crawl lanes share one job queue in SQLite (`data/state.db`). A job can add more jobs, so the crawl grows on
its own. An optional fifth process uploads the results.

```mermaid
flowchart TD
    Q[(state.db<br/>queue and new write-ups)]
    CT[ctftime lane<br/>1 thread, 10 s delay] <--> Q
    AR[archive lane<br/>Wayback snapshots] <--> Q
    GH[github lane<br/>search and sparse clones] <--> Q
    WB[web lane<br/>blogs, gists, notebooks] <--> Q
    Q --> BU[build<br/>local export]
    Q --> SY[sync<br/>Hugging Face]
```

| Lane | Work |
|---|---|
| `ctftime` | Events, task pages and write-up pages. Links to an original write-up go to the other lanes |
| `archive` | The same write-up pages from Wayback Machine snapshots, which puts no load on CTFtime |
| `github` | Repository search, then a text-only sparse clone. The clone is deleted after extraction |
| `web` | Main-content extraction from linked pages, up to a fixed link depth |

## Modules

| Module | Role |
|---|---|
| `cli.py` | Commands |
| `worker.py` | Runs a lane: claim a job, handle it, record the result, retry on failure |
| `db.py` | Queue and document store |
| `http.py` | `robots.txt`, per-host pacing, back-off and the CTFtime page cache |
| `sources/` | One adapter per source, and `routing.py`, which sends each URL to a lane |
| `extract.py` | HTML and notebooks to Markdown, content hashes, language guess |
| `classify.py` | Tags, folder names and text to one of 16 categories |
| `events.py` | Matches event names to CTFtime events |
| `records.py` | Record helpers shared by `build` and `sync` |
| `build.py`, `query.py` | Local export and search |
| `sync.py`, `hfstore.py` | Batched upload to Hugging Face |

## Behavior worth knowing

- **Resuming.** Jobs left running by a crash go back to the queue at the next start.
- **Politeness.** `robots.txt` is read once per host. The delay is the larger of `Crawl-delay` and the value in
  `config.py`. Responses with status 429 or 5xx pause that host, using `Retry-After` when present.
- **Event matching.** A known year limits matching to that year. Without a year, a name is accepted only if that
  event ran in exactly one year.
- **Duplicates.** Write-ups whose text is equal after ignoring case and whitespace are stored once. Copies keep
  their metadata and a `canonical_id`.
- **Upload safety.** `sync` deletes local rows only after the commit succeeds. After the first sync, `build` refuses
  to run because the local text is incomplete.
