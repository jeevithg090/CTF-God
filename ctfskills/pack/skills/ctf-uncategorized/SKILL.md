---
name: ctf-uncategorized
description: >-
  Use for CTF General / uncategorized challenges: write-ups the pipeline couldn't confidently label — a broad mix across every category.
---

# General / uncategorized

*39,240 write-ups in the dataset, 1996–2026. This skill orients you and points at real past write-ups; the depth lives in those links and in `tools/ctf_recall.py`.*

## First moves (triage)
1. Use `ctf_recall.py` to pull the closest past write-ups for the specific challenge in front of you.
2. Fall back to the category skills once you've identified the challenge type.

## Events well-represented here
NoobCTF 0x1, HackTheBox, TryHackMe

## Find more like the challenge in front of you
```bash
python tools/ctf_recall.py "<paste the challenge prompt / notable strings>" --category uncategorized -k 8
```

> Scope: for authorized CTF practice, learning, and defensive research. Respect each linked write-up's license before reusing its text.
