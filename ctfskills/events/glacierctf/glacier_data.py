"""Hand-curated catalog of every GlacierCTF challenge 2022-2025 (LosFuzzys, TU Graz).

Sources: the official repos LosFuzzys/GlacierCTF2022, GlacierCTF{2023,2024,2025}_writeups (pinned below),
the sajjadium/ctf-archives mirror for challenges missing from the official repos, and community write-ups.
Each entry is a short summary written for this skill; the official repos carry no licence, so their
write-up text is linked, not copied.

Fields: y, cat, name, path (repo-relative dir, None if not in the official repo), author, tags, key,
solves (int, when known), alt (extra URL).
"""

REPOS = {
    2022: ("LosFuzzys/GlacierCTF2022", "4b910f9df9a3da572074155239d4f0e1841185d4"),
    2023: ("LosFuzzys/GlacierCTF2023_writeups", "af41b3be06c86d20585e4c11c4b294659a91a469"),
    2024: ("LosFuzzys/GlacierCTF2024_writeups", "463713f53856f849970009efc92929fdff7757ac"),
    2025: ("LosFuzzys/GlacierCTF2025_writeups", "ee0cb9a353191591eb6ca5af1d81dcc05e15ab94"),
}
ARCHIVE = "https://github.com/sajjadium/ctf-archives/tree/main/ctfs/Glacier"

EVENTS = {
    2022: dict(dates="2022-11 (1st edition)", duration="48h", flag="glacierctf{...}", ctftime=None,
               cats="crypto, hardware, misc, pwn, rev, web", top=None),
    2023: dict(dates="2023-11-24 18:00Z to 2023-11-26 18:00Z", duration="48h", flag="gctf{...}",
               ctftime="https://ctftime.org/event/1992",
               cats="intro, crypto, misc, pwn, rev, smart-contracts, web", top=None),
    2024: dict(dates="2024-11-22 to 2024-11-23", duration="24h", flag="gctf{...}",
               ctftime="https://ctftime.org/event/2402",
               cats="blockchain, crypto, misc, mobile, pwn, rev, web",
               top="P0rtal, TU Delft CTF Team, KITCTF, .;,;., noreply"),
    2025: dict(dates="2025-11-22 to 2025-11-23", duration="24h", flag="gctf{...}",
               ctftime="https://ctftime.org/event/2714",
               cats="crypto, misc, pwn, rev, web (+ a 50-pt 'intro' chall per category)",
               top=".;,;., Platypwnies, KITCTF, TU Delft CTF Team, WROng_flag"),
}

C = []
def add(y, cat, name, path, author, tags, key, solves=None, alt=None):
    C.append(dict(y=y, cat=cat, name=name, path=path, author=author, tags=tags, key=key, solves=solves, alt=alt))

# ----------------------------------------------------------------------------------------- 2022
add(2022, "crypto", "ChaCha60", "crypto/ChaCha60", "fanosta", ["symmetric-structure", "meet-in-the-middle", "linear-algebra"],
    "3 stacked ChaCha20 layers; the 3 sub-keys come from one 64-bit key via 64x32 matrices that are jointly linearly dependent, so the real key space collapses -> meet-in-the-middle on the flag.png header.")
add(2022, "crypto", "Crypto Store", "crypto/crypto_store", "Osti", ["protocol-logic"],
    "Shop with a 'questionable checkout system' - the payment/receipt crypto protocol is abusable; see solution/.")
add(2022, "crypto", "Simple Crypto", "crypto/simple_crypto", "J4X", ["classical"],
    "Scytale/transposition with offset 30, step 100.")
add(2022, "crypto", "crypto_zeski", "crypto/crypto_zeski", "zeski", ["classical"],
    "Classical transposition text cipher (sibling of Simple Crypto).")
add(2022, "crypto", "Strange Letters", "crypto/strange_letters", "J4X", ["classical", "esoteric-numerals"],
    "Picture of Cistercian monk numerals -> decimal -> hex -> ASCII.", solves=35)
add(2022, "hardware", "StackMath", "hardware/stack_math", "hweissi", ["custom-arch", "ppc"],
    "Custom stack machine with a tiny instruction set: build each requested random number within the instruction budget.")
add(2022, "misc", "ClipRip", "misc/clip_rip", "PaideiaDilemma", ["logic-bug"],
    "Clipboard manager: `restore` of the entry equal to the current one truncates the history list; repeat until the stored password surfaces.")
