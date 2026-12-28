# Contributing

## Set up

```bash
git clone https://github.com/jeevithg090/CTF-God.git
cd CTF-God
uv sync --all-extras
uv run pytest
uv run ruff check .
```

The tests need no network, no Hugging Face account and no trained model.

## Good first changes

- **Seed repositories.** Add `{"repo": "owner/name", "kind": "team"}` to `github_repos` in
  `seeds/curated_repos.json`. Only add public repositories of CTF write-ups.
- **Technique patterns.** Edit `ctfml/taxonomy.py`. The training notebook has its own copy because Kaggle cannot
  import this repository, so change both.
- **Category aliases and signals.** Edit `ctfscrape/classify.py` and add a case to `tests/test_crawler.py`.
- **Playbooks.** `ctfskills/pack/skills/` is generated. Edit `ctfskills/generate.py`, then run
  `uv run python -m ctfskills.generate`.
- **Technique steps.** `TECH_PLAY` exists in both `ctfml/skillpack_data.py` and
  `ctfbrain/ctf_brain/playbooks.py`, so that each works alone. A test checks that they match.

## Rules

- Do not commit write-up text, challenge files, crawl data, logs, tokens or live flags.
- Do not lower per-host delays, ignore `robots.txt` or add ways around rate limits.
- Add a test for each bug fix.
- Keep pull requests to one topic, and add a line to `CHANGELOG.md` if users will notice the change.
