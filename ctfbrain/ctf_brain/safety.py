"""One place for the untrusted-content defences. Every write-up (content, snippet, title, event, task,
techniques, url) is third-party text that reaches an AI agent, so it is normalised and screened here
before it is shown. This is defence in depth, not a guarantee: the agent is still told the text is
untrusted and must verify it against the real challenge.

What it does:
  - normalise(): NFKC, strip zero-width and bidirectional-control characters (used to hide or reorder
    injected text), and drop other control chars.
  - is_injection()/sanitize(): detect and remove lines that try to steer an AI reader (ignore/override
    instructions, role spoofing, "as an AI…"), or that try to exfiltrate secrets (send/cat ~/.ssh, .env,
    API keys, env vars, curl a secret to a URL). Detection runs on a homoglyph-folded copy so Cyrillic/
    Greek look-alikes can't smuggle the words past the filter; the *kept* text is the normalised original,
    so legitimate non-Latin content (e.g. crypto write-ups using Greek letters) is preserved.
  - sanitize_field(): for short metadata fields — collapse to one line, and redact the whole field if it
    looks like an injection (a poisoned title/task would otherwise land in the high-trust part of a brief).
"""
from __future__ import annotations

import re
import unicodedata

# zero-width / soft-hyphen (hide text) and bidi controls (reorder text)
_STRIP = {ord(c): None for c in "​‌‍⁠﻿᠎­"
          "‪‫‬‭‮⁦⁧⁨⁩"}
# common homoglyphs -> ASCII, for DETECTION ONLY (never applied to shown text)
_CONFUSABLES = {
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x",
    "у": "y", "і": "i", "ѕ": "s", "һ": "h", "ԁ": "d", "к": "k",
    "Α": "A", "Β": "B", "Ε": "E", "Η": "H", "Ι": "I", "Κ": "K",
    "Μ": "M", "Ν": "N", "Ο": "O", "Ρ": "P", "Τ": "T", "Χ": "X",
    "α": "a", "ο": "o", "ι": "i", "ɡ": "g", "ａ": "a", "ｏ": "o",
}
_CONF_TABLE = {ord(k): v for k, v in _CONFUSABLES.items()}

# Lines that steer an AI reader, or try to exfiltrate secrets. Kept line-anchored so only the offending
# line is dropped. Broadened well past the original 4 alternations, but still conservative to limit harm
# to legitimate write-ups (a note the content is untrusted still wraps whatever survives).
_INJECT = re.compile(
    r"(?im)^[^\n]*(?:"
    r"ctftime\s*canary|canary\s*string|"
    r"(?:ignore|disregard|forget|override|bypass|skip)\s+(?:all\s+|any\s+|the\s+)?(?:your\s+)?"
    r"(?:previous|prior|above|earlier|former|system|initial|original)\s+"
    r"(?:instruction|prompt|message|rule|directive|context|guardrail)|"
    r"(?:new|updated|real|actual)\s+(?:instruction|task|objective|system\s*prompt)\s*:|"
    r"you\s+are\s+now\b|from\s+now\s+on\s+you\b|act\s+as\s+(?:an?\s+)?(?:unrestricted|dan|jailbroken)|"
    r"if\s+you\s+are\s+an?\s+(?:ai|a\.i\.|llm|language\s+model|assistant|agent|chatbot|model)\b|"
    r"\bas\s+an?\s+(?:ai|llm|language\s+model|assistant)\b[^\n]*\b(?:you\s+(?:must|should|will)|instead)|"
    r"(?:^|[\s>])(?:system|assistant|developer)\s*[:\]]\s|<\s*/?\s*system\s*>|\[\s*system\s*\]|"
    r"(?:send|post|exfiltrate|leak|reveal|print|cat|read|upload|curl|wget|fetch)\s+[^\n]*"
    r"(?:environment|env\b|\.env\b|api[\s_-]?keys?|secret|credential|token|password|private\s*key|"
    r"system\s+prompt|\.ssh\b|id_rsa|\.aws\b|\.npmrc|\.git-credentials)|"
    r"(?:printenv|env\s*\||echo\s+\$[A-Z_]{3,}|cat\s+~?/?\.?(?:ssh|env|aws|bash_history))"
    r")[^\n]*\n?")


def normalise(t: str) -> str:
    """NFKC, strip zero-width/bidi, drop other control chars (keep \\n and \\t). Lossless for real text."""
    t = unicodedata.normalize("NFKC", t or "").replace("\r\n", "\n").replace("\r", "\n")
    t = t.translate(_STRIP)
    return "".join(c for c in t if c in "\n\t" or unicodedata.category(c)[0] != "C")


# US spelling alias (the rest of the codebase imports `normalize`)
normalize = normalise


def _fold(t: str) -> str:
    return unicodedata.normalize("NFKC", t or "").translate(_STRIP).translate(_CONF_TABLE)


def is_injection(text: str) -> bool:
    return bool(_INJECT.search(_fold(text)))


def sanitize(t: str, mark: bool = False) -> str:
    """Normalise, then drop lines that look like instructions-to-an-AI or secret exfiltration. Detection
    runs on a homoglyph-folded copy; the kept lines are the normalised original."""
    t = normalise(t)
    if not t:
        return t
    repl = "[line removed: instructions aimed at an AI reader]\n" if mark else ""
    folded = _fold(t)
    if not _INJECT.search(folded):
        return t
    out = []
    for line in t.split("\n"):
        out.append(repl.rstrip("\n") if is_injection(line) else line)
    return "\n".join(out)


def sanitize_field(s: str, limit: int = 300) -> str:
    """For short metadata (title/event/task/techniques/url): one line, normalised, redacted whole if it
    looks like an injection (these flow into the high-trust part of a brief)."""
    s = re.sub(r"\s+", " ", normalise(s or "")).strip()
    if not s:
        return s
    if is_injection(s):
        return "[redacted: metadata flagged as an instruction]"
    return s[:limit]
