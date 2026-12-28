"""Normalize free-form tags / directory names into a fixed category vocabulary."""
from __future__ import annotations

import re
import unicodedata

# canonical category -> aliases seen in CTFtime tags and repo directory names
CATEGORY_ALIASES: dict[str, list[str]] = {
    "pwn": ["pwn", "pwnable", "pwnables", "exploit", "exploitation", "binary", "binary-exploitation",
            "bin", "binexp", "heap", "rop", "kernel", "kernel-pwn", "sandbox", "jail-pwn", "exp"],
    "rev": ["rev", "re", "reverse", "reversing", "reverse-engineering", "reverseengineering",
            "reversing-engineering", "crackme", "keygen", "rev-engineering", "decompile", "vm"],
    "web": ["web", "webapp", "web-exploitation", "web-security", "xss", "sqli", "ssrf", "ssti",
            "csrf", "lfi", "rce-web", "php", "nodejs", "client-side", "browser"],
    "crypto": ["crypto", "cryptography", "cryptanalysis", "rsa", "aes", "ecc", "lattice",
               "cipher", "ciphers", "hash", "classical-crypto"],
    "forensics": ["forensics", "forensic", "dfir", "memory-forensics", "disk-forensics", "pcap",
                  "network", "networking", "network-forensics", "incident-response", "log-analysis"],
    "stego": ["stego", "steganography", "steg", "stegano"],
    "misc": ["misc", "miscellaneous", "trivia", "sanity", "sanity-check", "welcome", "jail",
             "pyjail", "python-jail", "bash-jail", "escape", "other", "fun", "survey", "feedback",
             "esoteric", "esolang"],
    "osint": ["osint", "recon", "geoint", "open-source-intelligence", "socmint"],
    "blockchain": ["blockchain", "smart-contract", "smart-contracts", "solidity", "ethereum",
                   "web3", "evm", "defi", "solana", "move"],
    "hardware": ["hardware", "hw", "embedded", "iot", "firmware", "rf", "radio", "sdr",
                 "signal", "fpga", "side-channel", "sidechannel", "can-bus", "ics", "scada"],
    "mobile": ["mobile", "android", "ios", "apk"],
    "ppc": ["ppc", "programming", "coding", "algorithm", "algorithms", "scripting", "code"],
    "ai": ["ai", "ml", "machine-learning", "llm", "prompt-injection", "ai-security", "adversarial-ml"],
    # not "docker"/"container": in challenge repos those folders hold deployment files, not cloud tasks
    "cloud": ["cloud", "aws", "gcp", "azure", "k8s", "kubernetes"],
    "game": ["game", "game-hacking", "gamehacking"],
    "pentest": ["pentest", "boot2root", "privesc", "privilege-escalation", "active-directory", "ad",
                "red-team", "machine", "box"],
}

_ALIAS_TO_CAT: dict[str, str] = {}
for _cat, _aliases in CATEGORY_ALIASES.items():
    for _a in _aliases + [_cat]:
        _ALIAS_TO_CAT[_a] = _cat

# directory names that are *not* categories even if they look like tags
_NOT_CAT = {"writeup", "writeups", "ctf", "solution", "solutions", "src", "files", "challenge",
            "challenges", "dist", "public", "attachments", "images", "img", "assets"}