add(2022, "misc", "Fuzzy Dungeon", "misc/fuzzy_dungeon", "yuma", ["game", "integer-underflow"],
    "Text RPG whose boss is unbeatable by design; a room lets you lower your (unsigned) damage -> underflow to huge damage.")
add(2022, "misc", "Size Matters", "misc/size_matters", "hweissi", ["media", "container-format"],
    "Flag is encoded as ASCII in per-frame widths of a WebM; demux the stream so ffmpeg/ffprobe reports each frame's size.")
add(2022, "misc", "The Climber", "misc/the_climber", "J4X", ["file-carving", "image-diff"],
    "binwalk out an appended JPEG, then diff it against the original found by reverse image search.")
add(2022, "pwn", "Break the Calculator", "pwn/break_the_calculator", "kevin", ["js-jail", "jsfuck"],
    "Node calculator evals input restricted to []()!+ -> JSFuck-encode a `process.mainModule.require('fs')` read.")
add(2022, "pwn", "ClipRip2", "pwn/clip_rip2", "PaideiaDilemma", ["format-string", "c++", "shellcode"],
    "Format-string bug inside a bundled argparse.hpp -> leaks, then run shellcode / leak the flag.")
add(2022, "pwn", "FILE-er", "pwn/filer", None, ["heap", "FILE-struct", "aslr-bruteforce"],
    "'Libc leak without UAF': heap overlap to partially overwrite stdout's FILE struct for a leak (needs a small ASLR brute-force loop).")
add(2022, "pwn", "old_dayz", "pwn/old_dayz", None, ["heap", "fastbin", "old-glibc"],
    "Old glibc (2.23): unsorted-bin libc leak + fastbin dup onto __malloc_hook -> one_gadget.")
add(2022, "rev", "Sandboxer", "rev/sandboxer", "hweissi", ["crypto-rev", "fd-inheritance", "tiny-elf"],
    "Reverse the password hash (AES-ECB + XOR), log in as steve, upload a tiny static ELF; the sandbox leaks an inherited open FD of the password file.")
add(2022, "rev", "Wats up", "rev/wats_up", "marv", ["wasm"],
    "Reverse a cipher inside a .wasm module and write the decryptor.")
add(2022, "web", "FlagCoin", "web/flagcoin", None, ["graphql", "introspection"],
    "GraphQL API: dump the schema via introspection, find the hidden `register_beta_user` mutation, then abuse `redeem(voucher: JSON)`.")
add(2022, "web", "FlagCoin 2", "web/flagcoin2", None, ["graphql", "business-logic"],
    "Sequel: mint FlagCoins through the voucher/redeem logic once logged in.")
add(2022, "web", "RCE as a Service 1", "web/rce_as_a_service_stage1", "GEBIRGE", [".net", "lambda-injection"],
    ".NET6 endpoint evaluates a user lambda over an array -> C# expression reads /flag.txt.")
add(2022, "web", "RCE as a Service 2", "web/rce_as_a_service_stage2", "GEBIRGE", [".net", "blocklist-bypass"],
    "Same, but a regex blocks System.IO: load a self-compiled .NET assembly from inside the lambda.")
add(2022, "web", "GlacierTopNews", "web/urllib_CVE-2019-9948", "kevin & osti", ["cve", "ssrf", "file-read", "jwt"],
    "Python2 urllib CVE-2019-9948: `local-file:///` URL in a fetch endpoint reads the SQLite DB, which holds an admin JWT.")

# ----------------------------------------------------------------------------------------- 2023
add(2023, "crypto", "ARISAI", "crypto/ARISAI", "LosFuzzys", ["rsa", "multi-prime", "factoring"],
    "Huge multi-prime RSA modulus made of 24-bit primes -> trivially factor, phi over all primes.", solves=213)
add(2023, "crypto", "Missing Bits", "crypto/MissingBits", "LosFuzzys", ["rsa", "pem-der", "partial-key"],
    "Half of a PEM RSA private key is redacted; base64->DER parse the surviving tail to get p, q, dP, ... and rebuild.")
add(2023, "crypto", "SLCG", "crypto/SLCG", "LosFuzzys", ["prng", "lcg"],
    "Each plaintext bit selects one of two LCGs; known 'g' prefix gives consecutive outputs -> recover a, c, m, then the chain of re-seeded LCGs.")
