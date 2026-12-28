---
name: ctf-mobile
description: >-
  Use when a CTF challenge gives a mobile app (APK/IPA) and the goal is to recover a secret or bypass a check inside it.
---

# Mobile (Android/iOS)

*745 write-ups in the dataset, 2014–2026. This skill orients you and points at real past write-ups; the depth lives in those links and in `tools/ctf_recall.py`.*

## First moves (triage)
1. Decompile first: `jadx` for Android source, `apktool` for resources/smali; for iOS, inspect the binary with Ghidra.
2. Read the manifest and find where secrets/logic live (native libs, string resources, network calls).
3. Decide static vs dynamic: often a value is recoverable statically; otherwise hook at runtime.

## Common challenge archetypes
- Hardcoded secrets or logic in Java/Kotlin recoverable with jadx.
- Checks implemented in native `.so` libraries (reverse with Ghidra).
- Runtime checks (root/signature) bypassable by hooking with Frida/objection.
- Local storage / insecure IPC leaking data.

## How solvers usually work
- Try static recovery before setting up an emulator + Frida.
- When hooking, target the exact method that makes the decision rather than broad tracing.

## Standard toolchain
*(ranked by how many write-ups in this category mention each one)*

- [frida](https://frida.re/) — mentioned in 345 write-ups
- [jadx](https://github.com/skylot/jadx) — mentioned in 261 write-ups
- [apktool](https://apktool.org/) — mentioned in 217 write-ups
- [ghidra](https://ghidra-sre.org/) — mentioned in 112 write-ups
- [objection](https://github.com/sensepost/objection) — mentioned in 59 write-ups
- [mobsf](https://github.com/MobSF/Mobile-Security-Framework-MobSF) — mentioned in 25 write-ups

## Representative write-ups (permissively licensed)
- [iOS Application Penetration Testing](https://github.com/GTekSD/SUASS/blob/705a20c87a9c5a0acf866cb48a3667ec5ef01c15/Mobile Security/iOS Application Pentesting/iOS Application Penetration Testing.md)
- [Android - APKSec](https://github.com/GTekSD/SUASS/blob/705a20c87a9c5a0acf866cb48a3667ec5ef01c15/Mobile Security/Android Application Pentesting/Android - APKSec.md)
- [mobile-pentester — agents](https://github.com/0xSteph/pentest-ai-agents/blob/e5d7aa02c4c0c29a90e4789034b45e0cb7488e89/agents/mobile-pentester.md)
- [The Ultimate Guide to SSL Pinning Bypass](https://github.com/GTekSD/SUASS/blob/705a20c87a9c5a0acf866cb48a3667ec5ef01c15/Mobile Security/Android Application Pentesting/The Ultimate Guide to SSL Pinning Bypass.md)
- [Jailbreaking iOS](https://github.com/GTekSD/SUASS/blob/705a20c87a9c5a0acf866cb48a3667ec5ef01c15/Mobile Security/iOS Application Pentesting/Jailbreaking iOS.md)

## Events well-represented here
AndroidReverse101, L3akCTF 2025, ctf-wiki-en

## Find more like the challenge in front of you
```bash
python tools/ctf_recall.py "<paste the challenge prompt / notable strings>" --category mobile -k 8
```

> Scope: for authorized CTF practice, learning, and defensive research. Respect each linked write-up's license before reusing its text.
