# 01 — What Is a CTF?

> Reference for the CTF write-up dataset. Facts verified against the sources listed at the bottom (last checked 2026-11-11). Where a source could not confirm a detail, the detail is omitted or flagged.

---

## 1. Definition

- A **Capture The Flag (CTF)** is a computer-security competition in which participants find secret strings ("**flags**") hidden in intentionally vulnerable programs, websites, devices, files or systems, and submit them to a scoring server for points. ([Wikipedia](https://en.wikipedia.org/wiki/Capture_the_flag_(cybersecurity)), [ENISA 2021](https://www.enisa.europa.eu/sites/default/files/publications/ENISA%20Report%20-%20CTF%20Events.pdf))
- The name comes from the outdoor game of capture the flag. ENISA also notes its similarity to early "wargaming" and "king-of-the-hill" security contests.
- Purposes: recreation and competition, education (e.g., picoCTF, pwn.college), recruiting, and skills assessment.
- CTFs can be online or in person, and can target anyone from middle-school beginners to elite professional teams.
- Every solve produces a machine-checkable string, so scoring can be fully automated with no human judging. That makes CTFs easy to run at scale, and it is why so many write-ups exist.

### Core vocabulary

| Term | Meaning |
|---|---|
| **Flag** | Secret string proving a solve, usually in a fixed wrapper such as `CTF{...}` |
| **Challenge / task** | One puzzle: downloadable files, a remote service, or both |
| **Category** | Challenge type: pwn, rev, web, crypto, forensics, misc, ... (see `02-categories-and-techniques.md`) |
| **Solve** | Correct flag submission. "Solves" count how many teams solved a challenge |
| **First blood** | First team to solve a challenge. Sometimes earns a bonus or prize |
| **Scoreboard** | Live ranking. Some events **freeze** it near the end |
| **Quals / Finals** | Open (usually online) qualifier, then an invite-only (often on-site) final |
| **Vulnbox** | In Attack-Defense, the VM each team must run and defend |
| **Gameserver / checker** | In Attack-Defense, the organizer system that plants flags and tests service health every tick |
| **Tick / round** | Fixed Attack-Defense scoring interval (minutes) |
| **SLA** | Service-level agreement: points for keeping services up and functional |
| **Instancer** | Per-team, on-demand challenge containers (common in web/pwn/blockchain) |
| **Admin bot** | Headless browser run by the organizers that visits URLs players submit (client-side web challenges) |
| **Write-up** | Post-event explanation of how a challenge was solved |

---

## 2. History

### 2.1 DEF CON CTF: organizers and winners

DEF CON CTF is the longest-running major CTF. It has been held every year since DEF CON 4 in 1996. Media have called it the "World Series of hacking" ([CNBC 2013](https://www.cnbc.com/2013/11/08/defcon-capture-the-flag-competition-is-only-for-top-hackers.html)) and the "Olympics of hacking" ([Reuters 2022](https://www.reuters.com/technology/hacker-tournament-brings-together-worlds-best-las-vegas-2022-08-17/)).

| Years | DEF CON | Organizer | Winners |
|---|---|---|---|
| 1996–1997 | 4–5 | Goons | AJ Reznor (both years) |
| 1998 | 6 | Goons | SNI |
| 1999–2000 | 7–8 | Goons | Ghetto Hackers |
| 2001 | 9 | Goons | Ghetto Hackers & digirev |
| 2002 | 10 | Ghetto Hackers | Digital Revelation |
| 2003 | 11 | Ghetto Hackers | Anomaly |
| 2004 | 12 | Ghetto Hackers | sk3wl0fr00t |
| 2005 | 13 | Kenshoto | Shellphish |
| 2006–2007 | 14–15 | Kenshoto | 1@stplace |
| 2008 | 16 | Kenshoto | Sk3wl of Root |
| 2009 | 17 | DDTEK | VedaGodz |
| 2010 | 18 | DDTEK | ACME Pharm |
| 2011 | 19 | DDTEK | European Nopsled Team |
| 2012 | 20 | DDTEK | Samurai |
| 2013–2014 | 21–22 | Legitimate Business Syndicate (LegitBS) | Plaid Parliament of Pwning (PPP) |
| 2015 | 23 | LegitBS | DEFKOR |
| 2016–2017 | 24–25 | LegitBS | PPP |
| 2018 | 26 | Order of the Overflow (OOO) | DEFKOR00T |
| 2019 | 27 | OOO | PPP |
| 2020 | 28 | OOO | A\*0\*E |
| 2021 | 29 | OOO | Katzebin |
| 2022–2025 | 30–33 | Nautilus Institute | Maple Mallard Magistrates (MMM), four straight wins |
| 2026 | 34 | Benevolent Bureau of Birds | Blue Water |

Sources: [Wikipedia: DEF CON](https://en.wikipedia.org/wiki/DEF_CON) (1996–2025 table; early-year organizer columns are partly inferred there), [CTFtime: DEF CON 19 results](https://ctftime.org/event/23), [CMU 2025](https://www.cmu.edu/news/stories/archives/2025/august/carnegie-mellons-hacking-team-wins-fourth-straight-record-ninth-overall-def-con-capture-the-flag), [UBC 2026](https://www.cs.ubc.ca/news/2026/03/organize-ctf), [Innovatopia/GMO 2026](https://innovatopia.jp/cyber-security/cyber-security-news/115623/), [World Business Outlook 2026](https://worldbusinessoutlook.com/gmo-internet-group-white-hat-hackers-win-def-con-34-ctf-finals/), [Digital Today 2026](https://www.digitaltoday.co.kr/en/view/91287/south-korean-white-hat-hackers-place-second-and-third-at-defcon-ctf).

### 2.2 Milestones

| Year | Event |
|---|---|
| 1996 | First DEF CON CTF. A few servers to hack, with judges awarding points by hand. In 1996–2001 there were no clear rules, scoring was manual, and the infrastructure was unreliable ([CTF-Wiki](https://ctf-wiki.org/en/introduction/history/)) |
| 2001–2004 | UCSB **iCTF** begins as local exercises (2001–02). First wide-area edition December 2003, international from 2004 ([iCTF](https://ictf.cs.ucsb.edu/)) |
| 2003 | DEF CON adds a **qualification round** because of demand. The previous winner qualifies automatically |
| 2013 | LegitBS runs a **zero-sum** Attack-Defense final. Over its tenure it dropped web entirely and emphasized multiple architectures and operating systems, patching and traffic analysis ([LegitBS rules](https://blog.legitbs.net/2013/08/finals-2013-rules.html), [CTF-Wiki](https://ctf-wiki.org/en/introduction/history/)) |
| 2016 | **DARPA Cyber Grand Challenge** final at DEF CON, a machine-only CTF. ForAllSecure's **Mayhem** won the $2M prize ([DARPA](https://www.darpa.mil/news/2016/cyber-grand-challenge-winners)) |
| 2017 | LegitBS builds a custom CPU architecture, **cLEMENCy**, and releases its spec 24 hours before the final |
| 2018 | OOO's finals add **King of the Hill (KotH)** alongside Attack-Defense, with separate Attack/Defense/KotH scoreboard columns ([OOO 2018](https://oooverflow.io/dc-ctf-2018-finals/)) |
| 2022 | **LiveCTF** introduced at DEF CON 30: livestreamed 1v1 player brackets ([SRLabs 2025](https://srlabs.de/blog/competing-at-the-def-con-ctf-finals-2025)) |
| 2020–2023 | **Hack-A-Sat** (US Air Force / Space Force). The HAS4 finals in 2023 used the on-orbit Moonlighter satellite ([SSC](https://www.ssc.spaceforce.mil/Portals/3/Documents/PRESS%20RELEASES/Global%20teams%20of%20security%20researchers%20compete%20in.pdf)) |
| 2025 | **DARPA AI Cyber Challenge (AIxCC)** final at DEF CON 33: Team Atlanta (Atlantis) $4M, Trail of Bits (Buttercup) $3M, Theori (RoboDuck) $1.5M ([DARPA](https://darpa.mil/news/2025/aixcc-results)) |
| 2026 | DEF CON CTF Quals forbid fully autonomous teams. Teams must self-label as "No AI", "Low AI" or "Human-Led AI" on the scoreboard. OtterSec launches the $100k **Save CTFs Fund** to try formats that hold up against AI ([Wikipedia](https://en.wikipedia.org/wiki/Capture_the_flag_(cybersecurity)), [OtterSec](https://osec.io/blog/save-ctfs-fund/)) |

### 2.3 Notable recurring events and organizers

| Event | Organizer | Format | Notes |
|---|---|---|---|
| DEF CON CTF Quals / Finals | See table above | Quals: online Jeopardy-style. Finals: on-site A&D + KotH + LiveCTF | 2026: 686 teams in quals, 12 in finals ([Digital Today](https://www.digitaltoday.co.kr/en/view/91287/south-korean-white-hat-hackers-place-second-and-third-at-defcon-ctf)) |
| iCTF | UCSB / Shellphish | A&D through 2021, challenge-based since 2023 | Themes have included botnets, DeFi and more ([iCTF](https://ictf.cs.ucsb.edu/)) |
| PlaidCTF | PPP (Carnegie Mellon) | Jeopardy | CTFtime weight above 90 in recent years (ENISA 2021) |
| HITCON CTF | HITCON (Taiwan) | Jeopardy (quals) | CTFtime weight above 90 in recent years (ENISA 2021) |
| Google CTF | Google | Jeopardy, plus a "Beginner's Quest" hack-quest track | ([Google CTF](https://capturetheflag.withgoogle.com/)) |
| CSAW CTF | NYU Tandon (OSIRIS lab) | Jeopardy quals + finals | 2021 quals: more than 1,200 scoring teams. Source of the NYU CTF Bench dataset |
| picoCTF | Carnegie Mellon CyLab | Jeopardy, for beginners and high school | Year-round practice in picoGym |
| SANS Holiday Hack, TryHackMe Advent of Cyber | SANS, TryHackMe | Guided, story-based | Beginner-friendly |
| European Cybersecurity Challenge (ECSC) | National teams, supported by ENISA | Mixed | ([ecsc.eu](https://ecsc.eu/)) |
| NSA Cyber Exercise (NCX) | NSA | Year-round program ending in a competition | For US service academies and military colleges |
| FAUST CTF, ENOWARS, saarCTF, RuCTF(E) | FAU Erlangen, TU Berlin (ENOFLAG), Saarland (saarsec), HackerDom | Online Attack-Defense | Main open A&D events |

---

## 3. Formats

### 3.1 Comparison

| Format | What teams do | Interaction between teams | Typical setting | Example |
|---|---|---|---|---|
| **Jeopardy** | Solve independent challenges by category and difficulty | None, except the shared scoreboard and dynamic point values | Online, 24–48 h | Most CTFtime events; DEF CON Quals |
| **Attack-Defense (A&D)** | Run identical vulnerable services. Patch your own, exploit everyone else's every tick | Direct and adversarial | Finals, invitational events, some online events | DEF CON Finals, FAUST, ENOWARS, saarCTF |
| **King of the Hill (KotH)** | Hold control of a shared target, or submit the best solution, bot or strategy, re-scored repeatedly | Direct | Usually a component of finals | DEF CON Finals since 2018 |
| **LiveCTF** | 1v1 bracket: one player per team races to exploit the same small challenge, livestreamed | Head-to-head | On-site finals add-on | DEF CON 30+ |
| **Mixed / hybrid** | Jeopardy challenges plus A&D or KotH elements, or wargame plus timed tasks | Partial | Finals, national competitions | UCSB iCTF ([CTFtime](https://ctftime.org/ctf-wtf/)), ECSC |
| **Hack quest** | Story-driven, sequentially unlocked Jeopardy challenges | None | Beginner tracks | Google CTF Beginner's Quest |
| **Vulnerable VM / boot2root** | Compromise one or more provided VMs, collecting user and root flags | None (no defending) | Training platforms | Hack The Box machines, VulnHub |
| **Quiz-style** | Answer questions about artifacts. Judged automatically or by a jury | None | Forensics and DFIR events | — |
| **Exploit contest** | Find real 0-days in real software | None | Bug-bounty-like events | — |
| **Wargame** | Persistent challenges with no time limit | None | Always-on practice sites | OverTheWire, pwnable.kr |

ENISA (2021) found that more than 87% of CTFtime-listed events are Jeopardy. Attack-Defense makes up about 25% of in-person events but only about 5% of online ones. A&D is rarer because it is costly and risky to run, has a higher barrier to entry, and strong teams can snowball. ([ENISA 2021](https://www.enisa.europa.eu/sites/default/files/publications/ENISA%20Report%20-%20CTF%20Events.pdf))

### 3.2 Jeopardy mechanics

- Each challenge consists of downloadable files, a remote `host:port` or URL, or both.
- File-only challenges embed the flag in the artifact (rev, forensics, crypto ciphertext). Remote challenges keep the flag on the server, often at `/flag` or `flag.txt`, or behind an admin session.
- Challenges are independent and can be done in any order. Some events release challenges in **waves** or unlock them progressively.
- Difficulty tags are often absent. Dynamic scoring turns solve count into the de facto difficulty signal.
- Per-team instances, launched by an instancer, isolate stateful challenges such as web, blockchain and kernel.

### 3.3 Attack-Defense mechanics

1. **Vulnbox**: every team gets the same VM with N services (custom code, often in several languages). Teams usually reach it over a **VPN** (WireGuard or OpenVPN). A&D networks are isolated so exploit traffic cannot leak onto the internet.
2. **Network-open phase**: there is often a short window before attacks begin, used to audit code and patch.
3. **Gameserver and checkers**: each tick, the checker for each service **puts** fresh flags (as a simulated user) into every team's service, **gets** older flags back, and runs functionality checks. EnoEngine also has **noise** and **havoc** checks.
4. **Service status**: each team/service pair gets a status every tick.
   - EnoEngine statuses: `OK`, `MUMBLE` (service reachable but misbehaving), `OFFLINE`, `INTERNAL_ERROR`, plus `RECOVERING` and `INACTIVE` ([EnoEngine](https://github.com/enowars/EnoEngine)).
   - ForcAD statuses: `UP`, `MUMBLE`, `CORRUPT`, `DOWN`, `CHECK_FAILED`.
5. **Flag lifetime**: flags stay valid for a fixed number of ticks (saarCTF 2025: 10 ticks; ForcAD: configurable `flag_lifetime`). Teams submit stolen flags to a submission service, e.g. `nc submission.ctf.saarland 31337`.
6. **Defense**: patch the bugs without breaking functionality. Over-filtering causes `MUMBLE` and costs SLA points. Teams also capture traffic (pcap), replay or adapt exploits seen against them, and deploy firewalls or proxies.
7. **Typical A&D team tooling**: exploit farms that run every exploit against every team each tick, traffic analyzers, and automated flag submitters.

### 3.4 Wargames vs. live CTFs

| Dimension | Wargame | Live CTF |
|---|---|---|
| Time limit | None (persistent) | Fixed window, usually 24–48 h |
| Scoring | Personal progress or ranking | Competitive scoreboard, CTFtime points |
| Write-ups | Often discouraged, to keep it fair for others | Encouraged after the event |
| Examples | [OverTheWire](https://overthewire.org/), [pwnable.kr](http://pwnable.kr/), [pwnable.tw](https://pwnable.tw/), [pwn.college](https://pwn.college/), [picoGym](https://play.picoctf.org/), [Root-Me](https://www.root-me.org/), [CryptoHack](https://cryptohack.org/), [Hack The Box](https://www.hackthebox.com/), [TryHackMe](https://tryhackme.com/), [Ethernaut](https://ethernaut.openzeppelin.com/), [Microcorruption](https://microcorruption.com/) | DEF CON, PlaidCTF, HITCON, Google CTF, ... |

Note: ENISA uses "wargame" in a second sense, meaning defender-focused training exercises for security teams, which it does not count as CTFs. In community usage "wargame" almost always means a persistent practice site.

### 3.5 Online qualifiers vs. on-site finals

| | Online quals | On-site finals |
|---|---|---|
| Entry | Open. CTFtime lists most events as open (ENISA) | Top N qualifiers, prior winners, or invited teams |
| Format | Mostly Jeopardy | A&D, KotH, LiveCTF, mixed |
| Team size | Usually unlimited | Limited on-site roster. Some finals allow remote supporters (ENISA notes DEF CON does) |
| Examples | DEF CON Quals, HITCON Quals, CSAW Quals, SECCON Quals | DEF CON Finals (Las Vegas), HITCON Final, CSAW Finals, SECCON Finals |

DEF CON finals teams are frequently **merged super-teams** of several CTFtime teams:

- **MMM**: PPP (CMU) + Maple Bacon (UBC) + The Duck (Theori-associated) ([Wikipedia](https://en.wikipedia.org/wiki/Capture_the_flag_(cybersecurity))).
- **Blue Water (2026)**: members from Perfect Blue, Water Paddler, r00timentary, RedBud, BunkyoWesterns, undef1ned and others ([Tsinghua](https://www.tsinghua.edu.cn/info/1180/127762.htm), [World Business Outlook](https://worldbusinessoutlook.com/gmo-internet-group-white-hat-hackers-win-def-con-34-ctf-finals/)).

---

## 4. Scoring

### 4.1 Jeopardy: static vs. dynamic

| Model | Rule | Pros | Cons |
|---|---|---|---|
| **Static** | Each challenge has fixed points chosen by the authors (e.g., 100/200/300/500) | Simple and predictable | Authors misjudge difficulty |
| **Dynamic (decay)** | Points fall as solves rise. Usually **retroactive**: everyone's points for that challenge are recomputed | Solve count stands in for difficulty | Totals change constantly, which invites strategic waiting |
| **Time-based** | Value decays with time, or a challenge must be solved within a window | Rewards speed | Penalizes time zones |
| **First-blood bonus** | Extra points or prizes for the 1st (sometimes 2nd and 3rd) solver | Fun and spectator-friendly | Small effect on rankings |

Factors ENISA lists as affecting points: base score, time taken, the number of teams that have already solved, and the final total number of solvers ([ENISA 2021](https://www.enisa.europa.eu/sites/default/files/publications/ENISA%20Report%20-%20CTF%20Events.pdf)).

#### CTFd dynamic-value formulas (source: [`decay.py`](https://github.com/CTFd/CTFd/blob/master/CTFd/plugins/dynamic_challenges/decay.py), [docs](https://docs.ctfd.io/docs/custom-challenges/dynamic-value/))

Parameters: `initial` (starting value), `minimum` (floor), `decay`. Let `s = solve_count - 1`, so the first solver gets the full value.

```
# "logarithmic" (really parabolic, per the CTFd docs)
value = ceil( ((minimum - initial) / decay**2) * s**2 + initial ),  floored at minimum
# here decay = number of solves after which value hits minimum

# "linear"
value = ceil( initial - decay * s ),  floored at minimum
# here decay = points lost per solve
```

Worked example: parabolic, initial=500, minimum=100, decay=50.

| Solves | s | Value |
|---|---|---|
| 1 | 0 | 500 |
| 11 | 10 | 484 |
| 26 | 25 | 400 |
| 51+ | 50+ | 100 (floor) |

- Other platforms, such as rCTF (now maintained by OtterSec, [rctf.osec.io](https://rctf.osec.io/)), use pluggable scoring providers with their own curves.
- **Tie-breaking**: commonly, the team that reached the tied score first ranks higher.

### 4.2 Attack-Defense scoring

The usual components are **offense** (flags stolen), **defense** (flags not lost) and **SLA** (uptime and functionality). Formulas differ by event.

| Event / engine | Offense | Defense | SLA / other |
|---|---|---|---|
| DEF CON 2013 (LegitBS) | Stealing a token earns **19/N flags**, where N = teams that scored on the same team/service that period | Zero-sum: total flags in the game are constant | Failing an SLA check costs **19 flags**, split among teams whose service is up ([rules](https://blog.legitbs.net/2013/08/finals-2013-rules.html)) |
| saarCTF 2025 | Per stolen flag: `1 + (1/num_captures)**0.5 + (1/victim_position)**0.5`, so a minimum of 1 plus up to 1 for rarely-stolen flags and up to 1 for hitting higher-ranked teams | Lose points when more teams steal your flags, capped at what you earned from SLA | SLA counts only while the VPN is connected. Ticks are 2–3 min, flags valid 10 ticks, about 8 h of play ([rules](https://ctf.saarland/rules)) |
| ForcAD (open-source engine) | Default is **Elo-based**. `game_hardness` (default 10, recommended 5–20) scales rating change. `inflation` toggles whether attacking a zero-rated victim pays | — | `round_time` and `flag_lifetime` configurable. Optional `volga_attacks_mode` refuses flags from attackers whose own service is down ([ForcAD](https://github.com/pomo-mondreganto/ForcAD), [wiki](https://github.com/pomo-mondreganto/ForcAD/wiki/Rating-system)) |
| EnoEngine (ENOWARS) | `attackScore` | `defenseScore` | `serviceLevelAgreementScore`. First bloods tracked per service and flag variant ([EnoEngine](https://github.com/enowars/EnoEngine)) |
| DEF CON 2018 (OOO) | Attack column | Defense column | Separate KotH column. Final: DEFKOR00T 940, PPP 914, HITCON 726 ([OOO](https://oooverflow.io/dc-ctf-2018-finals/)) |

Design themes:

- **Zero-sum vs. positive-sum.** In zero-sum games your gain is someone else's loss.
- **Rarity weighting.** Exploits few teams have earn more.
- **Victim-rank weighting.**
- **Defense capped by SLA.** You cannot earn defense points by taking a service offline.
- **Firewall rules.** Rules typically forbid denying service to the gameserver or checkers. Many A&D networks NAT traffic so teams cannot tell checker traffic from attacker traffic by source IP.

### 4.3 KotH scoring

- Points accrue each round to whoever holds the hill, or to the top-ranked solutions, e.g. the shortest shellcode or the best bot.
- OOO's 2018 rules allowed **no patching** of KotH services ([OOO](https://oooverflow.io/dc-ctf-2018-finals/)).
- OtterSec criticizes cumulative KotH scoring because it punishes late entrants ([OtterSec](https://osec.io/blog/save-ctfs-fund/)).

---

## 5. Team structure and roles

- **Size.** Open online events usually have no limit. Student and national competitions often cap teams at 4–6 or set age brackets. On-site finals limit badges or rosters.
- **Composition.** Teams range from university clubs (PPP/CMU, Shellphish/UCSB, Maple Bacon/UBC, SIGPwny/UIUC) and company teams to international online collectives. CTFtime has an "Academic" label for university-only teams ([CTFtime FAQ](https://ctftime.org/faq/)).

| Role | Responsibilities |
|---|---|
| **Captain / coordinator** | Assigns challenges, tracks progress, decides when to cut losses on a task |
| **Pwn** | Memory-corruption exploits, heap, kernel, browser |
| **Rev** | Static and dynamic analysis, deobfuscation, VMs |
| **Web** | Server- and client-side bugs, admin bots, chains |
| **Crypto** | Math-heavy attacks, SageMath, lattices |
| **Forensics / misc / OSINT** | Artifacts, pcaps, memory, stego, puzzles |
| **Infra (A&D)** | Vulnbox ops, backups, traffic capture, exploit farm, flag submitter, firewalling |
| **Patcher (A&D)** | Fixes bugs without triggering `MUMBLE` |

- **Collaboration tooling.** Chat (Discord or Slack) with a channel per challenge, shared note pads such as [CTFNote](https://github.com/TFNS/CTFNote) or HedgeDoc, shared repositories for exploits, and shared VMs or Docker images.
- **Working style.** In Jeopardy, members often work alone on separate categories. A&D forces tighter coordination (ENISA 2021).

---

## 6. Flag formats

ENISA describes the common pattern as `[CTF Name]{[Flag Text]}`. The flag text is either a **random string**, which cannot be guessed, or a **word or phrase** (often leetspeak or a joke), which can be partially guessed ([ENISA 2021](https://www.enisa.europa.eu/sites/default/files/publications/ENISA%20Report%20-%20CTF%20Events.pdf)).

| Pattern | Example / context |
|---|---|
| `flag{...}` | Generic. CTFtime's own example: `flag{congr4tz_y0u_found_1t}` ([CTFtime](https://ctftime.org/ctf-wtf/)) |
| `CTF{...}` | Google CTF |
| `picoCTF{...}` | picoCTF |
| `<EVENT>{...}` | Most events brand the wrapper with the event name, e.g. `SECCON{...}`, `hitcon{...}` |
| `OOO{...}` | DEF CON Quals 2018–2021 (Order of the Overflow) |
| `SAAR\{[A-Za-z0-9_-]{32}\}` | saarCTF 2025 A&D flag regex ([rules](https://ctf.saarland/rules)) |
| `[A-Z0-9]{31}=` | ForcAD default A&D flag. The first character is the service's initial ([ForcAD](https://github.com/pomo-mondreganto/ForcAD)) |

- **A&D flags** are random, fixed-length and regex-matchable, so they can be scraped and submitted automatically.
- **Per-team or dynamic flags.** Some Jeopardy platforms issue unique flags per team to detect flag sharing.
- **Pitfalls in write-ups.**
  - Decoy flags (`fake_flag{...}`, or `flag{this_is_not_the_flag}` in local copies of the challenge).
  - Partial flags split across parts.
  - Case and wrapper rules, e.g. "submit without wrapper".
  - Non-standard formats announced in the challenge text.
  - Local test flag files shipped with the handout (`flag.txt` containing `flag{fake}`).

---

## 7. CTFtime.org

[CTFtime](https://ctftime.org/) is the community calendar, archive and rating site. It lists events, teams, results, tasks and **write-ups**, and computes yearly team and country ratings. It does not host challenges itself.

### 7.1 Rating formula (2017+)

Variables ([rating page](https://ctftime.org/rating-formula/)):

- `weight`: per-event weight
- `team_points`: the team's score
- `best_points`: the winner's score
- `team_place`: the team's final place
- `total_teams`: teams with more than 0 points

Event rating points for a team:

```
rating = (team_points / best_points + 1 / team_place) * weight
```

The rating page shows the formula only as an image. The expression above was confirmed against published numbers on [Startpwn CTF 2025](https://ctftime.org/event/2855), weight 24.65:

| Place | Team | CTF points | Calculation | Published rating |
|---|---|---|---|---|
| 1 | Lil L3ak | 2913 | (1 + 1) × 24.65 | 49.300 |
| 2 | HCS | 2413 | (2413/2913 + 1/2) × 24.65 | 32.744 |
| 3 | Hacking Indian Ocean | 2413 | (2413/2913 + 1/3) × 24.65 | 28.636 |

- The winner always gets **2 × weight**.
- The variable `total_teams` is defined on the page but does not appear in the computed values above.
- **Yearly rating**: only a team's **10 best results** in a calendar year count ([rating page](https://ctftime.org/rating-formula/)).
- Event organizers also receive rating points for their event ([FAQ](https://ctftime.org/faq/)).

### 7.2 Event weight

From the [CTFtime FAQ](https://ctftime.org/faq/):

- Weight comes from **team votes**, or is set by CTFtime admins. Since 2017, the previous edition's weight is used when available (over an 18-month window).
- **Voting window**: from the start of the event until one week after it ends.
- **Eligible voters**:
  - Members of last year's top-50 teams, and teams that scored more than 0 in the event.
  - Since 2021, a voter's team must have played at least 2 events, and the player must have joined before the event.
  - Votes within a team are averaged. Organizers and the winning team cannot vote.
- **Vote caps**:
  - First-time events and events weighted under 25 are capped at **25**.
  - Other events are capped at the previous weight × **2** for A&D, or × **1.5** for other formats.
- **Weight distribution**:
  - ENISA found CTFtime weights cluster around 25.
  - DEF CON CTF, HITCON CTF and PlaidCTF have had weights above 90.
  - The histogram runs up to 100 ([ENISA 2021](https://www.enisa.europa.eu/sites/default/files/publications/ENISA%20Report%20-%20CTF%20Events.pdf)).

### 7.3 Other CTFtime mechanics

- **Write-ups.** Write-ups attach to an event's task list (Event tasks, then "+"). CTFtime asks authors to post a copy there so it survives when team blogs disappear. This makes CTFtime the largest central index of write-ups.
- **Teams.**
  - Merges must be requested within 2 weeks after an event.
  - Teams that played the same event cannot merge.
  - Teams cannot be deleted. Renaming is discouraged in favor of creating a new team and merging.
- **API.** Event and result data are available as JSON ([FAQ](https://ctftime.org/faq/)).

---

## 8. Typical event lifecycle

| Phase | Timing | What happens |
|---|---|---|
| Announcement | Weeks to months before | Listed on CTFtime with format, dates (UTC), weight, prizes and Discord link |
| Registration | Up to and during the event | Team account on the event platform (CTFd, rCTF or custom). Sometimes CTFtime OAuth. Rules: no attacking infrastructure, no flag sharing, AI-use policy (newer events) |
| Start | T0 | Challenges released, sometimes in waves. A "sanity check" flag is often posted in the rules or Discord |
| Competition | Usually **24–48 h**. Some run 36 h, a week, or longer | Solves, dynamic score changes, hints or errata, organizer support tickets, possible scoreboard freeze near the end |
| End | T0 + duration | Submissions close. Final scoreboard is published and results are uploaded to CTFtime |
| Voting | Until 1 week after end | CTFtime weight voting |
| Write-ups | Hours to weeks after | Team blogs, GitHub repos, CTFtime write-up links, YouTube videos. Organizers may publish official solutions and challenge sources (often on GitHub) |
| Finals / prizes | Weeks to months after (if quals) | Top teams invited to on-site finals. Prize distribution |

- **Duration data.** Most events span a single day or a few days. Very few run a week or more. Short multi-day windows reduce time-zone bias (ENISA 2021).
- **Entry restrictions.** Most CTFtime events are open. A minority are pre-qualified, invite-only, high-school or academic (ENISA 2021).

---

## 9. CTFs and AI (state as of 2026)

- **Capability.** LLM-based agents can now analyze files, run security tools, write and test exploits, and produce write-ups with little human input ([Wikipedia](https://en.wikipedia.org/wiki/Capture_the_flag_(cybersecurity))).
- **Benchmarks built from CTF challenges.** Relevant if you are building a write-up dataset:
  - **Cybench**: 40 tasks from HackTheBox, SekaiCTF, Glacier and HKCert.
  - **NYU CTF Bench**: 200 validated challenges from CSAW, in 6 categories ([arXiv 2406.05590](https://arxiv.org/abs/2406.05590)).
  - **InterCode-CTF**: picoCTF-derived. Reported as 91 or 100 tasks depending on the source.
  - **CTFTiny**: 50 challenges. The Squid Agent solved 46 of them ([SPL](https://spl.team/blog/squid-agent-csaw/)).
- **Live results.**
  - In a 2026 study, the best of four autonomous agents placed **2nd overall** in a live on-site CTF ([Tang et al., arXiv 2602.20446](https://arxiv.org/abs/2602.20446)).
  - At DEF CON 33 (2025), Blue Water won LiveCTF with an autonomous agent running in the background ([SRLabs](https://srlabs.de/blog/competing-at-the-def-con-ctf-finals-2025)).
- **Policy responses.**
  - DEF CON Quals 2026 AI-use labels (see §2.2).
  - Proposals for autonomy levels and traceable agent logs ([Xi et al., arXiv 2603.21551](https://arxiv.org/abs/2603.21551)).
  - OtterSec argues Jeopardy scoring is becoming "pay-to-win" on inference budget. It advocates relative and multi-round scoring (A&D, KotH, bot-vs-bot) and no-AI LiveCTFs ([OtterSec](https://osec.io/blog/save-ctfs-fund/)).
- **Research on CTF content.** A study of **15,963** CTF write-ups collected since 2012 found that technical topics dominate, especially cryptography and network security. Social engineering and security awareness are underrepresented ([Švábenský et al. 2021](https://arxiv.org/abs/2101.01421)).

---

## 10. Metadata worth capturing per write-up (dataset note)

| Field | Why |
|---|---|
| Event name, year, CTFtime event ID | Join key to CTFtime results and weight |
| Format (Jeopardy / A&D / KotH / mixed) and phase (quals / finals) | Very different solution styles |
| Category tag(s) as published, plus a normalized tag | Events use inconsistent labels (see file 02) |
| Points at close, solve count | Difficulty proxy under dynamic scoring |
| Handout contents (binary, source, Dockerfile, libc) | Determines the solution path |
| Remote vs. offline | Remote solutions need a live service to reproduce |
| Flag format / regex | Validation of extracted flags |
| Author team and CTFtime team ID | Quality signal (team rating) |
| AI-use label (2026+) | Quals now publish it |

---

## Sources

- Wikipedia: Capture the flag (cybersecurity). https://en.wikipedia.org/wiki/Capture_the_flag_(cybersecurity)
- Wikipedia: DEF CON (CTF winners table). https://en.wikipedia.org/wiki/DEF_CON
- ENISA, *CTF Events: Contemporary Practices and State-of-the-Art in Capture-the-Flag Competitions* (May 2021). https://www.enisa.europa.eu/sites/default/files/publications/ENISA%20Report%20-%20CTF%20Events.pdf
- CTF-Wiki: History. https://ctf-wiki.org/en/introduction/history/
- CTFtime: rating formula https://ctftime.org/rating-formula/ · FAQ https://ctftime.org/faq/ · CTF types https://ctftime.org/ctf-wtf/ · Startpwn CTF 2025 https://ctftime.org/event/2855
- CTFd dynamic value docs https://docs.ctfd.io/docs/custom-challenges/dynamic-value/ · `decay.py` https://github.com/CTFd/CTFd/blob/master/CTFd/plugins/dynamic_challenges/decay.py
- rCTF https://rctf.osec.io/
- LegitBS, DEF CON CTF Finals 2013 rules. https://blog.legitbs.net/2013/08/finals-2013-rules.html
- saarCTF rules. https://ctf.saarland/rules
- ForcAD https://github.com/pomo-mondreganto/ForcAD · rating wiki https://github.com/pomo-mondreganto/ForcAD/wiki/Rating-system
- EnoEngine https://github.com/enowars/EnoEngine
- Order of the Overflow, DC CTF 2018 Finals. https://oooverflow.io/dc-ctf-2018-finals/
- SRLabs, Competing at the DEF CON CTF Finals 2025. https://srlabs.de/blog/competing-at-the-def-con-ctf-finals-2025
- UCSB iCTF history. https://ictf.cs.ucsb.edu/
- DARPA, CGC winners (2016) https://www.darpa.mil/news/2016/cyber-grand-challenge-winners · AIxCC results (2025) https://darpa.mil/news/2025/aixcc-results
- Space Systems Command, Hack-A-Sat 4. https://www.ssc.spaceforce.mil/Portals/3/Documents/PRESS%20RELEASES/Global%20teams%20of%20security%20researchers%20compete%20in.pdf
- CMU News, record ninth DEF CON title (2025). https://www.cmu.edu/news/stories/archives/2025/august/carnegie-mellons-hacking-team-wins-fourth-straight-record-ninth-overall-def-con-capture-the-flag
- UBC News, Benevolent Bureau of Birds to organize DEF CON CTF (2026). https://www.cs.ubc.ca/news/2026/03/organize-ctf
- Innovatopia (GMO release), Blue Water wins DEF CON 34 CTF. https://innovatopia.jp/cyber-security/cyber-security-news/115623/
- World Business Outlook, GMO white-hat hackers win DEF CON 34 CTF Finals. https://worldbusinessoutlook.com/gmo-internet-group-white-hat-hackers-win-def-con-34-ctf-finals/
- Tsinghua University news on DEF CON 34. https://www.tsinghua.edu.cn/info/1180/127762.htm
- Digital Today, Korean teams 2nd and 3rd at DEF CON CTF 2026. https://www.digitaltoday.co.kr/en/view/91287/south-korean-white-hat-hackers-place-second-and-third-at-defcon-ctf
- OtterSec, Announcing the Save CTFs Fund (2026). https://osec.io/blog/save-ctfs-fund/
- Švábenský et al., Cybersecurity knowledge and skills taught in CTF challenges (2021). https://arxiv.org/abs/2101.01421
- NYU CTF Bench. https://arxiv.org/abs/2406.05590
- Tang et al. (2026). https://arxiv.org/abs/2602.20446 · Xi et al. (2026). https://arxiv.org/abs/2603.21551
- Squid Agent (SPL). https://spl.team/blog/squid-agent-csaw/
- CNBC (2013). https://www.cnbc.com/2013/11/08/defcon-capture-the-flag-competition-is-only-for-top-hackers.html · Reuters (2022). https://www.reuters.com/technology/hacker-tournament-brings-together-worlds-best-las-vegas-2022-08-17/