add(2023, "crypto", "Walking to the Sea Side", "crypto/WalkingToTheSeaSide", "LosFuzzys", ["isogeny", "csidh", "parameter-validation"],
    "CSIDH key exchange where Bob may propose primes; Alice checks security level but de-duplicates via set() -> repeat prime 3 to get a toy 27-curve group. Unintended: no peer auth, just MITM.")
add(2023, "crypto", "Glacier Spirit", "crypto/glacier_spirit", "mcsch", ["ascon", "mode-misuse", "encrypt-and-mac"],
    "Encrypt-and-MAC with CTR + CBC-MAC on the same key: the MAC oracle on N||ctr returns the keystream block -> XOR to decrypt.")
add(2023, "crypto", "Shuffled AES", "crypto/shuffled-aes", "fanosta", ["aes-variant", "symmetric-structure", "rust"],
    "AES with rounds reordered: 10x(SubBytes,ARK) then 10x linear layers. Invert the linear tail, leaving an independent byte-wise map -> per-position lookup tables from ~1000 chosen plaintexts.")
add(2023, "intro", "Skilift", "intro/skilift", "mole99", ["verilog", "hardware", "z3-or-reverse"],
    "64-bit Verilog key lock (AND, rotate, XOR 'HACKERS!', subtract) -> invert each stage, or let SymbiYosys `cover` find the key.", solves=366)
add(2023, "intro", "My first Website", None, None, ["web", "intro"],
    "Intro web challenge (not in the official repo).", solves=170)
add(2023, "intro", "Los-ifier", "pwn/Losifier", "PaideiaDilemma, huksys", ["pwn", "intro", "rop"],
    "Intro pwn: static non-PIE binary, stack overflow -> ROP system('/bin/sh') using the binary's own /bin/sh string.", solves=90)
add(2023, "misc", "Avatar", "misc/avatar", "hweissi", ["pyjail", "charset-restricted", "f-string"],
    "Charset-restricted eval: build numbers from ({}=={}) arithmetic and chars with f\"{n:c}\", then a second eval runs a builtins-recovery payload.", solves=52)
add(2023, "misc", "Glacier Military Daemon", "misc/glacier-military-daemon", "ecomaikgolf", ["linux", "strtol", "argv0", "zsh"],
    "Health daemon re-execs itself on failure; strtol('1/../../flag.txt') == 1 passes the check while the same string is a path; ARGV0 (zsh) / exec -a swaps the program to /bin/cat.")
add(2023, "misc", "Silent Snake", "misc/silent_snake", "huksys", ["pyjail", "procfs", "exfiltration"],
    "Python REPL with stdout/stderr closed and read-only FS; exfiltrate through state visible to a single `ls -l` (procfs). Unintended: unlimited connections -> one char per connection.", solves=63)
add(2023, "misc", "IcyRiffs", None, None, ["game-files", "guitar-hero"],
    "Custom Guitar Hero/Clone Hero song charts; the flag is in the chart data.", alt=f"{ARCHIVE}/2023/misc/IcyRiffs")
add(2023, "pwn", "35 Shades of Wasm", "pwn/35ShadesOfWasm", "PaideiaDilemma", ["wasm", "wasmtime", "cve", "rust"],
    "Pinned old wasmtime -> CVE-2023-26489 (shifted-index OOB load/store in Cranelift) gives host OOB R/W from a crafted module.")
add(2023, "pwn", "FunChannel", None, None, ["side-channel"],
    "Flag file has an unknown [0-9a-zA-Z]+.txt name among many files; leak it through a side channel of the binary.", alt=f"{ARCHIVE}/2023/pwn/FunChannel")
add(2023, "pwn", "Glacier Rating", "pwn/GlacierRating", "n4nika", ["heap", "c++", "glibc-2.38", "double-free"],
    "C++ UAF on ratings; tcache blocks the double free, so fill tcache via the 'scream' std::string vector, double-free in fastbins, overwrite the User privilege field.")
add(2023, "pwn", "Secure Password Storage", "pwn/SecurePasswordStorage", "n4nika", ["heap", "type-confusion", "short-compare"],
    "Entries matched by comparing only 2 hash bytes and printed by the stored hash type -> mismatched hashtype over-reads/writes on the heap.")
