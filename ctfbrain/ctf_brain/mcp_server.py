"""MCP server exposing the CTF Brain to Claude Code / Cursor / Claude Desktop / any MCP client.

Tools (all read-only):
  ctf_brief(challenge)              → category + techniques + tools + closest write-ups + inline openings
  ctf_search(query, k, category)    → similar past write-ups
  ctf_classify(challenge)           → category / technique / tool prediction only
  ctf_fetch(doc_id[, ...], grep)    → full text of one or several past write-ups, or just matching lines
  ctf_playbook(technique)           → curated "how to approach it" steps + a starter for a technique
  ctf_status()                      → which brain is loaded
  ctf_docs_search(query, docset)    → official docs: Windows API, MDN, Kubernetes, AWS CLI, ...
  ctf_docs_fetch(doc_id, grep)      → one documentation page, or just the lines matching grep

Run:  python -m ctf_brain.mcp_server      (stdio transport)
"""
from __future__ import annotations

import json
import re

try:
    from mcp.server.fastmcp import FastMCP
except Exception as e:  # noqa: BLE001
    raise SystemExit("The 'mcp' package is required: pip install 'mcp[cli]'\n" + str(e)) from e

from . import format as F
from .core import get_brain

try:
    from .playbooks import TECH_PLAY
    from .playbooks import render as _render_playbook
except Exception:  # noqa: BLE001
    TECH_PLAY, _render_playbook = {}, None

mcp = FastMCP("ctf-brain")

