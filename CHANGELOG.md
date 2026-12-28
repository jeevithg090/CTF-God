# Changelog

## 0.2.0 (unreleased)

First public release.

### Added
- `ctfscrape` command with `--help` for every subcommand, plus `search` and `import-dataset`.
- Tests for the crawler, dataset export, Hugging Face sync, search runtime and labels.
- Continuous integration, contributor docs and an MIT license.
- `CTF_LOGS`, `CTF_HF_REPO` and `CTF_MIN_FREE_GB` settings.

### Changed
- `scripts/start_all.sh` uploads to Hugging Face only with `--sync`. It also runs on Linux.
- One training notebook. The Kaggle smoke and full kernels are generated from it.
- The uploaded dataset card uses the repository in `CTF_HF_REPO`.

### Fixed
- `ctfscrape stats` no longer fails on a database that has never been synced.
- `ctfscrape search --year` returns matches. It compared a number with text, so it never did.

### Removed
- The one-off GitHub archive migration and an unused skill pack helper.
