---
name: ctf-game
description: >-
  Use for CTF Game hacking challenges: memory manipulation, client-side logic, and bot/automation challenges.
---

# Game hacking

*253 write-ups in the dataset, 2014–2026. This skill orients you and points at real past write-ups; the depth lives in those links and in `tools/ctf_recall.py`.*

## First moves (triage)
1. Separate client-trusted logic from server-enforced rules; the bug is usually in what the client is trusted to report.
2. Inspect memory/state and the client-server protocol.
3. Automate inputs where a human can't act fast or precisely enough.

## Representative write-ups (permissively licensed)
- [guessing-game — Pragyan CTF 2021](https://github.com/onealmond/hacking-lab/blob/631e615944add02db3c2afef47bf1de7171eb065/pragyan-2021/guessing-game/writeup.md)

## Events well-represented here
SekaiCTF 2026, CCCamp 2023, CrewCTF 2024, 1337UP LIVE CTF, NoobCTF 0x1, CSAW-Quals, RedHat CTF, Internetwache CTF 2016

## Find more like the challenge in front of you
```bash
python tools/ctf_recall.py "<paste the challenge prompt / notable strings>" --category game -k 8
```

> Scope: for authorized CTF practice, learning, and defensive research. Respect each linked write-up's license before reusing its text.