add(2023, "pwn", "Write Byte Where", "pwn/WriteByteWhere", "n4nika", ["write-what-where", "one-byte", "FILE-struct", "stdin"],
    "Leaks /proc/self/maps + stack, then ONE byte write; the trailing getchar()s are the hint: corrupt stdin's _IO_buf pointers so the next read lands on the stack.")
add(2023, "pwn", "flipper", "pwn/flipper", "hweissi", ["kernel", "bitflip", "page-tables", "sweb"],
    "IAIK's teaching kernel SWEB with a bitflip syscall: flip the user-access bit in PML4/PDPT/PD of the ident mapping (or patch the flip-limit check) and read physical memory.")
add(2023, "rev", "Password recovery", "rev/password_recovery", None, ["crackme", "gdb"],
    "Username-derived password via xorshift + static XOR, strcmp'd -> break on strcmp.", solves=264)
add(2023, "rev", "RPGO", "rev/rpgo", None, ["go", "game", "memory-inspect"],
    "Go RPG that never draws the map: dump it from memory/patch the printer, then speedrun the minimal move sequence.")
add(2023, "rev", "SOP", "rev/sop", None, ["signals", "obfuscation", "chacha20"],
    "Signal-oriented programming: control flow via signals/timers/segfaults; underneath is plain ChaCha20 - recover key/nonce/target.")
add(2023, "smart-contracts", "GlacierCoin", "smart-contracts/GlacierCoin", "J4X", ["solidity", "reentrancy"],
    "sell() sends ETH before updating balances -> reentrancy drain.")
add(2023, "smart-contracts", "GlacierVault", "smart-contracts/GlacierVault", "J4X", ["solidity", "proxy", "storage-collision", "delegatecall"],
    "Proxy delegatecalls into a Guardian whose `asleep` flag shares a storage slot with the vault's state -> 'put the guard to sleep' via slot collision.")
add(2023, "smart-contracts", "The Council of Apes", "smart-contracts/CouncilOfApes", "J4X", ["solidity", "oracle-manipulation", "flashloan"],
    "IcyExchange pool prices are spot-based: crash your own pool's price, take the collateralized flash loan, become an ape.")
add(2023, "smart-contracts", "ChairLift", "smart-contracts/ChairLift", "J4X", ["solidity", "ecrecover", "signature"],
    "Ticket NFT permit uses ecrecover; an invalid signature returns address(0), which owns burned tickets -> transfer a burned ticket to yourself and ride.")
add(2023, "web", "Glacier Exchange", "web/GlacierExchange", "hweissi, xsskevin", ["float-precision", "negative-amount"],
    "Negative transfers allowed + float rounding at huge magnitudes -> mint balance; unintended inf/NaN also worked.", solves=241)
add(2023, "web", "Peak", None, None, ["xss", "csp-bypass", "jpeg-polyglot", "xxe", "php"],
    "PHP site with admin bot: CSP bypassed by a JPEG/JS polyglot upload for XSS as admin, then XXE in the admin map feature reads /flag.txt.",
    solves=88, alt="https://github.com/4n86rakam1/writeup/blob/b72718b78f1321879c9bf78a3924237ce5d099d7/GlacierCTF_2023/web/Peak/index.md")
add(2023, "web", "WhereIsTheScope", "web/where_is_the_scope", None, ["dom-clobbering", "patched-dependency", "babel", "xss"],
    "patch-package'd Babel lets `var` reuse outer scope -> DOM clobbering via query string into `ifconfig`; bot's secure note holds the flag; 2FA secret is static.", solves=46)

# ----------------------------------------------------------------------------------------- 2024
add(2024, "blockchain", "drainme", "blockchain/drainme", None, ["solidity", "erc4626-inflation", "selfdestruct"],
    "Vault share inflation: force-donate ETH via selfdestruct (receive reverts), hold 1 share, victim's deposit rounds to 0 shares, withdraw everything.")
add(2024, "blockchain", "voteme", "blockchain/voteme", None, ["solidity", "governance", "state-cleanup"],
    "Slashed stakers are not removed from proposals they voted on -> double-vote, get yourself slashed, cascade-slash everyone, then own consensus.")
add(2024, "blockchain", "Frozymarket", "blockchain/frozen-in-time", "J4X", ["solidity", "accounting"],
    "Prediction market does not separate funds per market: create your own market, bet, resolve it yourself, claim the pooled ETH.")
