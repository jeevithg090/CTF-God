---
name: ctf-ai
description: >-
  Use for CTF AI / ML / LLM challenges: prompt-injection, model/weight extraction, and ML-pipeline challenges.
---

# AI / ML / LLM

*781 write-ups in the dataset, 2018–2026. This skill orients you and points at real past write-ups; the depth lives in those links and in `tools/ctf_recall.py`.*

## First moves (triage)
1. Probe the model's instruction boundary and any tools it can call.
2. For pipeline tasks, look at how inputs are (de)serialized and where untrusted data is trusted.
3. Treat an LLM guardrail as a filter to characterize, then route around with allowed inputs.

## Representative write-ups (permissively licensed)
- [ai-data-security — specialized](https://github.com/Netw0rkNoob/VulnClaw/blob/0b34878f84b089b21fcf85ecd445315f14df0672/vulnclaw/skills/specialized/ai-mcp-security/references/ai-data-security.md)
- [adversarial-ml — Global Cyber Skills Benchmark CTF 2025: Operation Blackout](https://github.com/ljagiello/ctf-skills/blob/e79be2925d1612e8a97070d6201e300286672370/ctf-ai-ml/adversarial-ml.md)
- [RESULTS — opensanctions-pairs](https://github.com/moov-io/watchman/blob/86ed83f3480489d2a7df797739c6e9d48a952ce3/research/opensanctions-pairs/RESULTS.md)
- [Coalition-for-Secure-AI-CoSAI-Risk-Map](https://github.com/The-Art-of-Hacking/h4cker/blob/131f5089c5540ebf8d22f567952ddacd957d2d1b/ai/ai-security/Coalition-for-Secure-AI-CoSAI-Risk-Map.md)
- [llm-redteam — agents](https://github.com/0xSteph/pentest-ai-agents/blob/e5d7aa02c4c0c29a90e4789034b45e0cb7488e89/agents/llm-redteam.md)

## Events well-represented here
Machine_Learning_CTF_Challenges, CTF-notes, niteCTF 2025

## Find more like the challenge in front of you
```bash
python tools/ctf_recall.py "<paste the challenge prompt / notable strings>" --category ai -k 8
```

> Scope: for authorized CTF practice, learning, and defensive research. Respect each linked write-up's license before reusing its text.
