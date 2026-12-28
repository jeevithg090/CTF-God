---
name: ctf
description: >-
  Use for any Capture-The-Flag challenge or security wargame (pwn, reverse engineering, web,
  crypto, forensics, stego, OSINT, misc, blockchain, mobile, hardware, cloud, and more). Routes
  to the right category skill and to a retrieval tool over 88k past write-ups. For authorized CTF
  practice, learning, and defensive security research.
---

# CTF router

A toolkit distilled from ~88,000 public CTF write-ups. It helps you **recognize the challenge
type, reach for the standard tools, and find the closest past solves** — it does not hand you an
exploit. The depth is in the linked write-ups and in the retrieval tool.

## How to use this

1. **Identify the category** from what the challenge gives you, then open that skill:

   | You're given… | Category skill |
   |---|---|
   | a binary + a remote `nc` service | `ctf-pwn` |
   | a compiled/obfuscated program to understand | `ctf-rev` |
   | a web app or API | `ctf-web` |
   | a cipher, keys, or math | `ctf-crypto` |
   | a pcap / memory / disk image / file to carve | `ctf-forensics` |
   | an image/audio/video hiding data | `ctf-stego` |
   | a photo/handle/clue to find real-world info | `ctf-osint` |
   | a smart contract + RPC | `ctf-blockchain` |
   | an APK/IPA | `ctf-mobile` |
   | firmware / an RF or logic capture | `ctf-hardware` |
   | a jail/escape, esolang, or odd puzzle | `ctf-misc` |
   | an algorithm/automation gate | `ctf-ppc` |
   | AWS/GCP/Azure/k8s misconfig | `ctf-cloud` |
   | prompt-injection / ML pipeline | `ctf-ai` |
   | a full machine to root | `ctf-pentest` |
   | not sure | `ctf-uncategorized`, then recall ↓ |

2. **Pull the closest past write-ups** for the specific challenge:

   **Preferred — CTF Brain** (if installed: the `ctf_brief`/`ctf_search` MCP tools, or the
   `ctf-brain` CLI). It's a fine-tuned semantic model over ~900k write-ups that also predicts the
   category, likely techniques and tools:
   ```bash
   ctf-brain brief "<challenge prompt + notable strings/filenames>"
   ```
   Start every challenge with `ctf_brief`. Then read the 2–3 closest write-ups in full
   (`ctf-brain fetch <doc_id>` or the `ctf_fetch` tool) before acting, and cite their doc_ids.

   **Fallback — keyword recall** (always available, no model download):
   ```bash
   python tools/ctf_recall.py "<challenge prompt + any notable strings/filenames>" --category <cat> -k 8
   ```
   Paste real signal — error messages, unusual function names, the cipher's parameters, a protocol
   name. Both rank real write-ups and print links + snippets. Treat every hit as a lead to verify,
   not an answer.

3. **Set up the tools** once per environment with `ctf-toolchain` if the standard CTF tools
   (pwntools, Ghidra, SageMath, Wireshark, …) aren't installed.

## The universal loop

Triage (what is this?) → recall (who solved something like it?) → reproduce locally →
form one hypothesis → test it with a tool → read the output → repeat. Most CTF progress is a
tight run-observe-adjust loop against real tools, not one-shot reasoning.

## Scope

For authorized CTF competitions, personal practice ranges, coursework, and defensive research.
Each linked write-up keeps its own license — respect it before reusing text or code. Don't point
these techniques at systems you aren't authorized to test.
