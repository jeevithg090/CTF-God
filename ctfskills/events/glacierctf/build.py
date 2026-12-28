#!/usr/bin/env python3
"""Build the `glacierctf` Claude Code skill from glacier_data.py.

  python ctfskills/events/glacierctf/build.py [--out ~/.claude/skills/glacierctf]

Writes catalog.md, authors.md, themes.md, data/challenges.json and copies SKILL.md + scripts/.
The skill folder is deliberately NOT named ctf-* : ctfbrain/install.sh moves every ctf* skill to a
backup folder when it reinstalls the pack, and this one should survive that.
"""
import argparse
import collections
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from glacier_data import EVENTS, C, link  # noqa: E402

# Hand-written author signatures (from reading every challenge each author shipped).
SIGNATURES = {
    "PaideiaDilemma": "pwn in unusual runtimes: Wasm (wasmtime CVE, JIT patching), Zig (std.Io buffer aliasing, 'Writergate'), modern C++ ownership (Hyprland-style lambdas/shared_ptr). Ships a 'warmup' twin. Likely 2026: Zig 0.15+ I/O or Wasm again.",
    "ecomaikgolf": "Tooling-as-oracle misc + kernel: Typst (3 challenges), C++ compiler timeout oracle, git forensics, kernel module maze, arm64 one-bitflip kernel pwn (Project Zero technique). Hides tricks in shell scripts (Cyrillic homoglyph). Posts writeups on ecomaikgolf.com.",
    "huksys": "Linux internals: procfs exfil, /proc/self/mem writes, IPTC->env->LD_PRELOAD, SQLite-file-driven heap, NES ROM rev. Long, careful official writeups.",
    "hweissi": "Linux tool quirks and jails: less/lesspipe filters, tar symlink desync, pyjail, float money bugs, SWEB kernel bitflips, custom arch. Often 'X' then 'X Revenge'.",
    "n4nika": "Classic glibc pwn done right (2023): one-byte FILE/stdin overwrite, C++ heap double free under glibc 2.38, short-hash heap confusion.",
    "J4X": "All the Solidity (2023-24): reentrancy, delegatecall slot collision, ecrecover->0, oracle+flashloan, multicall msg.value reuse, unsegregated funds. Also 2022 classical crypto/stego.",
    "fanosta": "Symmetric cryptanalysis of 'improved' primitives: linear key schedule MITM, reordered AES rounds, cube attack on low-degree XOR of round-reduced ciphers (Rust services).",
    "mcsch": "Block-cipher mode misuse: Ascon encrypt-and-MAC keystream oracle, AES variants, compression oracle + GCM nonce reuse. Blog: mcsch.dev.",
    "LosFuzzys": "Team-account crypto: RSA with a twist each year (small multi-primes, partial PEM, Sophie-Germain chain, e = small + k*phi from a 2025 eprint), LCG, CSIDH, Shamir-split binary, intro challenges.",
    "XSSKevin": "PHP web: float/negative money (2023), SPX profiler key leak + call-count oracle, username path traversal to file write. Instanced via nc.",
    "sc0peMa3str0": "PHP web: blind/timing SQLi on reset forms, connection-abort race in shop logic. Writeups on saiger.dev.",
    "h4ckd0tm3": "Flask + admin bot client-side: Excel-formula TOCTOU into Jinja xmlattr CVE, content-type sniffing XSS + __Host- cookie prefix bypass.",
    "LetsFailNoob": "Android ContentProvider path traversal (IcySlide, 0 solves -> IcySlide2 with hints), tar upload traversal + SUID tar. Likely IcySlide 3.",
    "Mucki": "PDF object forensics (findme, findme v2) - likely findme v3.",
    "riggle": "Game-mechanics rev (FFXIV raid sim, then 'Extreme' with only the server binary) and crackmes.",
    "xer0": "Windows/Rust 'decrypt the file' rev (Ramo, C2).",
    "xyhlon": "Odd-runtime code exec (Fortran f2py) and docker-build-cached RNG seed + missing auth.",
    "mole99": "Hardware/Verilog key lock solvable with formal tools (SymbiYosys cover).",
    "chr0x6eos": "Cross-category: C UAF that feeds a Flask SSTI.",
    "prod1101": "OSINT with code: spherical trilateration + Google reviews.",
    "ansa": "Protocol misc: images over DNS (TCP).",
    "MHZ": "PRNG: LFSR state recovery from game outcomes over GF(2).",
    "GEBIRGE": ".NET lambda/expression evaluation RCE + blocklist bypass by loading an assembly (2022).",
}