add(2024, "blockchain", "Arctic Vault", "blockchain/multicaller", "J4X", ["solidity", "multicall", "msg.value-reuse"],
    "multicall via delegatecall reuses msg.value -> deposit() twice for the price of one, withdraw double.")
add(2024, "crypto", "AES Overdrive", "crypto/aes_chal", "mcsch", ["aes-variant"],
    "'Doubled rounds' pure-Python AES variant (writeup: mcsch.dev/posts/glacierctf-2024/).")
add(2024, "crypto", "Rivest-Shamir-Adleman-Germain", "crypto/rsag", "LosFuzzys", ["rsa", "related-primes"],
    "N = p*q*r*s with Sophie-Germain chain q=2p+1, r=2q+1, s=2r+1 -> N is a quartic in p, solve exactly.")
add(2024, "crypto", "SignMeUp", "crypto/signmeup", None, ["schnorr-like", "biased-nonce", "lattice", "hnp", "rust"],
    "Rust Ed25519-order signer with short/biased nonces -> 5 signatures, Babai CVP lattice recovers the private key, sign the challenge.",
    alt="https://github.com/plvie/writeup")
add(2024, "misc", "FindMe", "misc/findme", "Mucki", ["pdf", "file-carving"],
    "PDF with suspiciously many objects: streams from object 20 onward concatenate into a PNG with the flag.")
add(2024, "misc", "FROST", "misc/frost", "xyhlon", ["fortran", "f2py", "code-exec"],
    "Service compiles your Fortran into a Python module via f2py; write a matching-signature subroutine that reads the flag.")
add(2024, "misc", "Korra", "misc/korra", None, ["pyjail", "charset-restricted", "nested-eval"],
    "Sequel to Avatar with fewer chars and no arithmetic: 1/0 from {\"c\">\"a\":d}, build f\"{0b...:c}\" format strings, three nested evals.")
add(2024, "misc", "Schrodinger Compiler", "misc/schrodinger-compiler", "ecomaikgolf", ["compiler-oracle", "timing", "c++-constexpr"],
    "Service compiles your C++ with a 3 s timeout and returns nothing; #include the flag into a constexpr and branch into exponential template work -> timeout/no-timeout bit oracle.",
    alt="https://ecomaikgolf.com/posts/glacierctf2024-schrodinger-compiler/")
add(2024, "misc", "typstastic", "misc/typstastic", "ecomaikgolf", ["typst", "tar", "symlink", "file-read"],
    "Upload a tar of a Typst project that is compiled to PDF; a symlinked file + read() pulls /flag into the output.",
    alt="https://ecomaikgolf.com/posts/glacierctf2024-typstastic/")
add(2024, "misc", "IcySlide", "mobile/icyslide", "LetsFailNoob", ["android", "content-provider", "path-traversal"],
    "Exported ContentProvider + share-intent handler with path traversal reaches config/flag files; server checks an app-signature header. Had 0 solves.", solves=0)
add(2024, "pwn", "Genie in an ELF", "pwn/genie_in_an_elf", "huksys", ["write-what-where", "/proc/self/mem", "two-bytes"],
    "Two single-byte writes through FILE* handles on /proc/self/mem (ignores page protections, can patch .text); maps + stack given -> patch code to loop for unlimited writes.")
add(2024, "pwn", "LetterBox", "pwn/LetterBox", "chr0x6eos", ["uaf", "ssti", "pwn-to-web"],
    "C mail client UAF: freed Letter reused as User, so a username becomes a letter body; letters render via Flask render_template_string -> SSTI reads config/flag.")
add(2024, "pwn", "Snow Globe", "pwn/snow_globe", "huksys", ["image-parsing", "iptc", "env-vars", "ld_preload", "seccomp", "off-by-one"],
    "Image -> WebP pipeline: IPTC metadata becomes env vars for a seccomp'd renderer. Off-by-one leaves IPTC record 9's name table uninitialised -> choose the env var NAME (LD_PRELOAD) and value (path of your uploaded ELF/polyglot) -> code runs in snow_globe and paints the flag into the WebP.")
add(2024, "pwn", "static-notes", "pwn/static-notes", "PaideiaDilemma", ["zig", "stack-overflow", "utf8-shellcode", "json"],
    "Zig notes service fed JSON; `@X@` substitution expansion overflows a fixed buffer -> return into UTF-8-valid shellcode placed via substitutions.")
