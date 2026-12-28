"""Event resolution: map messy event names and repo slugs to canonical CTFtime events.

Matching is year-scoped, so recurring events (``0CTF 2016`` vs ``0CTF 2017``) are told apart, and a
name with no year is only accepted when the matched series ran in exactly one year.
"""
from __future__ import annotations

import re
import sqlite3
import unicodedata
from collections import defaultdict

from .classify import year_of

# tokens dropped from a name before comparison (keep "ctf" — it is part of real titles)
_NOISE = {"writeup", "writeups", "write", "ups", "wu", "wus", "solution",
          "solutions", "solve", "solves", "solved", "solving", "walkthrough", "walkthroughs",
          "notes", "note", "repo", "repository", "official", "my"}
# tokens that carry no distinguishing signal (used for the "shared significant token" guard)
_GENERIC = {"ctf", "con", "the", "quals", "qual", "qualifier", "qualifiers", "qualification",
            "qualifications", "qualifying", "final", "finals", "round", "rounds", "online",
            "prelim", "prelims", "preliminary", "preliminaries", "pre", "edition", "vol",
            "part", "day", "week", "season", "challenge", "challenges", "competition", "jeopardy",
            "ctfs", "writeup", "writeups", "solution", "solutions"} | _NOISE

_MIN_YEAR, _MAX_YEAR = 1996, 2035


def _ascii_lower(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def norm_event_key(s: str | None) -> tuple[str, int | None]:
    """Normalize a messy event string/slug into (comparable base, extracted year).

    Splits on any non-alphanumeric run, strips date fragments (4-digit years and 1-2 digit
    month/day numbers) and noise words like "writeups", and keeps tokens like "0ctf", "9447"
    or "35c3" intact. Examples:
        "2016-03-12-0ctf"       -> ("0ctf", 2016)
        "2018_picoCTF"          -> ("picoctf", 2018)
        "9447-ctf-2015"         -> ("9447 ctf", 2015)
        "picoctf-2022-writeups" -> ("picoctf", 2022)
    """
    if not s:
        return "", None
    year: int | None = None
    kept: list[str] = []
    for tok in re.split(r"[^a-z0-9]+", _ascii_lower(s)):
        if not tok:
            continue
        if tok.isdigit():
            if len(tok) == 4:
                y = int(tok)
                if _MIN_YEAR <= y <= _MAX_YEAR:
                    year = y          # last standalone year in the string wins
                    continue
            elif len(tok) <= 2:        # month / day fragment of a date -> drop
                continue
        if tok in _NOISE:
            continue
        kept.append(tok)
    return " ".join(kept), year


def _sig_tokens(base: str) -> set[str]:
    return {t for t in base.split() if t and t not in _GENERIC}


class EventResolver:
    """Fuzzy-match arbitrary event strings/slugs to canonical CTFtime events."""

    def __init__(self, rows: list[sqlite3.Row], *, year_floor: int = 90, free_floor: int = 92):
        from rapidfuzz import fuzz
        self._scorer = fuzz.token_set_ratio
        self.year_floor = year_floor          # score bar when the year is known (scoped pool)
        self.free_floor = free_floor          # score bar when matching across all years
        self.events: list[dict] = []
        self.by_year: dict[int, list[int]] = defaultdict(list)
        self._all_bases: list[str] = []
        self._cache: dict[tuple, dict | None] = {}
        for r in rows:
            title = (r["title"] or "").strip()
            if not title:
                continue
            base, _ = norm_event_key(title)
            if not base:
                continue
            start = r["start"] or ""
            yr = None
            if len(start) >= 4 and start[:4].isdigit():
                yr = int(start[:4])
            if yr is None:
                yr = year_of(title)
            idx = len(self.events)
            self.events.append({
                "id": r["id"], "title": title, "year": yr, "base": base,
                "sig": _sig_tokens(base), "weight": r["weight"] if "weight" in r.keys() else 0.0,
            })
            self._all_bases.append(base)
            if yr is not None:
                self.by_year[yr].append(idx)
        # base -> set of distinct years it ran in; used to reject ambiguous yearless matches
        self.base_years: dict[str, set[int]] = defaultdict(set)
        for ev in self.events:
            if ev["year"] is not None:
                self.base_years[ev["base"]].add(ev["year"])

    # -- scoring over a pool of event indices -----------------------------------
    def _best_in_pool(self, qbase: str, qsig: set[str], pool: list[int], floor: int):
        best = None  # (score, overlap, weight, -len(title), -id, event)
        for i in pool:
            ev = self.events[i]
            if qsig and not (qsig & ev["sig"]):   # require a shared distinctive token
                continue
            score = self._scorer(qbase, ev["base"])
            if score < floor:
                continue
            overlap = len(qsig & ev["sig"])
            key = (score, overlap, ev["weight"] or 0.0, -len(ev["title"]), -ev["id"])
            if best is None or key > best[0]:
                best = (key, ev, score)
        if best is None:
            return None
        return {"event_id": best[1]["id"], "event": best[1]["title"],
                "year": best[1]["year"], "score": round(best[2], 1), "base": best[1]["base"]}

    def _resolve_key(self, qbase: str, qsig_frozen: frozenset, year: int | None) -> dict | None:
        qsig = set(qsig_frozen)
        if year is not None:
            # a year is known: match only within that year. Guessing a different-year
            # instance of the same series (e.g. IceCTF 2015 -> IceCTF 2018) would attach a
            # wrong event_id/year, so leave it unresolved instead.
            if year in self.by_year:
                return self._best_in_pool(qbase, qsig, self.by_year[year], self.year_floor)
            return None
        # No year anywhere. A best-effort match across the whole corpus is only safe when the
        # matched series ran in exactly one year: "dctf" matches dCTF 2011/2021/2022/... equally
        # and would be pinned to the oldest, inventing a wrong year. So reject any match whose
        # base occurs in more than one year, and resolve only unambiguous one-off events.
        hit = self._best_in_pool(qbase, qsig, range(len(self.events)), self.free_floor)
        if hit and len(self.base_years.get(hit["base"], ())) > 1:
            return None
        return hit

    def resolve(self, candidates: list[str | None], year_hint: int | None) -> dict | None:
        """Best event match across several candidate strings, memoized per normalized key."""
        best = None
        for cand in candidates:
            base, cy = norm_event_key(cand)
            qsig = frozenset(_sig_tokens(base))
            if not qsig:
                continue  # nothing distinctive (e.g. "ctf", "writeups") -> never match
            yr = cy or year_hint
            key = (base, qsig, yr)
            if key not in self._cache:
                self._cache[key] = self._resolve_key(base, qsig, yr)
            hit = self._cache[key]
            if hit and (best is None or hit["score"] > best["score"]):
                best = hit
        return best
