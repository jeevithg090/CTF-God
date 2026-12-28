"""Generate the CTF skill pack from the mined data + a curated, reference-level playbook.

For each category it writes  pack/skills/ctf-<cat>/SKILL.md  — a Claude Code / Cursor skill:
a triage approach, the recurring challenge archetypes (named, not step-by-step exploits), the
standard toolchain (ranked by how often the dataset mentions each tool), and links to
representative public write-ups from the dataset. Content stays at the orientation level; the
depth lives in the linked write-ups and in the retrieval tool (tools/ctf_recall.py).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
MINED = json.loads((HERE / "mined.json").read_text())
OUT = HERE / "pack" / "skills"

# Curated, reference-level playbook per category: what the challenge usually is, what to look at
# first, and the named families of technique (pointers, not procedures).
PLAY = {
    "pwn": {
        "name": "ctf-pwn", "title": "Binary exploitation (pwn)",
        "desc": "Use when a CTF challenge gives a binary (often with a remote service) and the goal is to take control of its execution — ELF/userland, heap, format-string, or sandbox-escape style tasks.",
        "triage": ["Run `file` and `checksec` to read the arch and which mitigations (NX, PIE, canary, RELRO, Full RELRO) are on.",
                   "Identify the input surface (stdin, argv, a menu) and the bug class from the source or decompilation.",
                   "Pin the libc version (from a provided libc or `libc-database`) before planning anything that needs libc offsets.",
                   "Reproduce locally with the exact libc/loader (`patchelf`, `pwninit`) so local and remote behave the same."],
        "archetypes": ["Stack buffer overflow with no canary (ret2win, ret2libc, ROP).",
                        "Format-string leak/write via an uncontrolled `%` specifier.",
                        "Heap corruption families (use-after-free, overflow into chunk metadata, tcache/fastbin issues).",
                        "Integer/sign bugs leading to oversized copies.",
                        "Shellcode execution when memory is RWX.",
                        "seccomp-restricted shells (enumerate the filter, use `seccomp-tools`, pick allowed syscalls)."],
        "workflow": ["Model the bug in a local script with pwntools (`process`), then flip to `remote` once it works.",
                     "Leak first (defeat PIE/ASLR), then act (overwrite a target), is the usual two-stage shape.",
                     "Keep a reusable exploit template: connection, helpers for leaks, and a clear 'stage' structure."],
    },
    "rev": {
        "name": "ctf-rev", "title": "Reverse engineering (rev)",
        "desc": "Use when a CTF challenge gives a compiled program, bytecode, or an obfuscated blob and the goal is to understand what it does — recover an algorithm, a check, or a hidden value.",
        "triage": ["`file` + `strings` first; note language/runtime (native, .NET, Go, Rust, Python, WASM, a custom VM).",
                   "Load into a decompiler (Ghidra is the free default; IDA/Binary Ninja if available) and find `main`/the check.",
                   "Decide static vs dynamic: read the decompilation, or run under a debugger and watch the comparison that gates success."],
        "archetypes": ["A `check(input)` that compares against a transformed constant — recover the inverse transform.",
                        "Custom virtual machines / bytecode interpreters (recover the opcode semantics first).",
                        "Packed or obfuscated binaries (unpack, e.g. `upx -d`, or dump after the unpacking stub).",
                        "Managed binaries (.NET via dnSpy, Java/Android via jadx) where source is largely recoverable.",
                        "Constraint-style checks best handed to an SMT solver (z3) instead of reversing by hand."],
        "workflow": ["When the check is a set of equations over the input, model it in z3 and let it solve for the flag.",
                     "For VMs, write a disassembler for the custom opcodes, then reason about the disassembly.",
                     "Use a debugger (gdb+pwndbg/gef, x64dbg) to confirm hypotheses rather than reading cold."],
    },
    "web": {
        "name": "ctf-web", "title": "Web exploitation (web)",
        "desc": "Use when a CTF challenge is a web app or API and the goal is to reach data or functionality you shouldn't — injection, access-control, SSRF, deserialization, or client-side bug classes.",
        "triage": ["Map the app: routes, parameters, auth, and the stack (headers, cookies, errors, framework fingerprints).",
                   "Read the source if it's provided — most CTF web is white-box; find where user input reaches a sink.",
                   "Proxy traffic through Burp (or `curl`) so every request is editable and repeatable."],
        "archetypes": ["Injection families: SQL/NoSQL, command, template (SSTI), and header/CRLF.",
                        "Access control: IDOR, forced browsing, broken JWT/session handling.",
                        "SSRF and request forgery reaching internal services or metadata endpoints.",
                        "Insecure deserialization / object injection (language-specific).",
                        "File inclusion / path traversal / upload handling.",
                        "Client-side: XSS, prototype pollution, DOM-clobbering, CSP gaps."],
        "workflow": ["Confirm the sink and a minimal trigger before building the full chain.",
                     "Automate repetitive probing with `ffuf`/`gobuster` for content, parameters and vhosts.",
                     "For auth tokens, inspect and tamper with `jwt_tool`; for DBs, reach for `sqlmap` only after manual confirmation."],
    },
    "crypto": {
        "name": "ctf-crypto", "title": "Cryptography (crypto)",
        "desc": "Use when a CTF challenge gives a cipher, a protocol, or a math construction and the goal is to recover a key or plaintext by exploiting a weakness in how it was built or used.",
        "triage": ["Identify the primitive (RSA, (EC)DH, AES mode, a hash, a stream cipher, a classical cipher) and the exact parameters.",
                   "Look for the *misuse*, not a break of the primitive: small/shared parameters, reused nonces, bad padding, a leak.",
                   "Reproduce the scheme in SageMath/Python so you can experiment against the real numbers."],
        "archetypes": ["RSA with exploitable parameters (small e, shared/close factors, partial-key leaks) — `RsaCtfTool` triages many.",
                        "Lattice-reducible problems (hidden-number, truncated LCG, Coppersmith-style) via `fpylll`/Sage.",
                        "AES mode misuse (ECB patterns, CBC bit-flipping/padding oracles, CTR nonce reuse).",
                        "(EC)DLP made easy by smooth order or a weak curve (Pohlig-Hellman, invalid-curve).",
                        "Signature/nonce reuse (e.g. repeated DSA/ECDSA nonce) recovering the private key.",
                        "Classical ciphers and encodings (frequency analysis, known-plaintext)."],
        "workflow": ["SageMath is the workhorse for number theory and lattices; `gmpy2`/`pycryptodome` for plain Python.",
                     "Name the attack first from the parameter smell, then implement the known method against the given values.",
                     "When an interactive oracle is offered, script the queries — most AES-mode attacks are oracle-driven."],
    },
    "forensics": {
        "name": "ctf-forensics", "title": "Forensics (forensics)",
        "desc": "Use when a CTF challenge gives a capture or artifact — pcap, memory image, disk image, or a file to carve — and the goal is to recover hidden or deleted information.",
        "triage": ["Identify the artifact: `file`, `binwalk`, and a hex peek at the header/magic.",
                   "Pick the lane: packets -> Wireshark/tshark; memory -> Volatility; disk -> Sleuth Kit/Autopsy; a blob -> carving.",
                   "Follow the story the artifact tells (a session, a process tree, a filesystem timeline) rather than grepping blindly."],
        "archetypes": ["Network captures: reassemble streams, extract transferred files, decode protocols.",
                        "Memory images: list processes, pull command lines, dump a process or its strings (Volatility plugins).",
                        "Disk images: recover deleted files, read slack/unallocated space, build a timeline.",
                        "File carving: split a concatenated/embedded blob with `binwalk`/`foremost`.",
                        "Office/PDF/zip artifacts with embedded or malformed structures."],
        "workflow": ["`tshark` filters and `binwalk -e` cover a large share of first steps.",
                     "For memory, match the Volatility profile/symbols before running analysis plugins.",
                     "Keep extracted sub-files organized; forensics flags often sit one layer deeper than the first artifact."],
    },
    "stego": {
        "name": "ctf-stego", "title": "Steganography (stego)",
        "desc": "Use when a CTF challenge hides data inside a media file (image, audio, video) and the goal is to extract the concealed content.",
        "triage": ["Start with metadata and structure: `exiftool`, `binwalk`, and a look for appended data after the end marker.",
                   "For images, try bit-plane and channel views (`zsteg` for PNG/BMP, Stegsolve/Aperisolve) before guessing passwords.",
                   "For audio, inspect the spectrogram (Sonic Visualiser / Audacity) — hidden text often appears visually."],
        "archetypes": ["Appended archives/files after a valid image (carve them out).",
                        "LSB and bit-plane encodings in images (`zsteg`, Stegsolve).",
                        "Password-protected embedding (`steghide`, `outguess`) when a password is findable from context.",
                        "Spectrogram-encoded messages in audio.",
                        "Metadata/EXIF-hidden strings and polyglot files."],
        "workflow": ["Run the cheap automated passes first (aperisolve/zsteg/binwalk) before manual bit-twiddling.",
                     "Treat a 'password' as something the challenge gives you elsewhere, not something to brute-force."],
    },
    "osint": {
        "name": "ctf-osint", "title": "Open-source intelligence (osint)",
        "desc": "Use when a CTF challenge asks you to find real-world information from public sources — a location, a person, an account, or an event — starting from a photo, handle, or small clue.",
        "triage": ["Extract every clue from the given material: `exiftool` on images, text, visible landmarks, timestamps.",
                   "Pick the search lane: reverse image search, map/geolocation, username enumeration, archived pages.",
                   "Record what each clue narrows down; OSINT is iterative triangulation, not one lucky search."],
        "archetypes": ["Image geolocation from landmarks, signage, sun position, and map cross-reference.",
                        "Username/account pivoting across platforms (`sherlock`, `theHarvester`).",
                        "Historical/removed content via the Wayback Machine and caches.",
                        "Metadata leaks (EXIF GPS, document authors).",
                        "Infrastructure recon (Shodan, DNS, certificates) when the target is a host."],
        "workflow": ["Keep a clue -> candidate log so you can backtrack when a lead dead-ends.",
                     "Verify with a second independent source before committing to an answer."],
    },
    "blockchain": {
        "name": "ctf-blockchain", "title": "Smart contracts / blockchain",
        "desc": "Use when a CTF challenge deploys a smart contract (usually Solidity/EVM) and the goal is to manipulate its state or drain it by exploiting a logic or access flaw.",
        "triage": ["Read the contract source and the win condition (often an `isSolved()` the challenge checks).",
                   "Set up a local toolchain (Foundry/`cast`, or Hardhat/web3.py) pointed at the provided RPC and player key.",
                   "Static-scan with `slither` to surface the obvious classes before reasoning by hand."],
        "archetypes": ["Reentrancy and checks-effects-interactions violations.",
                        "Broken access control / unprotected initializers / `delegatecall` misuse.",
                        "Arithmetic and accounting flaws, price/oracle manipulation.",
                        "Bad randomness (block values), signature replay, and storage-collision bugs."],
        "workflow": ["Write an attacker contract or a `cast`/web3 script; test against a local fork before the live instance.",
                     "Confirm the win condition flips on a local fork, then run once against the real deployment."],
    },
    "mobile": {
        "name": "ctf-mobile", "title": "Mobile (Android/iOS)",
        "desc": "Use when a CTF challenge gives a mobile app (APK/IPA) and the goal is to recover a secret or bypass a check inside it.",
        "triage": ["Decompile first: `jadx` for Android source, `apktool` for resources/smali; for iOS, inspect the binary with Ghidra.",
                   "Read the manifest and find where secrets/logic live (native libs, string resources, network calls).",
                   "Decide static vs dynamic: often a value is recoverable statically; otherwise hook at runtime."],
        "archetypes": ["Hardcoded secrets or logic in Java/Kotlin recoverable with jadx.",
                        "Checks implemented in native `.so` libraries (reverse with Ghidra).",
                        "Runtime checks (root/signature) bypassable by hooking with Frida/objection.",
                        "Local storage / insecure IPC leaking data."],
        "workflow": ["Try static recovery before setting up an emulator + Frida.",
                     "When hooking, target the exact method that makes the decision rather than broad tracing."],
    },
    "hardware": {
        "name": "ctf-hardware", "title": "Hardware / RF / embedded",
        "desc": "Use when a CTF challenge involves firmware, a captured signal, logic-analyzer traces, or an embedded target, and the goal is to extract data or a flag from it.",
        "triage": ["Classify the input: firmware image, RF capture (IQ), a protocol trace (UART/SPI/I2C), or side-channel traces.",
                   "Firmware -> `binwalk` to unpack and find the filesystem; signals -> decode the protocol/modulation first.",
                   "Map pins/protocols before interpreting bytes (a logic trace is meaningless without the protocol)."],
        "archetypes": ["Firmware unpacking and filesystem/secret extraction (`binwalk`, then reverse key binaries).",
                        "Serial-protocol decoding from logic captures (sigrok/PulseView; UART/SPI/I2C).",
                        "RF demodulation and decoding (GNU Radio / URH) to recover transmitted data.",
                        "Side-channel traces (timing/power) pointing at a key.",
                        "Flash dumping / JTAG access (`flashrom`, OpenOCD)."],
        "workflow": ["Decode the physical/link layer first, then treat the recovered bytes like any other artifact.",
                     "GNU Radio / URH for RF; sigrok for wired buses; Ghidra for any extracted firmware binary."],
    },
}

GENERIC = {
    "misc": ("Miscellaneous", "jails and escapes, esoteric languages, protocol puzzles, and anything that doesn't fit a standard category",
             ["Read the prompt literally — misc challenges reward noticing the exact rule being enforced.",
              "For jails (pyjail, bash-jail), enumerate what's blocked and find an allowed path to code/IO.",
              "Scripting the interaction (pwntools/`nc` + a script) beats manual poking for anything interactive."]),
    "ppc": ("Programming / PPC", "algorithmic challenges under time or scale pressure, and 'solve 1000 of these' automation gates",
             ["Automate the I/O loop first (parse the server's prompt, send the answer, repeat).",
              "Pick the right algorithm/complexity for the input size before coding.",
              "Test on the provided small case, then let it run against the full set."]),
    "cloud": ("Cloud", "misconfigured AWS/GCP/Azure, Kubernetes, and container challenges",
              ["Enumerate the identity and permissions you start with (keys, tokens, metadata endpoints).",
               "Map reachable services and look for a permission or trust misconfiguration to pivot through.",
               "Use the provider's own CLI/SDK with the given credentials rather than ad-hoc requests."]),
    "ai": ("AI / ML / LLM", "prompt-injection, model/weight extraction, and ML-pipeline challenges",
           ["Probe the model's instruction boundary and any tools it can call.",
            "For pipeline tasks, look at how inputs are (de)serialized and where untrusted data is trusted.",
            "Treat an LLM guardrail as a filter to characterize, then route around with allowed inputs."]),
    "pentest": ("Pentest / boot2root", "full-machine challenges (HackTheBox/TryHackMe-style): enumerate, foothold, escalate",
                ["Enumerate services thoroughly before exploiting — the path is usually in the enumeration.",
                 "Get a foothold, stabilize the shell, enumerate locally, then escalate privileges.",
                 "Track credentials and pivots as you go; reuse is common across a machine."]),
    "game": ("Game hacking", "memory manipulation, client-side logic, and bot/automation challenges",
             ["Separate client-trusted logic from server-enforced rules; the bug is usually in what the client is trusted to report.",
              "Inspect memory/state and the client-server protocol.",
              "Automate inputs where a human can't act fast or precisely enough."]),
    "uncategorized": ("General / uncategorized", "write-ups the pipeline couldn't confidently label — a broad mix across every category",
                      ["Use `ctf_recall.py` to pull the closest past write-ups for the specific challenge in front of you.",
                       "Fall back to the category skills once you've identified the challenge type."]),
}



# drop "examples" that are not real per-challenge write-ups (course notes, repo rule docs, dataset dumps)
_BAD_URL = re.compile(r"\.claude/|/rules/|/dataset/|/notes?/|cpts/|footprinting|/docs?/|README", re.I)
_BAD_EVENT = re.compile(r"^(articles?|raw|wiki|vuln|quals?|writeups?|docs?|notes?|dataset|src|main|public|"
                        r"challenges?|solutions?|tasks?)$", re.I)


_BAD_TASK = re.compile(r"^(skill|readme|index|rules?|notes?|writeup|solution|main|summary|"
                       r"cheat.?sheet|references?|template)s?$", re.I)


def clean_examples(examples: list, cat: str) -> list:
    out = []
    for e in examples:
        url = e.get("url") or ""
        task = (e.get("task") or "").strip()
        if _BAD_URL.search(url) or not task or len(task) > 60 or _BAD_TASK.match(task):
            continue
        if e.get("event") and _BAD_EVENT.match(e["event"].strip()):
            e = {**e, "event": None}
        out.append(e)
    return out


_EVENT_OK = re.compile(r"\d|ctf|htb|thm|hackthebox|tryhackme|pwnable|wargame|con\b|quals|finals?\b", re.I)


def clean_events(top_events: list) -> list:
    # keep only names that actually look like a competition (a year, "CTF", a known platform, …)
    out = []
    for ev, n in top_events:
        e = (ev or "").strip()
        if not (3 <= len(e) < 40) or _BAD_EVENT.match(e) or not _EVENT_OK.search(e) or not re.search(r"[A-Za-z]", e):
            continue
        if " " not in e and "-" not in e and e.islower():   # a bare lowercase word is a folder, not an event
            continue
        out.append((ev, n))
    return out


def year_span(years: dict) -> str:
    ys = sorted(int(y) for y in years if y.isdigit())
    return f"{ys[0]}–{ys[-1]}" if ys else "various"


def frontmatter(name: str, desc: str) -> str:
    d = desc.replace('"', "'")
    return f"---\nname: {name}\ndescription: >-\n  {d}\n---\n"


def main() -> None:
    from ctfskills.mine import TOOLS
    OUT.mkdir(parents=True, exist_ok=True)
    written = []
    for cat, m in MINED["categories"].items():
        if cat in PLAY:
            p = PLAY[cat]
            name, title, desc = p["name"], p["title"], p["desc"]
            triage, archetypes, workflow = p["triage"], p["archetypes"], p["workflow"]
        elif cat in GENERIC:
            title_short, blurb, triage = GENERIC[cat]
            name = f"ctf-{cat}"
            title = title_short
            desc = f"Use for CTF {title_short} challenges: {blurb}."
            archetypes, workflow = [], []
        else:
            continue
        lines = [frontmatter(name, desc), f"# {title}\n",
                 f"*{m['count']:,} write-ups in the dataset, {year_span(m['years'])}. "
                 "This skill orients you and points at real past write-ups; the depth lives in those links "
                 "and in `tools/ctf_recall.py`.*\n",
                 "## First moves (triage)"]
        lines += [f"{i}. {s}" for i, s in enumerate(triage, 1)]
        if archetypes:
            lines.append("\n## Common challenge archetypes")
            lines += [f"- {a}" for a in archetypes]
        if workflow:
            lines.append("\n## How solvers usually work")
            lines += [f"- {w}" for w in workflow]
        if m["tools"]:
            lines.append("\n## Standard toolchain")
            lines.append("*(ranked by how many write-ups in this category mention each one)*\n")
            for tool, n in m["tools"][:12]:
                url = TOOLS.get(cat, {}).get(tool, "")
                link = f"[{tool}]({url})" if url else f"`{tool}`"
                lines.append(f"- {link} — mentioned in {n:,} write-ups")
        examples = clean_examples(m["examples"], cat)
        if examples:
            lines.append("\n## Representative write-ups (permissively licensed)")
            for e in examples[:6]:
                ev = f" — {e['event']}" if e["event"] else ""
                lines.append(f"- [{e['task']}{ev}]({e['url']})")
        events = clean_events(m["top_events"])
        if events:
            evs = ", ".join(ev for ev, _ in events[:8])
            lines.append(f"\n## Events well-represented here\n{evs}")
        lines.append("\n## Find more like the challenge in front of you")
        lines.append("```bash")
        lines.append(f'python tools/ctf_recall.py "<paste the challenge prompt / notable strings>" --category {cat} -k 8')
        lines.append("```")
        lines.append("\n> Scope: for authorized CTF practice, learning, and defensive research. "
                     "Respect each linked write-up's license before reusing its text.")
        d = OUT / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "SKILL.md").write_text("\n".join(lines) + "\n")
        written.append(name)
    print(f"generated {len(written)} category skills -> {OUT}")
    for w in written:
        print("  ", w)


if __name__ == "__main__":
    main()
