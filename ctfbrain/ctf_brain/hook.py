"""Claude Code UserPromptSubmit hook: inject a grounded CTF brief before the model thinks.

Claude Code runs this on every prompt and passes a JSON event on stdin. When the prompt looks like a
CTF challenge, we print a short brief (category, techniques, tools, closest write-ups with links) to
stdout, which Claude Code adds to the model's context. Otherwise we print nothing and exit 0, so
non-CTF prompts are untouched.

To stay fast, the heavy work goes through a warm local daemon (see daemon.py) over a unix socket;
if the daemon isn't running we fall back to an in-process call.

Wire it up (per project or user settings.json):
  {"hooks": {"UserPromptSubmit": [{"hooks": [
    {"type": "command", "command": "python3 -m ctf_brain.hook"}]}]}}
"""
from __future__ import annotations

import json
import os
import re
import sys
import time

# Gate: only fire when the prompt really looks like CTF work, so we don't add noise or latency to
# ordinary prompts. Needs either an explicit cue or a flag-format string.
_CUES = re.compile(r"\b(ctf|capture the flag|writeup|write-up|pwn|reverse engineer|rev|crypto|"
                   r"stego|forensics|exploit|binary exploit|nc \S+ \d{2,5}|flag\{|picoctf|htb|"
                   r"challenge|cipher|decrypt|rop|shellcode|sqli|xss|ssti|jwt|pcap|disassembl)\b", re.I)
_FLAGFMT = re.compile(r"\b[A-Za-z0-9_]{2,20}\{[^}\n]{1,120}\}")
_STRONG = re.compile(r"\b(ctf|capture the flag|pwn|pyjail|ret2|rop chain|shellcode|padding oracle|"
                     r"ghidra|pwntools|binwalk|steghide|picoctf)\b", re.I)
# Concrete challenge material: a remote service, a file to analyse, or pasted code / data.
_MATERIAL = re.compile(r"\bnc \S+ \d{2,5}\b|```|\.(?:elf|exe|bin|pcapng?|apk|py|c|sage|png|jpe?g|wav|zip|"
                       r"vmem|raw|img|sol|js|php)\b|\b0x[0-9a-f]{4,}\b|\bhttps?://\S+:\d{2,5}", re.I)
# Talk about building this tooling itself (training, notebooks, the skill pack) is not a challenge.
_META = re.compile(r"\b(train(?:ing)?|kaggle|notebook|dataset|skill ?pack|skills?\b|runtime|install|hook|"
                   r"hugging ?face|crawler|snapshot|ctf.?brain)\b", re.I)
_REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>|<[a-z_-]+>.*?</[a-z_-]+>", re.S | re.I)


def _looks_like_ctf(text: str) -> bool:
    text = _REMINDER.sub(" ", text or "").strip()     # ignore context the client attaches to the prompt
    if len(text) < 30:
        return False
    if _FLAGFMT.search(text):
        return True
    material = bool(_MATERIAL.search(text))
    if _META.search(text) and not material:
        return False                                 # e.g. "start the ctf training run"
    cues = set(m.group(0).lower() for m in _CUES.finditer(text))
    if _STRONG.search(text):
        return material or len(cues) >= 2 or len(text) >= 120
    # otherwise require at least two weaker cues, to avoid firing on a stray word like "challenge"
    return len(cues) >= 2 and (material or len(text) >= 80)


def _via_daemon(text: str) -> str | None:
    try:
        from .daemon import query as dq
        return dq({"op": "brief", "text": text, "k": 6}, timeout=3.0)
    except Exception:
        return None


def _ensure_daemon() -> None:
    """If the warm daemon isn't up, start it in the background (detached) so the NEXT CTF prompt is fast.
    This prompt is still served in-process. Best-effort and silent: a hook must never break the prompt,
    and we spawn at most once per minute so a slow-to-start daemon doesn't trigger a spawn storm."""
    try:
        import subprocess

        from .daemon import SOCK, query
        if SOCK.exists():
            if query({"op": "ping"}, timeout=0.6) == "pong":
                return                        # a healthy daemon is already up
            try:
                SOCK.unlink()                 # stale socket from a dead daemon: clear it so we can respawn
            except OSError:
                pass
        marker = SOCK.parent / ".daemon-spawn"
        marker.parent.mkdir(parents=True, exist_ok=True)
        now = time.time()
        # don't respawn while a start is in flight: a cold load of the multi-GB brain can take a few
        # minutes before the socket appears, and two daemons would race to bind it.
        if marker.exists() and now - marker.stat().st_mtime < 300:
            return
        marker.write_text(str(now))
        subprocess.Popen([sys.executable, "-m", "ctf_brain.daemon", "start"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         stdin=subprocess.DEVNULL, start_new_session=True)
    except Exception:
        pass


def _in_process(text: str) -> str | None:
    try:
        from . import format as F
        from .core import get_brain
        return F.fmt_brief(text, get_brain().brief(text, k=6), 6)
    except Exception as e:  # noqa: BLE001 — a hook must never break the prompt
        if os.environ.get("CTF_BRAIN_HOOK_DEBUG"):
            return f"<!-- ctf-brain hook error: {e} -->"
        return None


def main():
    if "--warm" in sys.argv[1:]:
        _ensure_daemon()          # SessionStart hook: start/revive the daemon so the first CTF prompt is fast
        return
    raw = sys.stdin.read() if not sys.stdin.isatty() else ""
    text = ""
    try:
        evt = json.loads(raw) if raw.strip() else {}
        text = evt.get("prompt") or evt.get("user_prompt") or evt.get("message") or ""
    except Exception:
        text = raw
    if not _looks_like_ctf(text):
        return  # silent, exit 0

    out = _via_daemon(text)
    if out is None:
        _ensure_daemon()            # warm it for next time; serve this one in-process
        out = _in_process(text)
    if out:
        # UserPromptSubmit stdout is injected as additional context for the model.
        print(out)


if __name__ == "__main__":
    main()
