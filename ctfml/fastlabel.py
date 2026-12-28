"""Fast weak-labeler: a literal prefilter in front of per-pattern regexes.

Most technique/tool patterns require a specific literal word (e.g. "coppersmith", "volatility").
We scan the text once with a single literal-alternation regex to learn which trigger words are
present, then run only the handful of real regexes whose triggers appeared. Patterns with any
literal-less branch (e.g. `%n`, `\\$ne`) are always run, so the prefilter never drops a match.

Validated to produce identical labels to running every pattern (see tests/test_labels.py).
"""
from __future__ import annotations

import re

_LIT = re.compile(r"[a-z0-9]{3,}")


def _split_top(src: str) -> list[str]:
    """Split a regex source on top-level `|` (not inside parens or char classes)."""
    out, depth, cls, buf = [], 0, False, []
    i = 0
    while i < len(src):
        c = src[i]
        if c == "\\" and i + 1 < len(src):
            buf.append(src[i:i + 2]); i += 2; continue
        if cls:
            buf.append(c); cls = c != "]" and cls or (False if c == "]" else cls)
            if c == "]":
                cls = False
            i += 1; continue
        if c == "[":
            cls = True; buf.append(c); i += 1; continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
        if c == "|" and depth == 0:
            out.append("".join(buf)); buf = []
        else:
            buf.append(c)
        i += 1
    out.append("".join(buf))
    return out


def _branch_trigger(branch: str) -> str | None:
    """Longest *mandatory* literal run in a branch, or None if the branch has no reliable literal.
    Only text OUTSIDE any group is mandatory: a group may be optional (`(...)?`) or an inner
    alternation (`house of (force|spirit)`), so its contents can't be required. Drop all groups,
    char classes and metachar escapes first, then take the longest literal from what remains."""
    b = branch
    for _ in range(4):                               # peel nested groups a few levels
        b = re.sub(r"\([^()]*\)", " ", b)
    b = re.sub(r"\[[^\]]*\]", " ", b)                # char classes → gone
    b = re.sub(r"\\[a-zA-Z]", " ", b)                # \b \d \s etc
    b = re.sub(r".\{\d+,?\d*\}", " ", b)             # quantified single char: x{0,10}
    lits = _LIT.findall(b.lower())
    return max(lits, key=len) if lits else None


class Labeler:
    def __init__(self, pairs: list[tuple[str, re.Pattern]], scan: int = 4000):
        self.names = [lab for lab, _ in pairs]
        self.pats = [p for _, p in pairs]
        self.scan = scan
        self.always: list[int] = []
        trig_map: dict[str, set[int]] = {}
        for idx, (_, pat) in enumerate(pairs):
            branches = _split_top(pat.pattern)
            trigs = [_branch_trigger(b) for b in branches]
            if any(t is None for t in trigs):
                self.always.append(idx)                 # a literal-less branch: must always run
            else:
                for t in trigs:
                    trig_map.setdefault(t, set()).add(idx)
        self.items = [(k, sorted(v)) for k, v in trig_map.items()]

    def __call__(self, text: str) -> list[str]:
        p = text[:self.scan]
        pl = p.lower()
        cand = set(self.always)
        for t, idxs in self.items:        # substring membership: a safe over-approximation
            if t in pl:
                cand.update(idxs)
        hits = [self.names[i] for i in cand if self.pats[i].search(p)]
        return sorted(hits)
