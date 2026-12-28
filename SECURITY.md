# Security

## Report a vulnerability

Use [private vulnerability reporting](https://github.com/jeevithg090/CTF-God/security/advisories/new). Please do not
open a public issue. Only the latest version on `main` gets fixes.

Useful reports include:

- write-up text that gets past the filter in `ctfbrain/ctf_brain/safety.py` and steers an agent
- anything that leaks a token or runs code from crawled content
- problems in `ctfbrain/install.sh`, the daemon socket or the Claude Code hook

## What the filter does and does not do

Write-ups come from strangers. The runtime normalizes the text and removes lines that look like instructions to
an AI or attempts to steal secrets. That lowers the risk but does not remove it. Run agents that read write-ups
with limited permissions, and never run code from a write-up on a machine you care about.
