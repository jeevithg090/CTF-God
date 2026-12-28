"""Mine the Hugging Face dataset for per-category signals that ground the skill pack.

For each normalized category it collects, from the write-ups' own text and metadata:
  * how many write-ups there are and which events they come from,
  * how often each well-known CTF tool is mentioned (names only, from a fixed list),
  * the most common original tags,
  * a handful of representative write-ups (permissively licensed, with a source link),
These are *pointers and vocabulary*, not solution steps. Output: ctfskills/mined.json
"""
from __future__ import annotations

import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

import pyarrow.parquet as pq
from huggingface_hub import HfApi, HfFileSystem

REPO = os.environ.get("CTF_HF_REPO", "jeevithg/ctf-writeups")
OUT = Path(__file__).resolve().parent / "mined.json"

# Tool name -> official home. Mentions are counted by case-insensitive word match in content.
TOOLS = {
    "pwn": {"pwntools": "https://github.com/Gallopsled/pwntools", "gdb": "https://www.gnu.org/software/gdb/",
            "pwndbg": "https://github.com/pwndbg/pwndbg", "gef": "https://github.com/hugsy/gef",
            "one_gadget": "https://github.com/david942j/one_gadget", "ROPgadget": "https://github.com/JonathanSalwan/ROPgadget",
            "ropper": "https://github.com/sashs/Ropper", "angr": "https://angr.io/",
            "checksec": "https://github.com/slimm609/checksec.sh", "libc-database": "https://github.com/niklasb/libc-database",
            "patchelf": "https://github.com/NixOS/patchelf", "seccomp-tools": "https://github.com/david942j/seccomp-tools"},
    "rev": {"ghidra": "https://ghidra-sre.org/", "IDA": "https://hex-rays.com/ida-pro/", "radare2": "https://rizin.re/",
            "rizin": "https://rizin.re/", "cutter": "https://cutter.re/", "angr": "https://angr.io/",
            "binaryninja": "https://binary.ninja/", "x64dbg": "https://x64dbg.com/", "dnSpy": "https://github.com/dnSpy/dnSpy",
            "frida": "https://frida.re/", "z3": "https://github.com/Z3Prover/z3", "upx": "https://upx.github.io/"},
    "web": {"burp": "https://portswigger.net/burp", "ffuf": "https://github.com/ffuf/ffuf",
            "sqlmap": "https://sqlmap.org/", "gobuster": "https://github.com/OJ/gobuster",
            "nikto": "https://github.com/sullo/nikto", "wfuzz": "https://github.com/xmendez/wfuzz",
            "nuclei": "https://github.com/projectdiscovery/nuclei", "curl": "https://curl.se/",
            "postman": "https://www.postman.com/", "jwt_tool": "https://github.com/ticarpi/jwt_tool"},
    "crypto": {"sagemath": "https://www.sagemath.org/", "pycryptodome": "https://github.com/Legrandin/pycryptodome",
               "z3": "https://github.com/Z3Prover/z3", "sympy": "https://www.sympy.org/",
               "RsaCtfTool": "https://github.com/RsaCtfTool/RsaCtfTool", "gmpy2": "https://github.com/aleaxit/gmpy",
               "openssl": "https://www.openssl.org/", "cado-nfs": "https://cado-nfs.gitlabpages.inria.fr/",
               "pari": "https://pari.math.u-bordeaux.fr/", "fpylll": "https://github.com/fplll/fpylll"},
    "forensics": {"wireshark": "https://www.wireshark.org/", "volatility": "https://github.com/volatilityfoundation/volatility3",
                  "binwalk": "https://github.com/ReFirmLabs/binwalk", "foremost": "http://foremost.sourceforge.net/",
                  "autopsy": "https://www.autopsy.com/", "tshark": "https://www.wireshark.org/docs/man-pages/tshark.html",
                  "bulk_extractor": "https://github.com/simsong/bulk_extractor", "scalpel": "https://github.com/sleuthkit/scalpel",
                  "exiftool": "https://exiftool.org/", "sleuthkit": "https://www.sleuthkit.org/"},
    "stego": {"steghide": "https://steghide.sourceforge.net/", "zsteg": "https://github.com/zed-0xff/zsteg",
              "stegsolve": "http://www.caesum.com/handbook/stego.htm", "exiftool": "https://exiftool.org/",
              "binwalk": "https://github.com/ReFirmLabs/binwalk", "outguess": "https://github.com/resurrecting-open-source-projects/outguess",
              "sonic-visualiser": "https://www.sonicvisualiser.org/", "aperisolve": "https://www.aperisolve.com/"},
    "osint": {"maltego": "https://www.maltego.com/", "sherlock": "https://github.com/sherlock-project/sherlock",
              "exiftool": "https://exiftool.org/", "shodan": "https://www.shodan.io/",
              "googlemaps": "https://maps.google.com/", "theharvester": "https://github.com/laramies/theHarvester",
              "wayback": "https://web.archive.org/"},
    "blockchain": {"foundry": "https://github.com/foundry-rs/foundry", "hardhat": "https://hardhat.org/",
                   "web3py": "https://github.com/ethereum/web3.py", "slither": "https://github.com/crytic/slither",
                   "remix": "https://remix.ethereum.org/", "etherscan": "https://etherscan.io/",
                   "cast": "https://book.getfoundry.sh/cast/"},
    "mobile": {"jadx": "https://github.com/skylot/jadx", "apktool": "https://apktool.org/",
               "frida": "https://frida.re/", "objection": "https://github.com/sensepost/objection",
               "ghidra": "https://ghidra-sre.org/", "mobsf": "https://github.com/MobSF/Mobile-Security-Framework-MobSF"},
    "hardware": {"sigrok": "https://sigrok.org/", "saleae": "https://www.saleae.com/", "gnuradio": "https://www.gnuradio.org/",
                 "openocd": "https://openocd.org/", "flashrom": "https://flashrom.org/",
                 "ghidra": "https://ghidra-sre.org/", "universal-radio-hacker": "https://github.com/jopohl/urh"},
}

