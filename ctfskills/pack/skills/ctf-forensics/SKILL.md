---
name: ctf-forensics
description: >-
  Use when a CTF challenge gives a capture or artifact — pcap, memory image, disk image, or a file to carve — and the goal is to recover hidden or deleted information.
---

# Forensics (forensics)

*3,482 write-ups in the dataset, 2000–2026. This skill orients you and points at real past write-ups; the depth lives in those links and in `tools/ctf_recall.py`.*

## First moves (triage)
1. Identify the artifact: `file`, `binwalk`, and a hex peek at the header/magic.
2. Pick the lane: packets -> Wireshark/tshark; memory -> Volatility; disk -> Sleuth Kit/Autopsy; a blob -> carving.
3. Follow the story the artifact tells (a session, a process tree, a filesystem timeline) rather than grepping blindly.

## Common challenge archetypes
- Network captures: reassemble streams, extract transferred files, decode protocols.
- Memory images: list processes, pull command lines, dump a process or its strings (Volatility plugins).
- Disk images: recover deleted files, read slack/unallocated space, build a timeline.
- File carving: split a concatenated/embedded blob with `binwalk`/`foremost`.
- Office/PDF/zip artifacts with embedded or malformed structures.

## How solvers usually work
- `tshark` filters and `binwalk -e` cover a large share of first steps.
- For memory, match the Volatility profile/symbols before running analysis plugins.
- Keep extracted sub-files organized; forensics flags often sit one layer deeper than the first artifact.

## Standard toolchain
*(ranked by how many write-ups in this category mention each one)*

- [wireshark](https://www.wireshark.org/) — mentioned in 625 write-ups
- [tshark](https://www.wireshark.org/docs/man-pages/tshark.html) — mentioned in 264 write-ups
- [binwalk](https://github.com/ReFirmLabs/binwalk) — mentioned in 232 write-ups
- [volatility](https://github.com/volatilityfoundation/volatility3) — mentioned in 227 write-ups
- [exiftool](https://exiftool.org/) — mentioned in 145 write-ups
- [autopsy](https://www.autopsy.com/) — mentioned in 86 write-ups
- [foremost](http://foremost.sourceforge.net/) — mentioned in 81 write-ups
- [sleuthkit](https://www.sleuthkit.org/) — mentioned in 40 write-ups
- [scalpel](https://github.com/sleuthkit/scalpel) — mentioned in 19 write-ups
- [bulk_extractor](https://github.com/simsong/bulk_extractor) — mentioned in 10 write-ups

## Representative write-ups (permissively licensed)
- [Wireless Local Area Network (WLAN) Penetration Testing — Wireless Security](https://github.com/GTekSD/SUASS/blob/705a20c87a9c5a0acf866cb48a3667ec5ef01c15/Wireless Security/Wireless Local Area Network (WLAN) Penetration Testing.md)
- [signals-and-hardware — Global Cyber Skills Benchmark CTF 2025: Operation Blackout](https://github.com/ljagiello/ctf-skills/blob/e79be2925d1612e8a97070d6201e300286672370/ctf-forensics/signals-and-hardware.md)
- [reverse-shell-cheat-sheet — techniques](https://github.com/Encod3d-Sec/TORCH/blob/d21b6c94982cec09c88ae9c0e98f4e3865de7148/wiki/techniques/network/reverse-shell-cheat-sheet.md)
- [network-advanced — Global Cyber Skills Benchmark CTF 2025: Operation Blackout](https://github.com/ljagiello/ctf-skills/blob/e79be2925d1612e8a97070d6201e300286672370/ctf-forensics/network-advanced.md)
- [service-enumeration — techniques](https://github.com/Encod3d-Sec/TORCH/blob/d21b6c94982cec09c88ae9c0e98f4e3865de7148/wiki/techniques/network/service-enumeration.md)
- [forensics-analyst — agents](https://github.com/0xSteph/pentest-ai-agents/blob/e5d7aa02c4c0c29a90e4789034b45e0cb7488e89/agents/forensics-analyst.md)

## Events well-represented here
picoCTF 2018, CTF-notes, CTFlearn-Writeups, InCTFi, picoCTF 2019, OtterCTF, picoCTF 2021, CSAW-Finals

## Find more like the challenge in front of you
```bash
python tools/ctf_recall.py "<paste the challenge prompt / notable strings>" --category forensics -k 8
```

> Scope: for authorized CTF practice, learning, and defensive research. Respect each linked write-up's license before reusing its text.
