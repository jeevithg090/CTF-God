# AGENTS.md — CTF toolkit

This repo is a CTF assistant toolkit distilled from ~88,000 public CTF write-ups. Any coding
agent (Claude Code, Cursor, Codex, …) working on a Capture-The-Flag challenge here should:

1. **Pick the category** and read its playbook in `skills/ctf-<category>/SKILL.md`
   (pwn, rev, web, crypto, forensics, stego, osint, misc, ppc, cloud, ai, pentest, mobile,
   hardware, blockchain, game). Start from `skills/ctf/SKILL.md` if unsure.
2. **Recall similar past solves.** Prefer **CTF Brain** if installed — a fine-tuned semantic model
   over ~900k write-ups that also predicts category/techniques/tools; call `ctf_brief` (MCP) or
   `ctf-brain brief "<prompt>"` first, then `ctf_fetch`/`ctf-brain fetch <doc_id>` the closest 2–3.
   Fallback (no setup): `python tools/ctf_recall.py "<challenge prompt + notable strings>" --category <cat> -k 8`.
   Treat every hit as a lead to verify, not an answer.
3. **Set up tools** via `skills/ctf-toolchain/SKILL.md` if the standard CTF tools aren't present.
4. **Work the loop:** triage → recall → reproduce locally → one hypothesis → test with a real
   tool → read the output → repeat.

Scope: for **authorized** CTF competitions, personal practice ranges, coursework, and defensive
research only. Each referenced write-up keeps its own license — respect it before reusing text or
code, and don't point these techniques at systems you aren't authorized to test.
