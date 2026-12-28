---
name: ctf-osint
description: >-
  Use when a CTF challenge asks you to find real-world information from public sources — a location, a person, an account, or an event — starting from a photo, handle, or small clue.
---

# Open-source intelligence (osint)

*1,023 write-ups in the dataset, 2014–2026. This skill orients you and points at real past write-ups; the depth lives in those links and in `tools/ctf_recall.py`.*

## First moves (triage)
1. Extract every clue from the given material: `exiftool` on images, text, visible landmarks, timestamps.
2. Pick the search lane: reverse image search, map/geolocation, username enumeration, archived pages.
3. Record what each clue narrows down; OSINT is iterative triangulation, not one lucky search.

## Common challenge archetypes
- Image geolocation from landmarks, signage, sun position, and map cross-reference.
- Username/account pivoting across platforms (`sherlock`, `theHarvester`).
- Historical/removed content via the Wayback Machine and caches.
- Metadata leaks (EXIF GPS, document authors).
- Infrastructure recon (Shodan, DNS, certificates) when the target is a host.

## How solvers usually work
- Keep a clue -> candidate log so you can backtrack when a lead dead-ends.
- Verify with a second independent source before committing to an answer.

## Standard toolchain
*(ranked by how many write-ups in this category mention each one)*

- [wayback](https://web.archive.org/) — mentioned in 65 write-ups
- [shodan](https://www.shodan.io/) — mentioned in 47 write-ups
- [exiftool](https://exiftool.org/) — mentioned in 39 write-ups
- [sherlock](https://github.com/sherlock-project/sherlock) — mentioned in 25 write-ups
- [maltego](https://www.maltego.com/) — mentioned in 13 write-ups
- [theharvester](https://github.com/laramies/theHarvester) — mentioned in 13 write-ups

## Representative write-ups (permissively licensed)
- [osint-collector — agents](https://github.com/0xSteph/pentest-ai-agents/blob/e5d7aa02c4c0c29a90e4789034b45e0cb7488e89/agents/osint-collector.md)
- [Source: https://github.com/Tacosint/Write-up_Hunt_AEGE_2022](https://huggingface.co/datasets/bouddah/osint-ctf-corpus-fr)
- [secret-hunting — techniques](https://github.com/Encod3d-Sec/TORCH/blob/d21b6c94982cec09c88ae9c0e98f4e3865de7148/wiki/techniques/osint/secret-hunting.md)
- [Deep Threats — Write-up officiel (PDF)](https://huggingface.co/datasets/bouddah/osint-ctf-corpus-fr)

## Events well-represented here
L3akCTF2026-public, boroCTF 2026, 0xV01D CTF 2026 V2, DawgCTF 2026, SEETF 2022, Content Creators Club CTF, UMDCTF 2022

## Find more like the challenge in front of you
```bash
python tools/ctf_recall.py "<paste the challenge prompt / notable strings>" --category osint -k 8
```

> Scope: for authorized CTF practice, learning, and defensive research. Respect each linked write-up's license before reusing its text.
