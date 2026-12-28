# 02 — CTF Categories, Techniques and Tools

> Reference for classifying and understanding CTF write-ups in the dataset. For each category: what it tests, the artifacts you typically receive, the names of common techniques (as a vocabulary, not a how-to), the standard tooling, and keywords that identify the category in a write-up. Tool names link to their official projects in Sources. This is a descriptive map for labeling and retrieval, not an exploitation manual. Last checked 2026-11-11.

---

## 0. Category map

| # | Category | Common labels / aliases | Typical handout | Where the flag lives |
|---|---|---|---|---|
| 1 | Binary exploitation | `pwn`, `exploit`, `binary`, `exp` | ELF (+ libc, ld, Dockerfile), `nc host port` | Remote file (`/flag`, `flag.txt`), reached via a shell or arbitrary read |
| 2 | Reverse engineering | `rev`, `re`, `reversing`, `crackme` | Binary, bytecode, APK, firmware, obfuscated script | Embedded in, or validated by, the program |
| 3 | Web | `web`, `webex` | URL, often with source + `docker-compose.yml` | Server file, database, env var, or an admin-bot cookie |
| 4 | Cryptography | `crypto` | Script (often Python/Sage) + output, or a remote oracle | The recovered plaintext or secret key |
| 5 | Forensics | `forensics`, `for`, `dfir` | pcap, disk image, memory dump, logs, corrupted file | Hidden/deleted data or traffic content |
| 6 | Steganography | `stego`, `steg` (often under forensics/misc) | Image, audio, video, text, PDF | Hidden payload |
| 7 | OSINT | `osint`, `recon`, `geoint` | Photo, username, story | Public information or a formatted answer |
| 8 | Misc | `misc` | Anything: jails, esolangs, games, QR codes | Varies |
| 9 | Programming | `ppc`, `programming`, `coding` | Remote service asking many timed questions | Returned after N correct rounds |
| 10 | Blockchain | `blockchain`, `web3`, `smart contract`, `defi` | Solidity/Move/Rust source + RPC + instancer | Returned when `isSolved()` is true |
| 11 | Hardware / RF / embedded | `hardware`, `hw`, `embedded`, `rf`, `sdr`, `iot`, `ics` | Logic captures, IQ files, firmware, schematics, devices | Decoded signal or dumped memory |
| 12 | Mobile | `mobile`, `android`, `ios` | APK/IPA | In the app, its backend, or native libs |
| 13 | Cloud | `cloud`, `aws`, `k8s`, `container` | Credentials, URLs, a cluster | Bucket object, secret, metadata |
| 14 | AI / ML / LLM | `ai`, `ml`, `llm`, `prompt` | Chatbot endpoint, model file, classifier API | Secret in a system prompt, or returned on misbehavior |
| 15 | Kernel | `kernel` (often a pwn sub-tag) | `bzImage`, `rootfs.cpio`, `run.sh`, vulnerable `.ko` | `/flag`, readable only by root |
| 16 | Browser / JS engine | `browser`, `v8`, `jsc`, `spidermonkey` | Patched engine build + `.diff` + `d8` | A shell from JS (often plus a sandbox escape) |
| 17 | Others | `network`, `boot2root`, `pentest`, `game`, `sandbox`, `jail` | Varies | Varies |

ENISA's 2021 survey names pwn, re, web, crypto, forensics, misc, programming and physical as the common categories. Harder events lean toward pwn, web and re; beginner events have more misc ([ENISA](https://www.enisa.europa.eu/sites/default/files/publications/ENISA%20Report%20-%20CTF%20Events.pdf)).

---

## 1. Binary exploitation (pwn)

**What it tests:** finding memory-safety or logic flaws in native programs and understanding how they lead to loss of control-flow integrity, and ultimately to the flag. Services usually run remotely behind `socat`, `xinetd` or `nsjail`.

**Artifacts:** an ELF (occasionally Windows PE or other architectures via QEMU), often a specific `libc.so.6` and `ld.so`, a `Dockerfile` pinning the environment, and a connection string. Matching the exact libc is essential because offsets differ by version.

**Concept areas (write-up vocabulary):**