add(2024, "pwn", "wasmwbw", "pwn/wasmwbw", "PaideiaDilemma", ["wasm", "write-what-where", "jit", "memory64"],
    "One write anywhere (even RO); patch your own module's JIT code to delete a bounds check -> unlimited host R/W. memory64 needs wasm64 toolchains (clang/zig).")
add(2024, "rev", "WeirdRedundancy", "rev/WeirdRedundancy", "LosFuzzys", ["shamir", "go-rev"],
    "Binary split into 3 Shamir shares with threshold 2 -> Lagrange-interpolate per 8-byte word, then reverse the Go ELF.")
add(2024, "rev", "Critically Acclaimed", "rev/critifcallyacclaimed", "riggle", ["game", "rust", "mmorpg-mechanics"],
    "FFXIV-style 8-player raid server in Rust; read the mechanics/movement JSON and emit the exact action sequence.")
add(2024, "rev", "kmaze", "rev/ksmaze", "ecomaikgolf", ["kernel-module", "maze", "qemu"],
    "Maze implemented in a kernel module inside a QEMU VM (SSH instance); reverse the .ko and walk it.",
    alt="https://ecomaikgolf.com/posts/glacierctf2024-ksmaze/")
add(2024, "rev", "qamu", "rev/qamu", None, ["license-key", "keygen"],
    "Licence-key checker `XXXXX-NNNNN-XXXXX-xxxxx:` + 8 raw bytes; derive the 8-byte tail.")
add(2024, "rev", "Ramo", "rev/ramo", "xer0", ["windows", "file-decryption"],
    "Windows Ramo.exe encrypted flag.txt -> reverse the scheme and decrypt flag.txt.enc.")
add(2024, "web", "SkiData", "web/SkiData", "h4ckd0tm3", ["toctou", "excel-formula", "cve-2024-34064", "xss", "bot"],
    "Uploaded XLSX: rank validated, then column E is written, so an =IF(ISBLANK(E2)...) cell changes value -> Jinja xmlattr key injection (CVE-2024-34064) -> XSS leaks admin name.")
add(2024, "web", "Fuzzybytes", "web/fuzzybytes", "LetsFailNoob", ["tar-path-traversal", "upload", "suid", "gtfobins", "php"],
    "Uploaded .tar.gz member named ../../var/www/html/... drops a PHP webshell; privesc via SUID tar (GTFOBins) to read /root/flag.txt.")
add(2024, "web", "GlacierChat", "web/glacierchat", "sc0peMa3str0", ["sqli", "blind", "timing", "php"],
    "Password-reset form SQL injection; blind boolean/timing extraction via UNION SELECT MAX(CASE ...).",
    alt="https://saiger.dev/blog/ctf-glacierchat/")

# ----------------------------------------------------------------------------------------- 2025
add(2025, "crypto", "intro (crypto)", None, "LosFuzzys", ["intro"], "50-pt introductory crypto.", alt=f"{ARCHIVE}/2025/crypto/intro")
add(2025, "crypto", "AES zippy", None, "mcsch", ["compression-oracle", "crime", "aes-gcm", "nonce-reuse"],
    "Log is compressed before AES-GCM: length side channel guesses the admin entry's nonce+tag bytes (CRIME-style), then GCM nonce reuse forges/decrypts.",
    alt="https://github.com/AVDestroyer/CTF-Writeups/blob/945f9021a016b9c357ebfe2509e8d92be57cad30/glacier2025/aes-zippy.md")
add(2025, "crypto", "C.M.P.R.W", None, "MHZ", ["lfsr", "prng", "gf2-linear-algebra"],
    "5-way rock-paper-scissors vs a 64-bit LFSR leaking state&0xf per round; 100 free rounds' win/lose/tie give linear constraints over GF(2) -> recover state, win 200 in a row.",
    alt=f"{ARCHIVE}/2025/crypto/C.M.P.R.W")
add(2025, "crypto", "hypercube", "crypto/hypercube", "fanosta", ["cube-attack", "algebraic-degree", "round-reduced", "rust"],
    "PRF = XOR of 3-round Ascon, 1-round AES, 2-round SHA256 compress, 2-round SKINNY: total algebraic degree stays low -> cube attack with <=512 chosen inputs recovers the key. Tagged hard.")
