---
name: ctf-rev
description: >-
  Use when a CTF challenge gives a compiled program, bytecode, or an obfuscated blob and the goal is to understand what it does — recover an algorithm, a check, or a hidden value.
---

# Reverse engineering (rev)

*5,462 write-ups in the dataset, 2013–2026. This skill orients you and points at real past write-ups; the depth lives in those links and in `tools/ctf_recall.py`.*

## First moves (triage)
1. `file` + `strings` first; note language/runtime (native, .NET, Go, Rust, Python, WASM, a custom VM).
2. Load into a decompiler (Ghidra is the free default; IDA/Binary Ninja if available) and find `main`/the check.
3. Decide static vs dynamic: read the decompilation, or run under a debugger and watch the comparison that gates success.

## Common challenge archetypes
- A `check(input)` that compares against a transformed constant — recover the inverse transform.
- Custom virtual machines / bytecode interpreters (recover the opcode semantics first).
- Packed or obfuscated binaries (unpack, e.g. `upx -d`, or dump after the unpacking stub).
- Managed binaries (.NET via dnSpy, Java/Android via jadx) where source is largely recoverable.
- Constraint-style checks best handed to an SMT solver (z3) instead of reversing by hand.

## How solvers usually work
- When the check is a set of equations over the input, model it in z3 and let it solve for the flag.
- For VMs, write a disassembler for the custom opcodes, then reason about the disassembly.
- Use a debugger (gdb+pwndbg/gef, x64dbg) to confirm hypotheses rather than reading cold.

## Standard toolchain
*(ranked by how many write-ups in this category mention each one)*

- [ghidra](https://ghidra-sre.org/) — mentioned in 852 write-ups
- [IDA](https://hex-rays.com/ida-pro/) — mentioned in 739 write-ups
- [z3](https://github.com/Z3Prover/z3) — mentioned in 332 write-ups
- [radare2](https://rizin.re/) — mentioned in 240 write-ups
- [angr](https://angr.io/) — mentioned in 236 write-ups
- [frida](https://frida.re/) — mentioned in 206 write-ups
- [x64dbg](https://x64dbg.com/) — mentioned in 167 write-ups
- [upx](https://upx.github.io/) — mentioned in 131 write-ups
- [dnSpy](https://github.com/dnSpy/dnSpy) — mentioned in 69 write-ups
- [binaryninja](https://binary.ninja/) — mentioned in 49 write-ups
- [rizin](https://rizin.re/) — mentioned in 42 write-ups
- [cutter](https://cutter.re/) — mentioned in 33 write-ups

## Representative write-ups (permissively licensed)
- [languages-compiled — Global Cyber Skills Benchmark CTF 2025: Operation Blackout](https://github.com/ljagiello/ctf-skills/blob/e79be2925d1612e8a97070d6201e300286672370/ctf-reverse/languages-compiled.md)
- [tools-dynamic — Global Cyber Skills Benchmark CTF 2025: Operation Blackout](https://github.com/ljagiello/ctf-skills/blob/e79be2925d1612e8a97070d6201e300286672370/ctf-reverse/tools-dynamic.md)
- [Weekly_Infosec_Update_05 — Weekly_Infosec_Update(WIU)](https://github.com/RESETHACKER-COMMUNITY/Pentesting-Bugbounty/blob/59cac7d23fabc7882f502fd3b35da5042c6edcf2/ResetCybersecuirty/Weekly_Infosec_Update(WIU)/Weekly_Infosec_Update_05.md)

## Events well-represented here
CSAW-Quals, NoobCTF 0x1, CSAW-Finals, picoCTF 2019, picoCTF 2021, picoCTF 2018, AndroidReverse101_Indonesian, InCTFi

## Find more like the challenge in front of you
```bash
python tools/ctf_recall.py "<paste the challenge prompt / notable strings>" --category rev -k 8
```

> Scope: for authorized CTF practice, learning, and defensive research. Respect each linked write-up's license before reusing its text.