- Memory corruption classes: stack buffer overflow, heap overflow, use-after-free, double-free, out-of-bounds read/write, type confusion, integer overflow/underflow, off-by-one (including the "poison null byte").
- Information disclosure: format-string leaks, uninitialized memory, out-of-bounds reads — used to defeat randomization before the main exploit.
- Control-flow reuse: return-oriented programming (ROP), ret2libc, ret2dlresolve, ret2csu, SROP (sigreturn), stack pivoting, GOT/PLT targeting. "ORW" chains (open-read-write) appear when `execve` is blocked by seccomp.
- libc internals: the heap bin structure (fastbins, tcache, unsorted/small/large bins) and the named "house of" techniques catalogued in [how2heap](https://github.com/shellphish/how2heap). File-stream/FSOP attacks on `_IO_FILE` structures are common on Full-RELRO targets.

**glibc version matters** (changes the viable techniques — key dates, verified):

| glibc | Change relevant to heap write-ups |
|---|---|
| 2.26 (2017) | **tcache** (per-thread cache) introduced ([how2heap](https://github.com/shellphish/how2heap) version tags) |
| 2.29 | Hardening retired several classic primitives (`house_of_force`, unsorted-bin-into-stack, etc. are marked `< 2.29` in how2heap) |
| 2.32 (2020) | **Safe-Linking**: single-linked free-list pointers are mangled, changing tcache/fastbin poisoning (how2heap `>= 2.32` entries) |
| 2.34 (2021) | `__malloc_hook`, `__free_hook`, `__memalign_hook` removed from the API; compat symbols remain in the shared lib ([glibc patch](https://patchwork.sourceware.org/comment/109826/), [man-pages](https://man7.org/linux/man-pages/man3/malloc_hook.3.html)). This is why post-2.34 write-ups pivot to FSOP / `exit` handlers instead of hook overwrites |

**Mitigations named in write-ups** (identify them with `checksec`): NX/DEP, stack canary/stack protector, ASLR, PIE, RELRO (Partial/Full), FORTIFY_SOURCE, seccomp (inspect with [seccomp-tools](https://github.com/david942j/seccomp-tools)), and CET/shadow stack on newer targets. A write-up's difficulty largely tracks which of these are enabled.

**Standard tooling:** [pwntools](https://github.com/Gallopsled/pwntools) (the de facto exploit framework), [GDB](https://www.sourceware.org/gdb/) with [pwndbg](https://github.com/pwndbg/pwndbg) / [GEF](https://github.com/hugsy/gef), [one_gadget](https://github.com/david942j/one_gadget), [libc-database](https://github.com/niklasb/libc-database) and the [libc.rip](https://libc.rip/) lookup service, [ROPgadget](https://github.com/JonathanSalwan/ROPgadget) / [ropper](https://github.com/sashs/Ropper), [Ropium](https://github.com/Boyan-MILANOV/ropium), [angr](https://github.com/angr/angr) (symbolic execution), [Qiling](https://github.com/qilingframework/qiling) (emulation), [patchelf](https://github.com/NixOS/patchelf) (to run against the provided libc).

---

## 2. Reverse engineering (rev)

**What it tests:** understanding an unknown program's behavior from its compiled form, to recover a key check, a flag-validation routine, or an algorithm.

**Artifacts:** stripped/unstripped native binaries, .NET or JVM bytecode, Python `.pyc`, WebAssembly, obfuscated JS, Go/Rust binaries, Android `classes.dex`, firmware images, custom VM bytecode.

**Concept areas:** static analysis (disassembly, decompilation, control-flow recovery), dynamic analysis (tracing, debugging, instrumentation), deobfuscation (string decryption, control-flow flattening, opaque predicates), custom-VM reversing (write a disassembler for a bespoke bytecode), anti-debug/anti-VM detection and bypass, symbolic/concolic execution to solve input constraints, and constraint-solving with an SMT solver.

**Standard tooling:** [Ghidra](https://ghidra-sre.org/), [IDA Pro / IDA Free](https://hex-rays.com/ida-free/), [Binary Ninja](https://binary.ninja/), [radare2](https://github.com/radareorg/radare2) / [Cutter](https://cutter.re/), [angr](https://github.com/angr/angr), [Z3](https://github.com/Z3Prover/z3), [dnSpy](https://github.com/dnSpy/dnSpy)/ILSpy (.NET), [jadx](https://github.com/skylot/jadx) (Android), [uncompyle6](https://github.com/rocky/python-uncompyle6)/[decompyle3](https://github.com/rocky/python-decompile3) and [pycdc](https://github.com/zrax/pycdc) (Python), [Frida](https://frida.re/) (instrumentation), [de4dot](https://github.com/de4dot/de4dot).

---

## 3. Web exploitation (web)

**What it tests:** server- and client-side vulnerabilities in web applications. Source and a `docker-compose.yml` are often provided so the bug is findable by reading code.

**Concept areas (vulnerability classes, as named in write-ups):**

- Injection: SQL injection (union/boolean/time-based/blind), NoSQL injection, command injection, template injection (SSTI), LDAP, XPath, CRLF.
- Server-side request forgery (SSRF), often chained to cloud metadata (see §13).
- File inclusion / path traversal, arbitrary file read/write, insecure deserialization (PHP, Python pickle, Java, Ruby, Node), prototype pollution (JS).
- Authentication/session flaws: JWT confusion (`alg=none`, key confusion), weak secrets, session fixation, OAuth misconfig.
- Client-side: cross-site scripting (reflected/stored/DOM), content-security-policy bypass, CSRF — frequently exploited against an **admin bot** (a headless browser the organizers run against URLs you submit).
- Logic bugs, race conditions (TOCTOU), request smuggling, cache poisoning/deception, GraphQL introspection and abuse.
- Language-specific quirks (PHP type juggling, loose comparison, `preg_*` pitfalls).

**Standard tooling:** [Burp Suite](https://portswigger.net/burp) (community or pro), browser devtools, [sqlmap](https://github.com/sqlmapproject/sqlmap), [ffuf](https://github.com/ffuf/ffuf)/[gobuster](https://github.com/OJ/gobuster) (content discovery), [jwt_tool](https://github.com/ticarpi/jwt_tool), [requests](https://requests.readthedocs.io/)/[httpx](https://www.python-httpd.org/) and raw sockets for scripting, [XSS Hunter-style](https://github.com/mandatoryprogrammer/xsshunter-express) collaborators for blind callbacks, and a public-callback host ([interactsh](https://github.com/projectdiscovery/interactsh), [RequestBin](https://requestbin.com/)) for SSRF/XSS exfiltration.

---

## 4. Cryptography (crypto)

**What it tests:** breaking flawed cryptographic constructions or implementations. Usually a `chall.py`/`chall.sage` plus its output, or a remote **oracle** you can query.

**Concept areas by primitive:**

- **RSA:** small-exponent (`e=3`) and low-plaintext issues, common-modulus, Håstad broadcast, Wiener (small `d`), Coppersmith/partial-key (via [SageMath](https://www.sagemath.org/) and [defund/coppersmith](https://github.com/defund/coppersmith)), Fermat (close primes), weak/shared factors (batch-GCD), Franklin–Reiter, LSB/parity oracles, signature-padding issues.
- **Block ciphers / modes:** ECB patterns and cut-and-paste, CBC bit-flipping, padding oracles, CTR/stream nonce reuse (keystream reuse), GCM nonce reuse / forbidden-attack, length-extension on MD-construction MACs (via [hashpump](https://github.com/bwall/HashPump)).
- **Discrete log / ECC:** small-subgroup and invalid-curve issues, Pohlig–Hellman on smooth order, singular/anomalous curves, nonce bias in (EC)DSA leading to lattice/HNP recovery.
- **PRNG:** Mersenne Twister state recovery, LCG recovery, insufficient entropy.
- **Lattices:** LLL/BKZ to solve knapsack, hidden-number, truncated-LCG and Coppersmith-style problems.
- **Modern/pairings/isogenies/post-quantum** appear in advanced events.

**Standard tooling:** [SageMath](https://www.sagemath.org/), [PyCryptodome](https://github.com/Legrandin/pycryptodome), [SymPy](https://www.sympy.org/), [Z3](https://github.com/Z3Prover/z3), [fpylll](https://github.com/fplll/fpylll)/[fplll](https://github.com/fplll/fplll) for lattices, [RsaCtfTool](https://github.com/RsaCtfTool/RsaCtfTool), [CyberChef](https://gchq.github.io/CyberChef/) for quick encodings. [CryptoHack](https://cryptohack.org/) is the standard practice/reference site.

---

## 5. Forensics (DFIR)

**What it tests:** recovering information from data artifacts by understanding file and protocol formats.

**Sub-types and tooling:**

| Sub-type | Artifact | Tools |
|---|---|---|
| Network | pcap/pcapng | [Wireshark](https://www.wireshark.org/)/tshark, [NetworkMiner](https://www.netresec.com/?page=NetworkMiner), [Zeek](https://zeek.org/), [Scapy](https://scapy.net/) |
| Memory | RAM dump | [Volatility 3](https://github.com/volatilityfoundation/volatility3) |
| Disk / filesystem | dd image, E01 | [Autopsy/Sleuth Kit](https://www.sleuthkit.org/), [TestDisk/PhotoRec](https://www.cgsecurity.org/wiki/TestDisk) |
| File carving / repair | corrupted or embedded files | [binwalk](https://github.com/ReFirmLabs/binwalk), [foremost](https://github.com/korczis/foremost), `file`, `xxd`, hex editors, PNG/JPEG/ZIP format repair |
| Office / PDF / macros | documents | [oletools](https://github.com/decalage2/oletools), [pdf-parser/peepdf](https://blog.didierstevens.com/programs/pdf-tools/) |
| Logs / timeline | event logs, auth logs | grep/jq, [Chainsaw](https://github.com/WithSecureLabs/chainsaw), timeline tools |

**Concept areas:** protocol reassembly (extracting files/credentials from captured sessions), identifying and fixing corrupted magic bytes and headers, recovering deleted files, reading uncommon container formats, decoding exfiltration over DNS/ICMP/HTTP, and finding artifacts of a simulated intrusion.

---

## 6. Steganography (stego)

**What it tests:** data hidden inside other data. Often grouped under forensics or misc. Over-reliance on brute-force "stego tools" is discouraged by experienced players; most real challenges hint at the method.

**Techniques:** LSB in image/audio, data appended after a file's end marker, metadata/EXIF, spectrogram-encoded audio, color-plane/alpha tricks, zero-width characters and whitespace in text, QR/barcode manipulation, polyglot files.

**Tools:** [zsteg](https://github.com/zed-0xff/zsteg) (PNG/BMP), [steghide](https://steghide.sourceforge.net/), [stegsolve](https://github.com/zardus/ctf-tools/tree/master/stegsolve), [Sonic Visualiser](https://www.sonicvisualiser.org)/Audacity (spectrograms), [exiftool](https://exiftool.org/), [binwalk](https://github.com/ReFirmLabs/binwalk), `strings`, [Aperi'Solve](https://www.aperisolve.com/).

---

## 7. OSINT

**What it tests:** finding information from public sources about a person, place, image or event, then formatting the answer as a flag.

**Techniques:** reverse image search, EXIF geolocation, landmark/shadow geolocation, username enumeration across platforms, WHOIS/DNS/certificate-transparency lookups, archived pages ([Wayback Machine](https://web.archive.org/)), social-media and metadata correlation, map/street-view matching.

**Tools:** reverse-image engines (Google/Yandex/Bing), [Sherlock](https://github.com/sherlock-project/sherlock), [theHarvester](https://github.com/laramies/theHarvester), [crt.sh](https://crt.sh/), [exiftool](https://exiftool.org/), mapping tools. Scope note: CTF OSINT targets organizer-planted data; real-person targeting is out of scope and discouraged.

---

## 8. Misc

A catch-all. ENISA notes misc is popular in beginner events and more "gamified" than other categories.

**Common sub-types:**

- **Jails / sandbox escapes:** escaping a restricted interpreter — Python `pyjail` (bypassing blocklists, builtins recovery), bash/shell restrictions (`rbash`), or other language jails. Keyword signals: `pyjail`, `sandbox`, `escape`, `blacklist`.
- **Esoteric languages, QR/data-matrix puzzles, logic/math puzzles, games** (beat or break a provided game), `git`/archive artifact spelunking, protocol or encoding puzzles, "scripting the service" challenges.
- **Shellcoding** (writing position-independent machine code under constraints such as printable-only or restricted bytes) also appears here or under pwn.

---

## 9. Programming / PPC (professional programming & coding)

**What it tests:** writing correct code fast, usually against a remote service that fires many questions under a tight time limit, or against a batch of inputs.

**Concept areas:** automating protocol interaction with [pwntools](https://github.com/Gallopsled/pwntools) tubes, classic algorithms (graphs, DP, number theory), simple ML/vision for CAPTCHA-style prompts, and constraint solving with [Z3](https://github.com/Z3Prover/z3). ENISA notes pure programming challenges are less favored at security-focused CTFs, partly because of dedicated competitive-programming contests.

---

## 10. Blockchain / smart contracts (web3)

**What it tests:** exploiting smart contracts or blockchain logic, usually by making a target contract reach a solved state.

**Artifacts:** Solidity source (EVM chains), Move (Aptos/Sui) or Rust (Solana) source, an RPC endpoint and a per-player instancer that funds an account and tracks an `isSolved()` condition.

**Concept areas:** reentrancy, integer overflow (pre-Solidity-0.8), access-control and `delegatecall`/storage-collision bugs, uninitialized proxies, `tx.origin` auth, unchecked return values, bad randomness (block hash/timestamp), price-oracle manipulation and flash-loan attacks (DeFi), signature replay, and raw EVM bytecode puzzles.

**Standard tooling:** [Foundry](https://github.com/foundry-rs/foundry) (`forge`/`cast`, now the common choice), [Hardhat](https://hardhat.org/), [web3.py](https://github.com/ethereum/web3.py)/[ethers.js](https://github.com/ethers-io/ethers.js), [Remix](https://remix.ethereum.org/), and analysis tools [Slither](https://github.com/crytic/slither) and [Echidna](https://github.com/crytic/echidna). [Damn Vulnerable DeFi](https://www.damnvulnerabledefi.xyz/) and [Ethernaut](https://ethernaut.openzeppelin.com/) are the standard wargames.

---

## 11. Hardware / RF / embedded

**What it tests:** working with physical or signal-level artifacts.

**Sub-types:**

- **Side channels / fault injection:** power-analysis and glitching traces, analyzed with the [ChipWhisperer](https://github.com/newaetech/chipwhisperer) ecosystem.
- **Digital bus analysis:** decoding UART/SPI/I²C/JTAG logic captures ([PulseView/sigrok](https://sigrok.org/), [Saleae Logic](https://www.saleae.com/)).
- **RF / SDR:** demodulating captured IQ files (`.cf32`) or live signals — [GNU Radio](https://www.gnuradio.org/), [Universal Radio Hacker (URH)](https://github.com/jopohl/urh), [inspectrum](https://github.com/miek/inspectrum), [rtl_433](https://github.com/merbanan/rtl_433); formats like ASK/OOK, FSK, LoRa, ADS-B.
- **Firmware / embedded:** extracting and analyzing firmware ([binwalk](https://github.com/ReFirmLabs/binwalk)), emulation ([QEMU](https://www.qemu.org/), [Qiling](https://github.com/qilingframework/qiling)), architecture reversing (ARM/MIPS/AVR/RISC-V).
- **ICS/OT:** Modbus, S7 and other industrial protocols (often under forensics/network).
- **Circuit simulation:** some challenges ship a logic-gate netlist or [Verilog](https://github.com/steveicarus/iverilog) to analyze.

---

## 12. Mobile

**What it tests:** analyzing or exploiting Android/iOS apps.

**Concept areas:** static analysis of decompiled app code and resources; hardcoded secrets; insecure storage and IPC; certificate pinning bypass; native-library (`.so`) reversing; dynamic instrumentation; backend/API abuse behind the app.

**Tools:** [jadx](https://github.com/skylot/jadx), [apktool](https://github.com/iBotPeaches/Apktool), [Frida](https://frida.re/), [objection](https://github.com/sensepost/objection), [MobSF](https://github.com/MobSF/Mobile-Security-Framework-MobSF), the Android emulator/`adb`, Ghidra/IDA for native libs.

---

## 13. Cloud

**What it tests:** misconfigurations and privilege escalation in cloud and container environments. Fast-growing, driven by events like [flAWS/flAWS2](http://flaws.cloud/) and provider-run challenges.

**Concept areas:** public or misconfigured object storage (S3/GCS/Azure Blob), over-permissive IAM roles and privilege-escalation chains, instance-metadata access (IMDS, frequently reached via SSRF — see §3), leaked keys in git history or artifacts, container escapes, and Kubernetes RBAC/service-account abuse and exposed APIs.

**Tools:** provider CLIs ([AWS CLI](https://aws.amazon.com/cli/), `gcloud`, `az`), [Pacu](https://github.com/RhinoSecurityLabs/pacu) (AWS exploitation framework), [ScoutSuite](https://github.com/nccgroup/ScoutSuite)/[Prowler](https://github.com/prowler-cloud/prowler) (auditing), `kubectl`, [kube-hunter](https://github.com/aquasecurity/kube-hunter), [trufflehog](https://github.com/trufflesecurity/trufflehog) (secret scanning).

---

## 14. AI / ML / LLM

**What it tests:** attacking machine-learning systems, now a distinct and growing category.

**Sub-types:**

- **Prompt injection / jailbreak:** extract a secret from a chatbot's system prompt or make a guarded model produce forbidden output. [Gandalf](https://gandalf.lakera.ai/) popularized this format. Keywords: `system prompt`, `jailbreak`, `prompt leak`.
- **Classical ML:** adversarial examples against an image classifier, model inversion/extraction, membership inference, recovering data from a provided model file (e.g., pickle-based model loading, which overlaps with web deserialization), training-data or backdoor analysis.
- **Model-format / supply-chain:** malicious serialized models, unsafe `pickle`/`torch.load` deserialization.

**Tools:** Python ML stack ([PyTorch](https://pytorch.org/), [NumPy](https://numpy.org/)), gradient-based adversarial libraries (e.g. [CleverHans](https://github.com/cleverhans-lab/cleverhans), [ART](https://github.com/Trusted-AI/adversarial-robustness-toolbox)), and scripting against the challenge API. CTF-derived LLM-agent benchmarks are listed in `01-what-is-a-ctf.md` §9.

---

## 15. Kernel exploitation

**What it tests:** privilege escalation from an unprivileged user to root by exploiting a kernel bug, typically in a provided vulnerable module. A sub-discipline of pwn with its own tooling.

**Artifacts:** a `bzImage` (compressed kernel), a `rootfs.cpio` initramfs, a vulnerable `.ko` module, and a `run.sh` with the QEMU command line (which reveals enabled mitigations). The goal is to read a root-owned `/flag`.

**Concept areas (named, not operationalized):** common bug classes (UAF, OOB, race conditions, double-fetch); kernel heap (SLUB) grooming via well-known "elastic" objects; the named mitigations that define difficulty — SMEP, SMAP, KPTI, KASLR, kernel stack canaries, and CONFIG options like hardened usercopy and CFI. Classic escalation primitives are the `commit_creds`/`prepare_kernel_cred` pattern and overwriting `modprobe_path`.

**Hardening that dates a write-up (verified):**

- From Linux **6.2** the `cred` change "Do not default to init_cred in `prepare_kernel_cred()`" ([commit 5a17f040](https://android-kvm.googlesource.com/linux/+/5a17f040fa332e71a45ca9ff02d6979d9176a423), Kees Cook, Oct 2022) means `prepare_kernel_cred(NULL)` no longer yields full privileges; callers pass `&init_task`. Post-6.2 write-ups reflect this.
- `vm.unprivileged_userfaultfd` defaults to **0** ([kernel commit d0d4730a](https://lab.nexedi.cn/kirr/linux/-/commit/d0d4730ac2e404a5b0da9a87ef38c73e51cb1664)), so the once-common userfaultfd race-widening technique needs `UFFD_USER_MODE_ONLY` or `/dev/userfaultfd`. This pushed players toward `FUSE`-based and timer-based alternatives.

**Tools:** [QEMU](https://www.qemu.org/), GDB with the kernel's `vmlinux`, [pwndbg](https://github.com/pwndbg/pwndbg), initramfs repack scripts, and the kernel source itself. [pwn.college](https://pwn.college/) and [kernel-exploitation notes](https://github.com/xairy/linux-kernel-exploitation) are standard references.

---

## 16. Browser / JS-engine exploitation

**What it tests:** exploiting a deliberately introduced bug in a JavaScript engine. The hardest common pwn sub-category.

**Artifacts:** a source `.diff` against a specific engine ([V8](https://v8.dev/), [JavaScriptCore](https://developer.apple.com/documentation/javascriptcore), [SpiderMonkey](https://spidermonkey.dev/)), a build of the patched engine, and the standalone shell (`d8`, `jsc`, `js`). Sometimes the full browser plus a renderer sandbox to escape.

**Concept areas (named):** the introduced bug is usually type confusion, an OOB in the JIT/arrays, or a UAF. Write-ups describe building the standard `addrof`/`fakeobj` primitives and corrupting typed-array/`ArrayBuffer` backing stores to get arbitrary read/write within the engine.

**The V8 sandbox changes the endgame (verified):** since roughly 2022 the **V8 Sandbox** has been enabled by default on 64-bit Chrome; as of Chrome 123 (April 2024) it is a non-experimental security boundary in Chrome's VRP. It isolates the V8 heap, so in-heap corruption no longer directly yields process-wide read/write, and modern challenges require a **separate sandbox escape** on top of the heap primitives. Backing stores outside the heap are reached through an external-pointer-table indirection ([v8.dev/blog/sandbox](https://v8.dev/blog/sandbox)).

**Tools:** the engine build with debug shell, GDB + pwndbg, the engine's own debug intrinsics (e.g., `%DebugPrint`), and the project source. [LiveOverflow's browser series](https://liveoverflow.com/) and public engine write-ups are the common learning path.

---

## 17. Other / cross-cutting

- **Network / pentest / boot2root:** multi-step host or network compromise, closer to penetration testing (common on [Hack The Box](https://www.hackthebox.com/), [TryHackMe](https://tryhackme.com/)). Tools: [nmap](https://nmap.org/), [Metasploit](https://github.com/rapid7/metasploit-framework), [netcat](http://netcat.sourceforge.net/), [Impacket](https://github.com/fortra/impacket), [CrackMapExec/NetExec](https://github.com/Pennyw0rth/NetExec).
- **Password cracking:** [hashcat](https://hashcat.net/hashcat/), [John the Ripper](https://www.openwall.com/john/).
- **Polyglots / "abuse the format":** files valid as several types at once.
- **Shellcoding:** position-independent machine code under byte constraints (appears under pwn or misc).

---

## 18. Category classification notes (dataset)

- **Labels are inconsistent across events.** `pwn`/`exploit`/`binary` are the same thing; `re`/`rev`/`reversing` too. Keep the raw organizer label and a normalized tag.
- **Multi-category challenges exist** (e.g., web-to-pwn, crypto-in-a-web-service, rev-to-pwn). Allow multiple tags.
- **Kernel, browser and heap-pwn are pwn sub-tags** but differ enough in tooling and difficulty to warrant their own sub-labels.
- **Strong signals for classification:**
  - `nc host port` + an ELF → pwn.
  - A `.sol`/`.move`/`.rs` contract + RPC → blockchain.
  - A `.pcap`/memory dump → forensics.
  - A `bzImage` + `rootfs.cpio` → kernel.
  - A `.diff` against V8/JSC/SpiderMonkey → browser.
  - `chall.py` with `output.txt` and number theory → crypto.
  - A URL + `docker-compose.yml` → web.
- **Difficulty proxy:** closing point value and solve count (see `01-what-is-a-ctf.md` §4). Mitigations present (`checksec`, kernel `run.sh`, V8 sandbox) also indicate difficulty.

---

## Sources

- ENISA, *CTF Events* (May 2021). https://www.enisa.europa.eu/sites/default/files/publications/ENISA%20Report%20-%20CTF%20Events.pdf
- shellphish, how2heap (technique/version table). https://github.com/shellphish/how2heap
- glibc malloc-hook removal: sourceware patch https://patchwork.sourceware.org/comment/109826/ · man-pages `malloc_hook(3)` https://man7.org/linux/man-pages/man3/malloc_hook.3.html
- Linux `cred` hardening commit 5a17f040. https://android-kvm.googlesource.com/linux/+/5a17f040fa332e71a45ca9ff02d6979d9176a423
- Linux `unprivileged_userfaultfd` commit d0d4730a. https://lab.nexedi.cn/kirr/linux/-/commit/d0d4730ac2e404a5b0da9a87ef38c73e51cb1664
- V8 Sandbox (v8.dev, 2024). https://v8.dev/blog/sandbox
- Tooling (official project pages, linked inline): pwntools, Ghidra, IDA, Binary Ninja, radare2/Cutter, angr, Z3, SageMath, PyCryptodome, Volatility 3, Wireshark, Burp Suite, sqlmap, Foundry, Slither, Frida, jadx, ChipWhisperer, GNU Radio, URH, QEMU, hashcat, John the Ripper, pwndbg, GEF, seccomp-tools, one_gadget, libc-database/libc.rip, ROPgadget/ropper, binwalk, zsteg, exiftool, Sherlock, Pacu, and others as linked above.
- Practice/reference sites: CryptoHack https://cryptohack.org/ · Ethernaut https://ethernaut.openzeppelin.com/ · Damn Vulnerable DeFi https://www.damnvulnerabledefi.xyz/ · pwn.college https://pwn.college/ · Gandalf https://gandalf.lakera.ai/ · flAWS http://flaws.cloud/ · linux-kernel-exploitation https://github.com/xairy/linux-kernel-exploitation