add(2025, "crypto", "Noisy Neighbour", "crypto/noisy_neighbour", "LosFuzzys", ["rsa", "exponent-transform", "recent-paper"],
    "e = e_small + k*phi(N) with 128-bit k: e/N approximates k, then p+q falls out (eprint 2025/2079 'Dangers of RSA Exponent Transforms', Sec. 3).")
add(2025, "crypto", "Secret Sharing Platform", "crypto/secret-sharing-platform", "xyhlon", ["prng-seed", "docker-cache", "missing-auth", "totp"],
    "RNG seed baked at `docker build` time is identical across instances -> spawn instances to learn the PRNG stream (admin password, secret ids); unauthenticated share endpoint leaks the TOTP secret.")
add(2025, "misc", "best food", "misc/best_food", "prod1101", ["osint", "trilateration", "google-reviews"],
    "Half-finished Rust code: compute centroids of POI clouds, trilaterate on a sphere to the restaurant, then find the flag among its Google reviews.")
add(2025, "misc", "findme v2", "misc/findme_v2", "Mucki", ["pdf", "unreferenced-object"],
    "PDF contains a compressed image object never referenced by any page -> extract xref stream (obj 130) and decompress.")
add(2025, "misc", "gitresethard", "misc/gitresethard", "ecomaikgolf", ["git", "forensics", "intro"],
    "Bare repo after reset --hard + force push: `git fsck --lost-found` finds the dangling commit with the flag.", solves=166)
add(2025, "misc", "IcySlide2", None, "LetsFailNoob", ["android", "rev"],
    "IcySlide 2024 had 0 solves, so its source returns with heavy hints/comments; same ContentProvider path-traversal idea.",
    alt=f"{ARCHIVE}/2025/misc/IcySlide2")
add(2025, "misc", "Repo Viewer", "misc/repo-viewer", "hweissi", ["linux", "less", "lesspipe", "git-bundle"],
    "Service clones your git bundle and shows README.md with less; lesspipe/lessfile execute ~/.lessfilter -> ship .lessfilter in the repo.")
add(2025, "misc", "Repo Viewer Revenge", "misc/repo-viewer-revenge", "hweissi", ["tar", "symlink", "rust", "cve-2025-62518"],
    "Now a Rust (tar-rs/async-tar) extractor with symlink checks: TARmageddon desync (PAX vs ustar size) smuggles a symlink to /flag.txt.")
add(2025, "misc", "RFC 1035", "misc/rfc1035", "ansa", ["dns", "tcp", "protocol"],
    "Custom DNS server returns huge TCP answers; query with dig +tcp, reassemble records into a PNG holding the flag ('images over DNS').")
add(2025, "misc", "Typst Lotto", "misc/typst-lotto", "ecomaikgolf", ["typst", "memoization", "timing-side-channel", "flamegraph"],
    "`typst watch` instance: admin compiles a secret number, you compile guesses; the provided --timings flamegraph shows cached (memoized) PDF work for the right guess.", solves=20)
add(2025, "misc", "typstmk", "misc/typstmk", "ecomaikgolf", ["typst", "timings-json", "oracle", "unicode-homoglyph"],
    "Script's first `--root \"$(еcho ...)\"` uses a Cyrillic 'е', so it fails and root becomes / -> run 1 can read ../flag.txt and encodes flag[i] as a page count into --timings 0.json; run 2 (proper root) reads 0.json and prints the 'handle page' event count. One char per connection.", solves=19)
add(2025, "pwn", "intro (pwn)", None, "LosFuzzys", ["intro"], "50-pt introductory pwn.", alt=f"{ARCHIVE}/2025/pwn/intro")
add(2025, "pwn", "Flip Flip Hooray!", "pwn/flip-flip-hooray", "ecomaikgolf", ["kernel", "arm64", "bitflip", "kaslr", "project-zero"],
    "Latest arm64 kernel + KASLR with a `flipper` syscall: one blind bitflip -> root, following a recent Google Project Zero technique.", solves=18)
add(2025, "pwn", "Hyprice", "pwn/hyprice", "PaideiaDilemma", ["c++", "uaf", "lambda-this-capture", "shared-ptr", "hyprland"],
    "Hyprland-style C++: lambda captures `this` while fork() adds another owner of the animated var -> UAF; same-size CDotfile's std::string ptr gives R/W; hijack a CUniquePointer deleter.")
