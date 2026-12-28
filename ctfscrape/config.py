"""Central configuration for the CTF write-up crawler."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent   # the checkout: run the crawler from a clone
DATA = Path(os.environ.get("CTF_DATA", ROOT / "data"))
RAW = DATA / "raw"            # gzip cache of every fetched HTTP body
REPOS = DATA / "repos"        # sparse checkouts of GitHub repositories (text files only)
WRITEUPS = DATA / "writeups"  # normalized, browsable tree of markdown write-ups
INDEX = DATA / "index"        # JSONL / Parquet / SQLite-FTS exports
LOGS = Path(os.environ.get("CTF_LOGS", ROOT / "logs"))
SEEDS = ROOT / "seeds"        # curated seed lists
STATE_DB = DATA / "state.db"  # crawl frontier + all extracted records

# Hugging Face dataset that `sync` uploads to. Set CTF_HF_REPO to a repo you can write to.
HF_REPO = os.environ.get("CTF_HF_REPO", "jeevithg/ctf-writeups")

# Lanes pause while the disk has less free space than this.
MIN_FREE_GB = float(os.environ.get("CTF_MIN_FREE_GB", "30"))

USER_AGENT = (
    "ctf-writeup-indexer/0.2 (personal research archive of public CTF write-ups; "
    "honours robots.txt and Crawl-delay)"
)

# Minimum seconds between two requests to the same host (robots.txt Crawl-delay wins if larger).
DEFAULT_HOST_DELAY = 2.0
HOST_DELAY_OVERRIDES = {
    "ctftime.org": 10.0,              # robots.txt: Crawl-delay: 10
    "raw.githubusercontent.com": 0.25,
    "gist.githubusercontent.com": 0.5,
    "api.github.com": 0.8,
    "huggingface.co": 1.0,
    "web.archive.org": 0.4,           # archive lane: ~2.3 req/s across its threads, backs off on 429
}
HTTP_TIMEOUT = 40
MAX_BODY_BYTES = 8 * 1024 * 1024

# GitHub repository extraction
GIT_TEXT_EXTS = {
    ".md", ".markdown", ".mdx", ".txt", ".rst", ".org", ".adoc", ".ipynb", ".html", ".htm",
    ".tex",
}
GIT_CODE_EXTS = {
    ".py", ".sage", ".sh", ".c", ".cpp", ".cc", ".h", ".js", ".ts", ".go", ".rs", ".rb",
    ".php", ".java", ".kt", ".sol", ".pl", ".lua", ".s", ".asm", ".nasm", ".gdb", ".r2",
    ".z3", ".smt2", ".ps1", ".cs", ".swift", ".m", ".hs", ".ml", ".jl", ".nim", ".zig",
    ".yaml", ".yml", ".json", ".toml", ".ini", ".conf", ".cfg", ".dockerfile",
}
GIT_SPECIAL_NAMES = {"dockerfile", "makefile", "readme", "writeup", "solution", "solve"}
GIT_MAX_FILE_BYTES = 512 * 1024
GIT_MAX_FILES_PER_REPO = 20000
GIT_CLONE_TIMEOUT = 900
