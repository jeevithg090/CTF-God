---
name: ctf-pwn
description: >-
  Use when a CTF challenge gives a binary (often with a remote service) and the goal is to take control of its execution — ELF/userland, heap, format-string, or sandbox-escape style tasks.
---

# Binary exploitation (pwn)

*8,821 write-ups in the dataset, 1996–2026. This skill orients you and points at real past write-ups; the depth lives in those links and in `tools/ctf_recall.py`.*

## First moves (triage)
1. Run `file` and `checksec` to read the arch and which mitigations (NX, PIE, canary, RELRO, Full RELRO) are on.
2. Identify the input surface (stdin, argv, a menu) and the bug class from the source or decompilation.
3. Pin the libc version (from a provided libc or `libc-database`) before planning anything that needs libc offsets.
4. Reproduce locally with the exact libc/loader (`patchelf`, `pwninit`) so local and remote behave the same.

## Common challenge archetypes
- Stack buffer overflow with no canary (ret2win, ret2libc, ROP).
- Format-string leak/write via an uncontrolled `%` specifier.
- Heap corruption families (use-after-free, overflow into chunk metadata, tcache/fastbin issues).
- Integer/sign bugs leading to oversized copies.
- Shellcode execution when memory is RWX.
- seccomp-restricted shells (enumerate the filter, use `seccomp-tools`, pick allowed syscalls).

## How solvers usually work
- Model the bug in a local script with pwntools (`process`), then flip to `remote` once it works.
- Leak first (defeat PIE/ASLR), then act (overwrite a target), is the usual two-stage shape.
- Keep a reusable exploit template: connection, helpers for leaks, and a clear 'stage' structure.

## Standard toolchain
*(ranked by how many write-ups in this category mention each one)*

- [gdb](https://www.gnu.org/software/gdb/) — mentioned in 2,396 write-ups
- [checksec](https://github.com/slimm609/checksec.sh) — mentioned in 1,229 write-ups
- [pwntools](https://github.com/Gallopsled/pwntools) — mentioned in 930 write-ups
- [one_gadget](https://github.com/david942j/one_gadget) — mentioned in 566 write-ups
- [pwndbg](https://github.com/pwndbg/pwndbg) — mentioned in 374 write-ups
- [gef](https://github.com/hugsy/gef) — mentioned in 352 write-ups
- [ROPgadget](https://github.com/JonathanSalwan/ROPgadget) — mentioned in 254 write-ups
- [ropper](https://github.com/sashs/Ropper) — mentioned in 113 write-ups
- [libc-database](https://github.com/niklasb/libc-database) — mentioned in 98 write-ups
- [seccomp-tools](https://github.com/david942j/seccomp-tools) — mentioned in 70 write-ups
- [patchelf](https://github.com/NixOS/patchelf) — mentioned in 58 write-ups
- [angr](https://angr.io/) — mentioned in 48 write-ups

## Events well-represented here
NoobCTF 0x1, picoCTF 2018, CSAW-Quals, CSAW-Finals, XNUCA2019Qualifier

## Find more like the challenge in front of you
```bash
python tools/ctf_recall.py "<paste the challenge prompt / notable strings>" --category pwn -k 8
```

> Scope: for authorized CTF practice, learning, and defensive research. Respect each linked write-up's license before reusing its text.