add(2025, "pwn", "notally_safe", "pwn/notally_safe", "huksys", ["c", "sqlite", "heap", "mmap-threshold"],
    "Notes CLI imports/exports a base64 SQLite DB; crafted DBs + padding past glibc's mmap threshold shape memory for the exploit.")
add(2025, "pwn", "Writergate", "pwn/writergate", "PaideiaDilemma", ["zig", "std.Io", "buffer-aliasing", "write-what-where", "rop"],
    "Zig 0.15 'Writergate' I/O: `hash` reuses write_buffer to leak /proc/self/maps, `splat` leaks stack, `crash` overwrites stdin.buf.ptr when seek==end -> next fill writes a ROP chain.")
add(2025, "pwn", "Writergate Warmup", "pwn/writergate_warmup", "PaideiaDilemma", ["zig", "buffer-aliasing", "warmup"],
    "Option 3 reads the flag into the same buffer as the menu input; 'No such option' echoes it back.")
add(2025, "rev", "intro (rev)", None, "LosFuzzys", ["intro"], "50-pt introductory rev (Ghidra crackme).", alt=f"{ARCHIVE}/2025/rev/intro")
add(2025, "rev", "awesomeNESs", "rev/awesomeNESs", "huksys", ["nes", "6502", "rom", "emulator"],
    "NES ROM text adventure (ca65 example base): can't pass level 1 by playing; reverse/patch the 6502 code or RAM in an emulator.")
add(2025, "rev", "C2", None, "xer0", ["rust", "malware-style", "file-decryption"],
    "Rust C2 client plus an encrypted file named <pid>_<hex>.enc: reverse key derivation (pid/time/seeded RNG) and decrypt.", alt=f"{ARCHIVE}/2025/rev/C2")
add(2025, "rev", "CriticallyAcclaimed Extreme", None, "riggle", ["game", "server-binary", "sequel"],
    "Sequel to Critically Acclaimed with only the 13 MB server binary: reverse the raid mechanics from it.", alt=f"{ARCHIVE}/2025/rev/CriticallyAcclaimed_Extreme")
add(2025, "rev", "Wisdom", None, "riggle", ["crackme", "encryption"],
    "Non-stripped x86-64 'Enter thy wisdom' checker with an encryption routine to invert.", alt=f"{ARCHIVE}/2025/rev/Wisdom")
add(2025, "rev", "guessy timezones", None, "4l3x42", ["crackme", "localtime", "tz"],
    "Timezone-clock app: the 'magic number' derives from timezone/localtime data; reverse how it's computed.", alt=f"{ARCHIVE}/2025/rev/guessy_timezones")
add(2025, "web", "intro (web)", None, "XSSKevin", ["intro", "session"],
    "Management board 'everyone logs into all the time' - intro web.", alt=f"{ARCHIVE}/2025/web/intro")
add(2025, "web", "Glacier AI Store", "web/glacier-ai-store", "sc0peMa3str0", ["race", "connection-abort", "php", "business-logic"],
    "Selling refunds before removing the item; stream the response and drop the connection mid-request (PHP aborts the script) -> refund without losing the product, loop to riches.",
    alt="https://saiger.dev/blog/ctf-glacier-ai-store/")
add(2025, "web", "Glacier Echo", "web/glacierecho", "h4ckd0tm3", ["xss", "content-type-sniffing", "cookie-tossing", "__Host-prefix-bypass", "bot"],
    "type=`text/plain;x=x,text/html` renders as HTML -> XSS; set document.cookie = U+2000 + '__Host-session=<yours>' to bypass the prefix and log the admin bot into your session.")
add(2025, "web", "Glacier Profiles", "web/glacier-profile", "XSSKevin", ["php", "spx-profiler", "side-channel", "debug-leak"],
    "Debug action leaks spx.http_key; SPX profiler reports per-request function call counts -> password check leaks per-char via call count.",
    alt="https://saiger.dev/blog/ctf-glacierprofile/")
add(2025, "web", "Glacier ToDo", "web/glacier-todo", "XSSKevin", ["path-traversal", "file-write", "php"],
    "Username `../../var/www/html/x.php` becomes the todo storage path; a todo name of `<?php ... ?>` writes a webshell.",
    alt="https://saiger.dev/blog/ctf-glacier-todo/")


def link(e):
    if e["path"]:
        repo, sha = REPOS[e["y"]]
        return f"https://github.com/{repo}/tree/{sha}/{e['path']}"
    return e["alt"]