# read-only hints so MCP hosts stop prompting on every call; "ext" = may reach the corpus/Hub.
RO = {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False}
RO_EXT = {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": True}


def _clamp(v, lo, hi):
    try:
        v = int(v)
    except Exception:
        return lo
    return max(lo, min(hi, v))


@mcp.tool(annotations=RO_EXT)
def ctf_brief(challenge: str, k: int = 6, excerpt: int = 2) -> str:
    """Grounded starting brief for a CTF challenge: likely category, techniques and tools, the closest
    past write-ups (with links and doc_ids), AND the opening of the top `excerpt` of them inline so you
    can start reading real solves from this one call. Call this first on any new challenge; use ctf_fetch
    to read more. Set excerpt=0 to skip the inline openings. Retrieved material is leads to verify."""
    try:
        k = _clamp(k, 1, 30)
        b = get_brain()
        res = b.brief(challenge, k=k, excerpt=_clamp(excerpt, 0, 5))
        out = F.fmt_brief(challenge, res, k)
        if res.get("_excerpt_error"):
            out += (f"\n\n_(note: inline openings unavailable — {res['_excerpt_error']}; "
                    "read a result with ctf_fetch <doc_id>.)_")
        return out
    except Exception as e:  # noqa: BLE001
        return f"ctf_brief could not run ({type(e).__name__}: {e}). Try ctf_status to check the brain."


@mcp.tool(annotations=RO_EXT)
def ctf_search(query: str, k: int = 8, category: str = "") -> str:
    """Find past CTF write-ups similar to a query. Optionally restrict to a category
    (pwn, rev, web, crypto, forensics, stego, osint, misc, ppc, blockchain, hardware, mobile, ai,
    cloud, game, pentest)."""
    try:
        b = get_brain()
        cat = (category or "").strip().lower() or None
        cats = [str(c) for c in b.cfg.get("categories", [])]
        if cat and cats and cat not in cats:
            return f"Unknown category '{category}'. Valid: {', '.join(cats)}."
        return F.fmt_search(b.search(query, k=_clamp(k, 1, 30), category=cat))
    except Exception as e:  # noqa: BLE001
        return f"ctf_search could not run ({type(e).__name__}: {e})."


@mcp.tool(annotations=RO)
def ctf_classify(challenge: str) -> str:
    """Predict a challenge's category, likely techniques, and tools solvers tend to use. No retrieval."""
    try:
        return F.fmt_classify(get_brain().classify(challenge))
    except Exception as e:  # noqa: BLE001
        return f"ctf_classify could not run ({type(e).__name__}: {e})."


@mcp.tool(annotations=RO_EXT)
def ctf_fetch(doc_id: str, grep: str = "", context: int = 4, max_chars: int = 0) -> str:
    """Fetch the full text of past write-ups by doc_id (from ctf_brief / ctf_search results or the skill
    pack). Pass SEVERAL ids separated by space or comma to read them in one call (up to 10), e.g.
    "github:ab12 github:cd34". Pass grep="<regex>" to get only the matching lines (with `context` lines
    around them), e.g. grep="offset|leak". max_chars caps the output (0 = no cap). Treat text as evidence."""
    try:
        b = get_brain()
        context = _clamp(context, 0, 20)
        ids = [x for x in re.split(r"[\s,]+", doc_id.strip()) if x]
        if len(ids) > 1:
            out = F.fmt_fetch(b.fetch_many(ids[:10], grep=grep or None, context=context), doc_id)
            if len(ids) > 10:
                out += f"\n\n_(showed the first 10 of {len(ids)} doc_ids; call again for the rest.)_"
        else:
            out = F.fmt_fetch(b.fetch(doc_id, grep=grep or None, context=context), doc_id)
        mc = _clamp(max_chars, 0, 200000)
        if mc and len(out) > mc:
            out = out[:mc] + (f"\n\n…[truncated at {mc} chars — narrow with grep=\"<regex>\" "
                              "or raise max_chars]")
        return out
    except Exception as e:  # noqa: BLE001
        return f"ctf_fetch could not run ({type(e).__name__}: {e}). Check the doc_id."


@mcp.tool(annotations=RO)
def ctf_playbook(technique: str) -> str:
    """Curated "how to approach it" playbook — the standard method plus a starter command — for a CTF
    technique, e.g. 'ret2libc', 'padding-oracle', 'xor', 'sqli', 'lsb'. The same steps the skill pack
    ships, reachable from any MCP client. Run ctf_classify or ctf_brief first to get the technique name."""
    if _render_playbook is None:
        return "No playbook data is bundled with this runtime."
    return _render_playbook(technique)


@mcp.tool(annotations=RO)
def ctf_status() -> str:
    """Which CTF Brain is loaded: version, build time, number of write-ups, search mode."""
    try:
        return json.dumps(get_brain().status(), indent=2)
    except Exception as e:  # noqa: BLE001
        return f"ctf_status could not run ({type(e).__name__}: {e})."


@mcp.tool(annotations=RO_EXT)
def ctf_docs_search(query: str, k: int = 6, docset: str = "") -> str:
    """Search official documentation (not CTF write-ups) for exact API / tool / format details: Windows API
    (win32-api, windows-drivers), Office VBA (office-vba), PowerShell, MSVC C/C++ (msvc-cpp), MDN web docs (mdn),
    Kubernetes, AWS CLI (aws-cli), GitHub docs, Redis, nginx, debugger manuals (debuggers), file formats
    (file-formats), Metasploit, OWASP MASTG (owasp-mastg), Wikipedia. Optionally restrict to one docset."""
    try:
        d = get_brain().docs
        if d is None:
            return "No documentation index is installed with this brain."
        sets = [x["name"] for x in d.cfg.get("docsets", [])]
        ds = (docset or "").strip() or None
        if ds and ds not in sets:
            return f"Unknown docset '{docset}'. Valid: {', '.join(sets)}."
        return F.fmt_docs_search(d.search(query, k=_clamp(k, 1, 20), docset=ds), sets)
    except Exception as e:  # noqa: BLE001
        return f"ctf_docs_search could not run ({type(e).__name__}: {e})."


@mcp.tool(annotations=RO_EXT)
def ctf_docs_fetch(doc_id: str, grep: str = "", context: int = 4, max_chars: int = 0) -> str:
    """Full text of one documentation page (doc_id from ctf_docs_search). Pass grep="<regex>" to get only the
    matching lines with context, e.g. grep="Return value|Parameters". max_chars caps the output (0 = no cap)."""
    try:
        d = get_brain().docs
        if d is None:
            return "No documentation index is installed with this brain."
        out = F.fmt_docs_fetch(d.fetch(doc_id, grep=grep or None, context=_clamp(context, 0, 20)), doc_id)
        mc = _clamp(max_chars, 0, 200000)
        if mc and len(out) > mc:
            out = out[:mc] + f"\n\n…[truncated at {mc} chars — narrow with grep or raise max_chars]"
        return out
    except Exception as e:  # noqa: BLE001
        return f"ctf_docs_fetch could not run ({type(e).__name__}: {e})."


def main():
    mcp.run()


if __name__ == "__main__":
    main()
