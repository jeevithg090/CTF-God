"""Categories, a named-technique taxonomy, and the tool lexicon.

Technique and tool labels are *weak*: we assign them by matching patterns over a write-up's full
text. That is noisy per-document but fine in aggregate for training multi-label heads, and it gives
the runtime a fixed, interpretable label space ("this looks like RSA + Coppersmith; solvers reached
for sagemath"). No label here is a claim that a technique is correct for a challenge — only that the
write-up's text mentions it.

Everything is lower-cased before matching. A pattern is a compiled regex; `\b` word boundaries keep
short tokens (e.g. "ssrf", "lfi") from firing inside longer words.
"""
from __future__ import annotations

import re

# 16 categories, matching ctfscrape/classify.py and the skill pack.
CATEGORIES = ["pwn", "rev", "web", "crypto", "forensics", "stego", "osint", "misc",
              "ppc", "blockchain", "hardware", "mobile", "ai", "cloud", "game", "pentest"]
CATEGORY_SET = set(CATEGORIES)

# Named techniques grouped by the category they most belong to (the grouping is only for
# readability; a head predicts all of them as a flat multi-label space). Each entry is
# (label, regex-source). Keep labels short and stable: the runtime surfaces them verbatim.
_TECHNIQUES: dict[str, list[tuple[str, str]]] = {
    "crypto": [
        ("rsa", r"\brsa\b"),
        ("rsa-small-e", r"small (public )?exponent|\be ?= ?3\b|cube root"),
        ("rsa-common-modulus", r"common modulus"),
        ("rsa-wiener", r"wiener|continued fraction"),
        ("rsa-coppersmith", r"coppersmith|known high bits|stereotyped message|partial key"),
        ("rsa-fermat", r"fermat.{0,20}factor|close primes"),
        ("rsa-hastad", r"h[aå]stad|broadcast"),
        ("factordb", r"factordb"),
        ("discrete-log", r"discrete log|\bdlp\b|pohlig|baby.?step"),
        ("ecc", r"elliptic curve|\becc\b|\becdsa\b|secp256|montgomery curve"),
        ("ecdsa-nonce-reuse", r"nonce reuse|repeated (k|nonce)|biased nonce|lattice attack.{0,15}ecdsa"),
        ("aes-ecb", r"\becb\b|ecb mode|byte.?at.?a.?time"),
        ("aes-cbc", r"\bcbc\b|cbc mode"),
        ("padding-oracle", r"padding oracle"),
        ("bit-flipping", r"bit.?flip|cbc bit"),
        ("ctr-nonce-reuse", r"\bctr\b.{0,20}(reuse|nonce)|keystream reuse|many.?time pad"),
        ("xor", r"\bxor\b|single.?byte|repeating.?key"),
        ("lcg", r"\blcg\b|linear congruential"),
        ("prng", r"\bprng\b|mersenne|mt19937|random.?predict|randcrack"),
        ("lattice", r"lattice|\blll\b|\bcvp\b|\bsvp\b|babai"),
        ("hash-length-extension", r"length extension|hashpump"),
        ("hash-collision", r"hash collision|md5 collision"),
        ("classical-cipher", r"vigen[eè]re|substitution cipher|caesar|rot13|rail fence|playfair|affine cipher"),
        ("encoding", r"base64|base32|base58|base85|hex decode|ascii85|rot47"),
    ],
    "pwn": [
        ("buffer-overflow", r"buffer overflow|stack overflow|\bbof\b|smash the stack"),
        ("ret2win", r"ret2win|ret.?to.?win"),
        ("ret2libc", r"ret2libc|ret.?to.?libc"),
        ("rop", r"\brop\b|return oriented|rop chain|gadget"),
        ("ret2csu", r"ret2csu|__libc_csu"),
        ("srop", r"\bsrop\b|sigreturn"),
        ("format-string", r"format string|%n\b|fmtstr|%p%p"),
        ("got-overwrite", r"\bgot\b overwrite|got.?plt|overwrite got"),
        ("heap", r"\bheap\b|malloc|free chunk|glibc heap"),
        ("use-after-free", r"use.?after.?free|\buaf\b"),
        ("double-free", r"double free"),
        ("tcache", r"tcache"),
        ("fastbin", r"fastbin|fast bin"),
        ("unsorted-bin", r"unsorted bin|unlink"),
        ("house-of", r"house of (force|spirit|einherjar|orange|lore|botcake|rabbit)"),
        ("tcache-poisoning", r"tcache poison"),
        ("integer-overflow", r"integer overflow|integer underflow|signedness"),
        ("off-by-one", r"off.?by.?one|null byte overflow|poison null"),
        ("stack-canary-leak", r"canary|stack cookie"),
        ("aslr-bypass", r"\baslr\b|pie bypass|leak libc|libc base"),
        ("shellcode", r"shellcode|execve.{0,10}/bin/sh|\\x90\\x90"),
        ("one-gadget", r"one.?gadget|onegadget"),
        ("sandbox-seccomp", r"seccomp|sandbox escape|\borw\b|open.?read.?write"),
    ],
    "web": [
        ("sqli", r"\bsqli\b|sql injection|union select|' or '1"),
        ("blind-sqli", r"blind sql|boolean.?based|time.?based sql"),
        ("nosql-injection", r"nosql injection|\$ne\b|\$gt\b|mongo injection"),
        ("xss", r"\bxss\b|cross.?site script|<script>|onerror="),
        ("csrf", r"\bcsrf\b|cross.?site request"),
        ("ssrf", r"\bssrf\b|server.?side request"),
        ("ssti", r"\bssti\b|template injection|\{\{7\*7\}\}|jinja2?"),
        ("lfi", r"\blfi\b|local file inclusion|\.\./\.\.|path traversal|directory traversal"),
        ("rfi", r"\brfi\b|remote file inclusion"),
        ("xxe", r"\bxxe\b|xml external|<!entity|doctype"),
        ("command-injection", r"command injection|\bos command|\brce\b|shell_exec|; ?cat "),
        ("deserialization", r"deserial|insecure deserialization|pickle|__reduce__|unserialize|ysoserial"),
        ("jwt", r"\bjwt\b|json web token|alg.?none|jwt_tool"),
        ("idor", r"\bidor\b|insecure direct object"),
        ("auth-bypass", r"auth(entication)? bypass|login bypass|broken access"),
        ("prototype-pollution", r"prototype pollution|__proto__|constructor.prototype"),
        ("race-condition", r"race condition|toctou"),
        ("php-tricks", r"php.{0,10}(type juggl|loose compar|wrapper|filter chain)|== ?0|magic hash"),
        ("graphql", r"graphql|introspection query|__schema"),
        ("open-redirect", r"open redirect"),
        ("cors-misconfig", r"cors misconfig|access-control-allow-origin"),
        ("request-smuggling", r"request smuggling|\bcl\.te\b|\bte\.cl\b"),
        ("cache-poisoning", r"cache poisoning|cache deception"),
    ],
    "rev": [
        ("disassembly", r"disassembl|objdump|\bida\b|ghidra|decompil"),
        ("anti-debug", r"anti.?debug|ptrace|isdebuggerpresent"),
        ("packed-binary", r"\bupx\b|packed|unpack"),
        ("vm-obfuscation", r"virtual machine|\bvm\b based|custom bytecode|opcode handler"),
        ("symbolic-execution", r"angr|symbolic execution|z3|claripy|constraint solv"),
        ("crackme", r"crackme|keygen|serial|license check|flag check"),
        ("dotnet-reversing", r"dnspy|\.net reversing|ilspy|il code"),
        ("android-smali", r"smali|apktool|dex2jar"),
        ("wasm", r"\bwasm\b|webassembly|wat2wasm"),
        ("obfuscation", r"obfuscat|control flow flatten|opaque predicate"),
        ("emulation", r"unicorn|qemu user|emulat"),
    ],
    "forensics": [
        ("pcap", r"\bpcap\b|wireshark|tshark|network capture|follow.{0,5}stream"),
        ("usb-pcap", r"usb.{0,10}(pcap|hid|keystroke)|usbpcap"),
        ("memory-forensics", r"volatility|memory dump|\bvmem\b|memory image|lime format"),
        ("disk-forensics", r"disk image|autopsy|sleuthkit|\bext4\b|\bntfs\b|file system forensic"),
        ("file-carving", r"carve|foremost|scalpel|photorec|binwalk"),
        ("file-recovery", r"deleted file|recover|slack space"),
        ("log-analysis", r"log analysis|access.?log|auth.?log|siem"),
        ("office-macro", r"macro|vba|olevba|oletools|xlm"),
        ("git-forensics", r"git log|\.git|git history|commit history"),
        ("steganography-fs", r"\bntfs\b stream|alternate data stream"),
    ],
    "stego": [
        ("lsb", r"\blsb\b|least significant bit|bit plane"),
        ("stegsolve", r"stegsolve|zsteg|aperisolve"),
        ("steghide", r"steghide|outguess|stegseek"),
        ("spectrogram", r"spectrogram|sonic visual|audacity|audio stego"),
        ("exif-metadata", r"\bexif\b|exiftool|metadata"),
        ("appended-data", r"appended|after the (png|jpg|image)|trailing data|magic byte"),
        ("qr-code", r"\bqr code\b|qrcode|aztec|datamatrix"),
        ("polyglot", r"polyglot"),
        ("color-channel", r"color channel|alpha channel|rgb plane"),
    ],
    "misc": [
        ("jail-escape", r"jail|pyjail|sandbox escape|escape.{0,10}(python|bash)|restricted shell"),
        ("python-jail", r"pyjail|__builtins__|__import__|getattr.{0,10}os|audit hook"),
        ("esolang", r"esolang|brainfuck|ook|whitespace lang|malbolge|piet"),
        ("bash-tricks", r"bash.{0,10}(trick|golf)|wildcard|\$\{|ifs\b"),
        ("regex", r"\bregex\b|regular expression|regex golf"),
        ("qrcode-misc", r"\bqr\b|barcode"),
        ("game-solver", r"\bz3\b|constraint|solver|brute.?force search"),
    ],
    "blockchain": [
        ("solidity-reentrancy", r"reentranc|re.?entrancy"),
        ("integer-overflow-sol", r"overflow|safemath"),
        ("delegatecall", r"delegatecall"),
        ("access-control-sol", r"onlyowner|tx.origin|access control"),
        ("flash-loan", r"flash loan"),
        ("foundry", r"foundry|\bforge\b|cast send|anvil"),
        ("web3-interaction", r"web3|ethers\.js|\brpc\b|getStorageAt|evm"),
    ],
    "osint": [
        ("reverse-image", r"reverse image|yandex|google lens|tineye"),
        ("geolocation", r"geolocat|coordinates|street view|shadow analysis|what3words"),
        ("social-media", r"social media|twitter|instagram|linkedin|username search|sherlock"),
        ("metadata-osint", r"metadata|exif gps"),
        ("wayback", r"wayback|archive\.org|cached"),
    ],
    "general": [
        ("remote-service", r"\bnc \b|netcat|pwntools|remote\(|connect to"),
        ("brute-force", r"brute.?force|wordlist|rockyou|hashcat|john the ripper"),
        ("source-review", r"source code|given the source|read the code"),
    ],
}

