"""Text helpers shared by training and runtime. Stdlib only."""
from __future__ import annotations

import re
import unicodedata

# Headings under which write-ups restate the challenge prompt. This is what an agent will paste as a
# query, so pairing (description -> rest of write-up) teaches the exact query->document direction.
_DESC_HEADINGS = (
    "description", "challenge", "problem", "prompt", "task", "brief", "statement",
    "题目", "题目描述", "描述", "挑战", "문제", "설명", "описание", "задание", "問題", "説明",
)
_DESC_RE = re.compile(
    r"(?im)^#{1,6}\s*[`*_ ]*(?:%s)\b[^\n]*\n(.+?)(?=\n#{1,6}\s|\Z)" % "|".join(_DESC_HEADINGS),
    re.S,
)
_CODE_FENCE = re.compile(r"```.*?```|~~~.*?~~~", re.S)
_INLINE_CODE = re.compile(r"`[^`]*`")
_URL = re.compile(r"https?://\S+")
_IMG = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_HTML = re.compile(r"<[^>]+>")
_WS = re.compile(r"[ \t]+")
_MULTINL = re.compile(r"\n{3,}")
_FLAGISH = re.compile(r"\b[A-Za-z0-9_]{2,20}\{[^}\n]{1,120}\}")


def normalize(text: str) -> str:
    if not text:
        return ""
    return unicodedata.normalize("NFKC", text).replace("\r\n", "\n").replace("\r", "\n")


def strip_markdown(text: str, *, keep_code: bool = True) -> str:
    """Light cleanup for embedding input. Keeps a little code (tool names, function names carry
    signal) but collapses long blobs so one giant hexdump can't dominate the vector."""
    t = normalize(text)
    t = _IMG.sub(" ", t)
    t = _LINK.sub(r"\1", t)
    if keep_code:
        t = _CODE_FENCE.sub(lambda m: " " + m.group(0)[3:-3][:400] + " ", t)
    else:
        t = _CODE_FENCE.sub(" ", t)
    t = _HTML.sub(" ", t)
    t = _URL.sub(" ", t)
    t = _WS.sub(" ", t)
    t = _MULTINL.sub("\n\n", t)
    return t.strip()


def extract_description(content_md: str) -> str | None:
    """The challenge-prompt section of a write-up, if it has an identifiable one."""
    t = normalize(content_md)
    m = _DESC_RE.search(t)
    if not m:
        return None
    desc = strip_markdown(m.group(1), keep_code=False)
    desc = _FLAGISH.sub(" ", desc)            # don't leak the answer into the "question"
    desc = desc.strip()
    if 12 <= len(desc) <= 1200:
        return desc
    return None


def lead(content_md: str, n: int = 600) -> str:
    """First ~n chars of cleaned body, as a fallback 'query-like' view of a write-up."""
    return strip_markdown(content_md)[:n]


def embed_text(title: str | None, event: str | None, task: str | None, content_md: str,
               max_chars: int = 2000) -> str:
    """Canonical document view fed to the encoder: a short header plus cleaned body."""
    head = " / ".join(x for x in (task or title, event) if x)
    body = strip_markdown(content_md)
    doc = (head + "\n" + body) if head else body
    return doc[:max_chars].strip()


def query_text(challenge: str, *, title: str | None = None, category: str | None = None) -> str:
    """How an agent's challenge description is turned into an encoder query."""
    parts = [x for x in (title, category, strip_markdown(challenge, keep_code=True)) if x]
    return "\n".join(parts)[:1000].strip()


def snippet(content_md: str, n: int = 240) -> str:
    s = strip_markdown(content_md, keep_code=False)
    return (s[:n] + "…") if len(s) > n else s