TAG_STOP = {"writeup", "ctf", "writeups", "task", ""}


def main() -> None:
    api, fs = HfApi(), HfFileSystem()
    shards = [f for f in api.list_repo_files(REPO, repo_type="dataset")
              if f.startswith("data/") and f.endswith(".parquet")]
    cats: dict[str, dict] = defaultdict(lambda: {
        "count": 0, "events": Counter(), "tags": Counter(), "tools": Counter(),
        "examples": [], "years": Counter()})
    total = 0
    for sf in shards:
        with fs.open(f"datasets/{REPO}/{sf}") as fh:
            t = pq.read_table(fh, columns=["category", "event", "year", "tags", "task", "title",
                                           "source_url", "license", "role", "n_chars", "content"]).to_pylist()
        for r in t:
            total += 1
            cat = r["category"] or "uncategorized"
            c = cats[cat]
            c["count"] += 1
            if r["event"]:
                c["events"][r["event"]] += 1
            if r["year"]:
                c["years"][str(r["year"])] += 1
            for tag in (r["tags"] or []):
                tl = tag.lower().strip()
                if tl not in TAG_STOP and not tl.isdigit():
                    c["tags"][tl] += 1
            text = (r["content"] or "")[:20000].lower()
            for tool in TOOLS.get(cat, {}):
                if re.search(r"\b" + re.escape(tool.lower()) + r"\b", text):
                    c["tools"][tool] += 1
            # representative: permissively licensed, substantial, real write-up, has a link
            if (r["role"] == "writeup" and r["license"] in ("MIT", "Apache-2.0", "BSD-3-Clause", "CC0-1.0")
                    and r["source_url"] and 1500 <= (r["n_chars"] or 0) <= 30000 and len(c["examples"]) < 400):
                c["examples"].append({"task": r["task"] or r["title"], "event": r["event"],
                                      "year": r["year"], "url": r["source_url"], "chars": r["n_chars"]})
    out = {"total": total, "categories": {}}
    for cat, c in cats.items():
        ex = sorted(c["examples"], key=lambda e: -(e["chars"] or 0))[:8]
        out["categories"][cat] = {
            "count": c["count"], "top_events": c["events"].most_common(15),
            "top_tags": [t for t, _ in c["tags"].most_common(25)],
            "tools": c["tools"].most_common(), "years": dict(sorted(c["years"].items())),
            "examples": ex}
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False))
    print(f"mined {total} write-ups across {len(cats)} categories -> {OUT}")
    for cat in sorted(out["categories"], key=lambda k: -out["categories"][k]["count"]):
        d = out["categories"][cat]
        print(f"  {cat:16} {d['count']:>6}  tools: {[t for t,_ in d['tools'][:6]]}")


if __name__ == "__main__":
    main()