# Flattened, compiled. Order is stable (dict insertion order) so label indices are reproducible.
TECHNIQUES: list[str] = []
_TECH_PATTERNS: list[tuple[str, re.Pattern]] = []
for _grp in _TECHNIQUES.values():
    for _label, _src in _grp:
        if _label not in TECHNIQUES:
            TECHNIQUES.append(_label)
            _TECH_PATTERNS.append((_label, re.compile(_src, re.I)))

TECH_INDEX = {t: i for i, t in enumerate(TECHNIQUES)}


def tool_lexicon() -> dict[str, str]:
    """{tool_name_lower: homepage}. Imported from the skill pack so the two stay in sync.
    Falls back to a small built-in set if the skill pack isn't importable (e.g. in the runtime)."""
    try:
        from ctfskills.mine import TOOLS  # type: ignore
        out: dict[str, str] = {}
        for cat in TOOLS.values():
            for name, url in cat.items():
                out[name.lower()] = url
        return out
    except Exception:  # noqa: BLE001
        return {t: "" for t in _FALLBACK_TOOLS}


_FALLBACK_TOOLS = [
    "pwntools", "gdb", "pwndbg", "gef", "ghidra", "ida", "radare2", "angr", "z3", "sagemath",
    "pycryptodome", "burp", "ffuf", "sqlmap", "gobuster", "wireshark", "volatility", "binwalk",
    "steghide", "zsteg", "exiftool", "stegsolve", "hashcat", "john", "foundry", "nmap", "cyberchef",
]

TOOLS: list[str] = sorted(tool_lexicon().keys())
TOOL_PATTERNS: list[tuple[str, re.Pattern]] = [
    # match the tool name as a whole word; "ida" needs care so it doesn't fire inside "valida-tion"
    (t, re.compile(r"\b" + re.escape(t) + r"\b", re.I)) for t in TOOLS
]


def techniques_in(text: str) -> list[str]:
    """Named techniques whose pattern appears in `text` (already reasonable to pass raw)."""
    return [label for label, pat in _TECH_PATTERNS if pat.search(text)]


def tools_in(text: str) -> list[str]:
    return [t for t, pat in TOOL_PATTERNS if pat.search(text)]


def technique_multihot(text: str):
    import numpy as np
    v = np.zeros(len(TECHNIQUES), dtype="float32")
    for label in techniques_in(text):
        v[TECH_INDEX[label]] = 1.0
    return v