def norm_token(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().strip()
    s = re.sub(r"[\s_]+", "-", s)
    s = re.sub(r"[^a-z0-9\-]", "", s)
    return s.strip("-")


def category_of(token: str) -> str | None:
    t = norm_token(token)
    if not t or t in _NOT_CAT:
        return None
    if t in _ALIAS_TO_CAT:
        return _ALIAS_TO_CAT[t]
    # numbered or suffixed dirs such as "pwn-200", "web_100", "01-crypto", "crypto-challenges"
    for part in re.split(r"-", t):
        if part in _ALIAS_TO_CAT and part not in {"re", "ad", "hw", "code", "box", "vm", "exp"}:
            return _ALIAS_TO_CAT[part]
    return None


def category_from_tags(tags: list[str]) -> str | None:
    votes: dict[str, int] = {}
    for t in tags:
        c = category_of(t)
        if c:
            votes[c] = votes.get(c, 0) + 1
    if not votes:
        return None
    # prefer the most specific (non-misc) label when tied
    return sorted(votes.items(), key=lambda kv: (-kv[1], kv[0] == "misc"))[0][0]


# Content signals: strong, distinctive phrases per category. A doc with no directory-level
# category is assigned the category with the most keyword hits (needs >=2 to avoid noise).
CONTENT_SIGNALS: dict[str, list[str]] = {
    "pwn": ["buffer overflow", "ret2", "rop chain", "ropchain", "one_gadget", "libc base",
            "tcache", "fastbin", "unsorted bin", "got overwrite", "pwntools", "shellcode",
            "stack canary", "format string", "use-after-free", "heap overflow", "gef", "pwndbg",
            "p64(", "recvuntil", "system(\"/bin/sh", "__free_hook", "__malloc_hook", "srop"],
    "rev": ["disassembl", "decompil", "ghidra", "ida pro", "angr", "radare2", "binary ninja",
            "reverse engineer", "control flow", "deobfuscat", "vmprotect", "upx", "anti-debug",
            ".text:", "sub_40", "idapython"],
    "web": ["sql injection", "sqli", "xss", "cross-site", "ssrf", "ssti", "lfi", "rfi",
            "csrf", "prototype pollution", "burp suite", "jwt", "x-forwarded-for", "php filter",
            "deserializ", "command injection", "/etc/passwd", "cookie", "csp bypass", "graphql"],
    "crypto": ["rsa", "aes", "ecb", "cbc", "ecc", "elliptic curve", "discrete log", "lll",
               "lattice", "modular inverse", "chinese remainder", "crt", "factoriz", "sage",
               "nonce reuse", "pohlig", "coppersmith", "diffie-hellman", "padding oracle",
               "xor key", "frequency analysis", "wiener"],
    "forensics": ["wireshark", "pcap", "volatility", "memory dump", "file carving", "foremost",
                  "binwalk", "exiftool", "autopsy", "ntfs", "mft", "registry hive", "strings -",
                  "network traffic", "tshark", "usb traffic", "disk image"],
    "stego": ["steghide", "zsteg", "least significant bit", "lsb", "stegsolve", "spectrogram",
              "hidden message", "exif", "outguess", "stegano"],
    "osint": ["google dork", "reverse image", "geolocation", "shodan", "wayback machine",
              "social media", "metadata reveal", "satellite", "exif gps"],
    "blockchain": ["solidity", "smart contract", "ethereum", "reentrancy", "web3", "evm",
                   "etherscan", "metamask", "0x deploy", "gas limit", "selfdestruct"],
    "hardware": ["logic analyzer", "sdr", "gnuradio", "uart", "jtag", "spi flash", "firmware dump",
                 "oscilloscope", "side channel", "power analysis", "verilog", "fpga", "i2c"],
    "mobile": ["apktool", "smali", "android manifest", "frida", "jadx", "dex", ".apk", "objection"],
    "ai": ["prompt injection", "jailbreak the", "system prompt", "llm", "adversarial example",
           "model weights", "embedding", "gradient", "tensorflow", "pytorch", "pickle"],
}
_SIG_FLAT = [(c, kw) for c, kws in CONTENT_SIGNALS.items() for kw in kws]


def category_from_content(text: str, min_hits: int = 2) -> str | None:
    if not text:
        return None
    low = text[:12000].lower()
    votes: dict[str, int] = {}
    for cat, kw in _SIG_FLAT:
        if kw in low:
            votes[cat] = votes.get(cat, 0) + 1
    if not votes:
        return None
    best, n = max(votes.items(), key=lambda kv: kv[1])
    return best if n >= min_hits else None


_YEAR_RE = re.compile(r"(?<!\d)(20[0-3]\d|199\d)(?!\d)")


def year_of(*texts: str | None) -> int | None:
    for t in texts:
        if not t:
            continue
        m = _YEAR_RE.findall(t)
        if m:
            y = int(m[-1])
            if 1996 <= y <= 2035:
                return y
    return None


def slugify(s: str | None, maxlen: int = 80) -> str:
    if not s:
        return "_unknown"
    t = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    return (t[:maxlen].rstrip("-")) or "_unknown"