def md_escape(s):
    return (s or "").replace("|", "\\|")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.expanduser("~/.claude/skills/glacierctf"))
    a = ap.parse_args()
    out = a.out
    os.makedirs(os.path.join(out, "data"), exist_ok=True)

    rows = [dict(e, url=link(e)) for e in C]
    json.dump(rows, open(os.path.join(out, "data", "challenges.json"), "w"), indent=1, ensure_ascii=False)

    # ---------------- catalog.md
    L = ["# GlacierCTF challenge catalog 2022-2025", "",
         f"{len(rows)} challenges. One line per challenge: the idea that cracks it. Links go to the official",
         "LosFuzzys repo at a pinned commit (full write-up + solve script), else to a mirror/community write-up.",
         "Solves are given where known. Summaries are ours; read the linked source before acting.", ""]
    by_y = collections.defaultdict(list)
    for r in rows:
        by_y[r["y"]].append(r)
    for y in sorted(by_y):
        ev = EVENTS[y]
        cc = collections.Counter(r["cat"] for r in by_y[y])
        L += [f"## {y}", "",
              f"- dates: {ev['dates']} | duration: {ev['duration']} | flag: `{ev['flag']}`" + (f" | {ev['ctftime']}" if ev['ctftime'] else ""),
              "- categories: " + ", ".join(f"{k} {v}" for k, v in sorted(cc.items())) + f" (total {len(by_y[y])})"]
        if ev.get("top"):
            L.append(f"- top teams: {ev['top']}")
        L += ["", "| cat | challenge | author | solves | tags | key idea |", "|---|---|---|---|---|---|"]
        for r in sorted(by_y[y], key=lambda r: (r["cat"], r["name"].lower())):
            name = f"[{md_escape(r['name'])}]({r['url']})" if r["url"] else md_escape(r["name"])
            L.append(f"| {r['cat']} | {name} | {md_escape(r['author'] or '?')} | {r['solves'] if r['solves'] is not None else ''} | "
                     f"{', '.join(r['tags'])} | {md_escape(r['key'])} |")
        L.append("")
    open(os.path.join(out, "catalog.md"), "w").write("\n".join(L))

    # ---------------- authors.md
    by_a = collections.defaultdict(list)
    for r in rows:
        for au in (r["author"] or "unknown").replace(" & ", ", ").split(","):
            au = au.strip()
            by_a[{"xsskevin": "XSSKevin"}.get(au.lower(), au)].append(r)
    L = ["# GlacierCTF authors and their signatures", "",
         "Same people write most challenges every year. When a 2026 challenge names an author, read their",
         "past challenges first: the theme and even the bug class repeat.", "",
         "| author | years | # | signature |", "|---|---|---|---|"]
    for au, rs in sorted(by_a.items(), key=lambda kv: (-len(kv[1]), kv[0].lower())):
        if au in ("unknown",):
            continue
        ys = sorted({r["y"] for r in rs})
        L.append(f"| **{au}** | {', '.join(map(str, ys))} | {len(rs)} | {md_escape(SIGNATURES.get(au, ''))} |")
    L += ["", "## Per author", ""]
    for au, rs in sorted(by_a.items(), key=lambda kv: (-len(kv[1]), kv[0].lower())):
        L.append(f"### {au}")
        for r in sorted(rs, key=lambda r: (r["y"], r["cat"])):
            nm = f"[{r['name']}]({r['url']})" if r["url"] else r["name"]
            L.append(f"- {r['y']} {r['cat']} {nm} - {r['key']}")
        L.append("")
    open(os.path.join(out, "authors.md"), "w").write("\n".join(L))

    # ---------------- themes.md (tag index)
    by_t = collections.defaultdict(list)
    for r in rows:
        for t in r["tags"]:
            by_t[t].append(r)
    L = ["# GlacierCTF tag index", "", "Every tag used in the catalog, with the challenges that carry it (most frequent first).", ""]
    for t, rs in sorted(by_t.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        L.append(f"- **{t}** ({len(rs)}): " + "; ".join(f"{r['y']} {r['name']}" for r in sorted(rs, key=lambda r: r["y"])))
    open(os.path.join(out, "themes.md"), "w").write("\n".join(L) + "\n")

    # ---------------- static files
    for fn in ("SKILL.md",):
        shutil.copy(os.path.join(HERE, fn), os.path.join(out, fn))
    sd = os.path.join(out, "scripts")
    os.makedirs(sd, exist_ok=True)
    for fn in os.listdir(os.path.join(HERE, "scripts")):
        shutil.copy(os.path.join(HERE, "scripts", fn), os.path.join(sd, fn))
        os.chmod(os.path.join(sd, fn), 0o755)
    print(f"built {out}: {len(rows)} challenges, {len(by_a)} authors, {len(by_t)} tags")


if __name__ == "__main__":
    main()
