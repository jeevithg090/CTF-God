---
name: ctf-web
description: >-
  Use when a CTF challenge is a web app or API and the goal is to reach data or functionality you shouldn't — injection, access-control, SSRF, deserialization, or client-side bug classes.
---

# Web exploitation (web)

*10,834 write-ups in the dataset, 1999–2026. This skill orients you and points at real past write-ups; the depth lives in those links and in `tools/ctf_recall.py`.*

## First moves (triage)
1. Map the app: routes, parameters, auth, and the stack (headers, cookies, errors, framework fingerprints).
2. Read the source if it's provided — most CTF web is white-box; find where user input reaches a sink.
3. Proxy traffic through Burp (or `curl`) so every request is editable and repeatable.

## Common challenge archetypes
- Injection families: SQL/NoSQL, command, template (SSTI), and header/CRLF.
- Access control: IDOR, forced browsing, broken JWT/session handling.
- SSRF and request forgery reaching internal services or metadata endpoints.
- Insecure deserialization / object injection (language-specific).
- File inclusion / path traversal / upload handling.
- Client-side: XSS, prototype pollution, DOM-clobbering, CSP gaps.

## How solvers usually work
- Confirm the sink and a minimal trigger before building the full chain.
- Automate repetitive probing with `ffuf`/`gobuster` for content, parameters and vhosts.
- For auth tokens, inspect and tamper with `jwt_tool`; for DBs, reach for `sqlmap` only after manual confirmation.

## Standard toolchain
*(ranked by how many write-ups in this category mention each one)*

- [curl](https://curl.se/) — mentioned in 1,711 write-ups
- [burp](https://portswigger.net/burp) — mentioned in 1,223 write-ups
- [sqlmap](https://sqlmap.org/) — mentioned in 394 write-ups
- [ffuf](https://github.com/ffuf/ffuf) — mentioned in 305 write-ups
- [gobuster](https://github.com/OJ/gobuster) — mentioned in 282 write-ups
- [nuclei](https://github.com/projectdiscovery/nuclei) — mentioned in 115 write-ups
- [nikto](https://github.com/sullo/nikto) — mentioned in 77 write-ups
- [jwt_tool](https://github.com/ticarpi/jwt_tool) — mentioned in 69 write-ups
- [wfuzz](https://github.com/xmendez/wfuzz) — mentioned in 66 write-ups
- [postman](https://www.postman.com/) — mentioned in 41 write-ups

## Representative write-ups (permissively licensed)
- [metasploitable2 — vulnlabs](https://github.com/jusot99/jusotlabs/blob/66fbfbf92d2d1cc7e6f8c361e96955e872074987/writeups/vulnlabs/metasploitable2.md)
- [darkzeroreturns — hard](https://github.com/jameskaois/ctf-writeups/blob/66088bfcfb72e8fb6de2463365141f645f8963e0/hackthebox/machines/windows/hard/darkzeroreturns.md)
- [OWASP Top 10 Desktop AppSec (2021) — Thick Client Security](https://github.com/GTekSD/SUASS/blob/705a20c87a9c5a0acf866cb48a3667ec5ef01c15/Thick Client Security/OWASP Top 10 Desktop AppSec (2021).md)
- [client-side — Global Cyber Skills Benchmark CTF 2025: Operation Blackout](https://github.com/ljagiello/ctf-skills/blob/e79be2925d1612e8a97070d6201e300286672370/ctf-web/client-side.md)
- [attack-paths — HTB Business CTF 2024: The Vault Of Hope](https://github.com/momenbasel/htb-writeups/blob/a3a1efa73e3a935bc423941ac622fde48475b6c6/attack-paths.md)

## Events well-represented here
welcome-ctf-2021, HackTheBox, NoobCTF 0x1, picoCTF 2018

## Find more like the challenge in front of you
```bash
python tools/ctf_recall.py "<paste the challenge prompt / notable strings>" --category web -k 8
```

> Scope: for authorized CTF practice, learning, and defensive research. Respect each linked write-up's license before reusing its text.
