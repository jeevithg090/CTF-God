---
name: ctf-cloud
description: >-
  Use for CTF Cloud challenges: misconfigured AWS/GCP/Azure, Kubernetes, and container challenges.
---

# Cloud

*1,171 write-ups in the dataset, 2015–2026. This skill orients you and points at real past write-ups; the depth lives in those links and in `tools/ctf_recall.py`.*

## First moves (triage)
1. Enumerate the identity and permissions you start with (keys, tokens, metadata endpoints).
2. Map reachable services and look for a permission or trust misconfiguration to pivot through.
3. Use the provider's own CLI/SDK with the given credentials rather than ad-hoc requests.

## Representative write-ups (permissively licensed)
- [Kubernetes](https://github.com/GTekSD/SUASS/blob/705a20c87a9c5a0acf866cb48a3667ec5ef01c15/Cloud Security/kubernetes/Kubernetes.md)

## Events well-represented here
Content Creators Club CTF, Boston Key Party CTF 2017, CTF-notes, R3CTF 2026, business-ctf-2025

## Find more like the challenge in front of you
```bash
python tools/ctf_recall.py "<paste the challenge prompt / notable strings>" --category cloud -k 8
```

> Scope: for authorized CTF practice, learning, and defensive research. Respect each linked write-up's license before reusing its text.
