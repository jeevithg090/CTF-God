---
name: ctf-stego
description: >-
  Use when a CTF challenge hides data inside a media file (image, audio, video) and the goal is to extract the concealed content.
---

# Steganography (stego)

*545 write-ups in the dataset, 2013–2026. This skill orients you and points at real past write-ups; the depth lives in those links and in `tools/ctf_recall.py`.*

## First moves (triage)
1. Start with metadata and structure: `exiftool`, `binwalk`, and a look for appended data after the end marker.
2. For images, try bit-plane and channel views (`zsteg` for PNG/BMP, Stegsolve/Aperisolve) before guessing passwords.
3. For audio, inspect the spectrogram (Sonic Visualiser / Audacity) — hidden text often appears visually.

## Common challenge archetypes
- Appended archives/files after a valid image (carve them out).
- LSB and bit-plane encodings in images (`zsteg`, Stegsolve).
- Password-protected embedding (`steghide`, `outguess`) when a password is findable from context.
- Spectrogram-encoded messages in audio.
- Metadata/EXIF-hidden strings and polyglot files.

## How solvers usually work
- Run the cheap automated passes first (aperisolve/zsteg/binwalk) before manual bit-twiddling.
- Treat a 'password' as something the challenge gives you elsewhere, not something to brute-force.

## Standard toolchain
*(ranked by how many write-ups in this category mention each one)*

- [steghide](https://steghide.sourceforge.net/) — mentioned in 119 write-ups
- [zsteg](https://github.com/zed-0xff/zsteg) — mentioned in 82 write-ups
- [exiftool](https://exiftool.org/) — mentioned in 73 write-ups
- [binwalk](https://github.com/ReFirmLabs/binwalk) — mentioned in 66 write-ups
- [stegsolve](http://www.caesum.com/handbook/stego.htm) — mentioned in 53 write-ups
- [outguess](https://github.com/resurrecting-open-source-projects/outguess) — mentioned in 30 write-ups
- [aperisolve](https://www.aperisolve.com/) — mentioned in 11 write-ups

## Representative write-ups (permissively licensed)
- [System_Hacking — modules](https://github.com/Aftab700/CEH_Notes/blob/fb02a822550e72a31cfa8c14d482a96c5d30ea50/modules/System_Hacking.md)
- [images — techniques](https://github.com/Zeecka/AperiSolve/blob/4e9f3944a4706c36ee5ffd8d04b0713fb5694a5c/aperisolve/wiki_content/en/techniques/images.md)
- [audio — techniques](https://github.com/Zeecka/AperiSolve/blob/4e9f3944a4706c36ee5ffd8d04b0713fb5694a5c/aperisolve/wiki_content/en/techniques/audio.md)

## Events well-represented here
ShaktiCTF20, RingZer0-CTF-Writeup, 2020-Qualifiers, CTF-challs, School CTF 2015, UMDCTF 2021, HICyberCon, DEADFACE CTF 2024

## Find more like the challenge in front of you
```bash
python tools/ctf_recall.py "<paste the challenge prompt / notable strings>" --category stego -k 8
```

> Scope: for authorized CTF practice, learning, and defensive research. Respect each linked write-up's license before reusing its text.
