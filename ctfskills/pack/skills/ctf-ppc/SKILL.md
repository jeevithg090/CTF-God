---
name: ctf-ppc
description: >-
  Use for CTF Programming / PPC challenges: algorithmic challenges under time or scale pressure, and 'solve 1000 of these' automation gates.
---

# Programming / PPC

*636 write-ups in the dataset, 2000–2025. This skill orients you and points at real past write-ups; the depth lives in those links and in `tools/ctf_recall.py`.*

## First moves (triage)
1. Automate the I/O loop first (parse the server's prompt, send the answer, repeat).
2. Pick the right algorithm/complexity for the input size before coding.
3. Test on the provided small case, then let it run against the full set.

## Representative write-ups (permissively licensed)
- [perl — application-security](https://github.com/The-Art-of-Hacking/h4cker/blob/131f5089c5540ebf8d22f567952ddacd957d2d1b/cybersecurity-domains/application-security/programming-and-scripting-for-cybersecurity/perl.md)
- [src_link — professional_courses](https://github.com/AngelKitty/review_the_national_post-graduate_entrance_examination/blob/8812779a7a4ce185a531d120562d5194b697c0c9/books_and_notes/professional_courses/data_structures_and_algorithms/sources/cpp_code/course_code/src_link/dsa.cs.tsinghua.edu.cn/_deng/ds/src_link/index.html)
- [basic_programming_resources — application-security](https://github.com/The-Art-of-Hacking/h4cker/blob/131f5089c5540ebf8d22f567952ddacd957d2d1b/cybersecurity-domains/application-security/programming-and-scripting-for-cybersecurity/basic_programming_resources.md)
- [python-security — cheat-sheets](https://github.com/The-Art-of-Hacking/h4cker/blob/131f5089c5540ebf8d22f567952ddacd957d2d1b/training-reference/cheat-sheets/scripting/python-security.md)
- [secure-coding — defenses](https://github.com/The-Art-of-Hacking/h4cker/blob/131f5089c5540ebf8d22f567952ddacd957d2d1b/cybersecurity-domains/offensive-security/buffer-overflow-examples/defenses/secure-coding.md)
- [bash — cheat-sheets](https://github.com/The-Art-of-Hacking/h4cker/blob/131f5089c5540ebf8d22f567952ddacd957d2d1b/training-reference/cheat-sheets/scripting/bash.md)

## Events well-represented here
CTF-notes, ABCTF 2016, CTFlearn-Writeups, easyctf-2015, SunshineCTF 2022, SunshineCTF 2023, TAMUctf 18, business-ctf-2025

## Find more like the challenge in front of you
```bash
python tools/ctf_recall.py "<paste the challenge prompt / notable strings>" --category ppc -k 8
```

> Scope: for authorized CTF practice, learning, and defensive research. Respect each linked write-up's license before reusing its text.
