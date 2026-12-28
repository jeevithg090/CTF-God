---
name: ctf-crypto
description: >-
  Use when a CTF challenge gives a cipher, a protocol, or a math construction and the goal is to recover a key or plaintext by exploiting a weakness in how it was built or used.
---

# Cryptography (crypto)

*9,090 write-ups in the dataset, 2000–2026. This skill orients you and points at real past write-ups; the depth lives in those links and in `tools/ctf_recall.py`.*

## First moves (triage)
1. Identify the primitive (RSA, (EC)DH, AES mode, a hash, a stream cipher, a classical cipher) and the exact parameters.
2. Look for the *misuse*, not a break of the primitive: small/shared parameters, reused nonces, bad padding, a leak.
3. Reproduce the scheme in SageMath/Python so you can experiment against the real numbers.

## Common challenge archetypes
- RSA with exploitable parameters (small e, shared/close factors, partial-key leaks) — `RsaCtfTool` triages many.
- Lattice-reducible problems (hidden-number, truncated LCG, Coppersmith-style) via `fpylll`/Sage.
- AES mode misuse (ECB patterns, CBC bit-flipping/padding oracles, CTR nonce reuse).
- (EC)DLP made easy by smooth order or a weak curve (Pohlig-Hellman, invalid-curve).
- Signature/nonce reuse (e.g. repeated DSA/ECDSA nonce) recovering the private key.
- Classical ciphers and encodings (frequency analysis, known-plaintext).

## How solvers usually work
- SageMath is the workhorse for number theory and lattices; `gmpy2`/`pycryptodome` for plain Python.
- Name the attack first from the parameter smell, then implement the known method against the given values.
- When an interactive oracle is offered, script the queries — most AES-mode attacks are oracle-driven.

## Standard toolchain
*(ranked by how many write-ups in this category mention each one)*

- [gmpy2](https://github.com/aleaxit/gmpy) — mentioned in 564 write-ups
- [openssl](https://www.openssl.org/) — mentioned in 367 write-ups
- [sagemath](https://www.sagemath.org/) — mentioned in 257 write-ups
- [sympy](https://www.sympy.org/) — mentioned in 230 write-ups
- [z3](https://github.com/Z3Prover/z3) — mentioned in 163 write-ups
- [pycryptodome](https://github.com/Legrandin/pycryptodome) — mentioned in 105 write-ups
- [RsaCtfTool](https://github.com/RsaCtfTool/RsaCtfTool) — mentioned in 93 write-ups
- [fpylll](https://github.com/fplll/fpylll) — mentioned in 34 write-ups
- [pari](https://pari.math.u-bordeaux.fr/) — mentioned in 26 write-ups
- [cado-nfs](https://cado-nfs.gitlabpages.inria.fr/) — mentioned in 10 write-ups

## Representative write-ups (permissively licensed)
- [modern-ciphers-2 — Global Cyber Skills Benchmark CTF 2025: Operation Blackout](https://github.com/ljagiello/ctf-skills/blob/e79be2925d1612e8a97070d6201e300286672370/ctf-crypto/modern-ciphers-2.md)
- [classic-ciphers — Global Cyber Skills Benchmark CTF 2025: Operation Blackout](https://github.com/ljagiello/ctf-skills/blob/e79be2925d1612e8a97070d6201e300286672370/ctf-crypto/classic-ciphers.md)
- [modern-ciphers-3 — Global Cyber Skills Benchmark CTF 2025: Operation Blackout](https://github.com/ljagiello/ctf-skills/blob/e79be2925d1612e8a97070d6201e300286672370/ctf-crypto/modern-ciphers-3.md)

## Events well-represented here
NoobCTF 0x1, picoCTF 2018, TryHackMe, HackTheBox, CSAW-Quals

## Find more like the challenge in front of you
```bash
python tools/ctf_recall.py "<paste the challenge prompt / notable strings>" --category crypto -k 8
```

> Scope: for authorized CTF practice, learning, and defensive research. Respect each linked write-up's license before reusing its text.
