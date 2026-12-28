---
name: ctf-toolchain
description: >-
  Use to set up a working CTF toolchain in the current environment — the standard tools for pwn,
  reverse engineering, web, crypto, forensics and stego that the category skills assume are
  installed. For authorized CTF practice and research.
---

# CTF toolchain setup

The category skills assume the usual tools are available. Install what the task needs; you rarely
need everything at once. Prefer the official sources (linked in each category skill).

## Python base (covers crypto, pwn scripting, automation)

```bash
python3 -m venv .ctf && . .ctf/bin/activate
pip install pwntools pycryptodome gmpy2 sympy z3-solver requests ecdsa
```

- **pwntools** — the exploitation/automation workhorse (local `process`, `remote`, packing, I/O).
- **pycryptodome / gmpy2 / sympy / z3-solver** — crypto and constraint solving.

## Reverse engineering

- **Ghidra** (free decompiler) — https://ghidra-sre.org/ · **radare2/rizin+cutter** — https://rizin.re/
- **angr** (`pip install angr`) for symbolic execution · **gdb** with **pwndbg** or **gef**.

## Web

- **Burp Suite** (proxy) — https://portswigger.net/burp · `ffuf`, `gobuster` for fuzzing · `curl`/`httpie`.

## Crypto extras

- **SageMath** (number theory, lattices) — https://www.sagemath.org/ · `fpylll` for lattice reduction ·
  **RsaCtfTool** — https://github.com/RsaCtfTool/RsaCtfTool

## Forensics / stego

- **Wireshark/tshark**, **Volatility 3**, **binwalk**, **foremost**, **exiftool**, **zsteg**, **steghide**, **sonic-visualiser**.

## Quick platform installs

```bash
# Debian/Ubuntu/Kali — many tools are packaged
sudo apt update && sudo apt install -y gdb binwalk foremost exiftool tshark steghide sagemath

# macOS (Homebrew)
brew install binwalk exiftool radare2 wireshark sagemath
```

For a ready-made environment, distributions like Kali or the official tool sets ship most of the
above; a disposable container per challenge keeps dependencies from colliding.

## Verify

```bash
python -c "import pwn, Crypto, z3; print('python CTF stack OK')"
which gdb ghidra radare2 binwalk exiftool 2>/dev/null
```

> For authorized CTF practice and research. Install tools from their official sources.
