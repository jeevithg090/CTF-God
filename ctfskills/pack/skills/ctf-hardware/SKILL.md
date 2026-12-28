---
name: ctf-hardware
description: >-
  Use when a CTF challenge involves firmware, a captured signal, logic-analyzer traces, or an embedded target, and the goal is to extract data or a flag from it.
---

# Hardware / RF / embedded

*726 write-ups in the dataset, 2011–2026. This skill orients you and points at real past write-ups; the depth lives in those links and in `tools/ctf_recall.py`.*

## First moves (triage)
1. Classify the input: firmware image, RF capture (IQ), a protocol trace (UART/SPI/I2C), or side-channel traces.
2. Firmware -> `binwalk` to unpack and find the filesystem; signals -> decode the protocol/modulation first.
3. Map pins/protocols before interpreting bytes (a logic trace is meaningless without the protocol).

## Common challenge archetypes
- Firmware unpacking and filesystem/secret extraction (`binwalk`, then reverse key binaries).
- Serial-protocol decoding from logic captures (sigrok/PulseView; UART/SPI/I2C).
- RF demodulation and decoding (GNU Radio / URH) to recover transmitted data.
- Side-channel traces (timing/power) pointing at a key.
- Flash dumping / JTAG access (`flashrom`, OpenOCD).

## How solvers usually work
- Decode the physical/link layer first, then treat the recovered bytes like any other artifact.
- GNU Radio / URH for RF; sigrok for wired buses; Ghidra for any extracted firmware binary.

## Standard toolchain
*(ranked by how many write-ups in this category mention each one)*

- [ghidra](https://ghidra-sre.org/) — mentioned in 21 write-ups
- [gnuradio](https://www.gnuradio.org/) — mentioned in 15 write-ups
- [saleae](https://www.saleae.com/) — mentioned in 12 write-ups
- [flashrom](https://flashrom.org/) — mentioned in 12 write-ups
- [sigrok](https://sigrok.org/) — mentioned in 10 write-ups
- [openocd](https://openocd.org/) — mentioned in 7 write-ups

## Representative write-ups (permissively licensed)
- [Resonance Lock_ The Harmonic Multiplier — ApoorvCTF-26-Writeups](https://github.com/CSYClubIIITK/CTF-Writeups/blob/ebaed63c4d9450fa0e1773299e0782414cb88e0b/ApoorvCTF-26-Writeups/Hardware/Resonance Lock_ The Harmonic Multiplier/solution.md)
- [RFID Penetration Testing — Wireless Security](https://github.com/GTekSD/SUASS/blob/705a20c87a9c5a0acf866cb48a3667ec5ef01c15/Wireless Security/RFID Penetration Testing.md)

## Events well-represented here
CTF-challs, business-ctf-2025, niteCTF 2024, Cyber Apocalypse 2021, Hello-CTF, Real World CTF 2018 Finals

## Find more like the challenge in front of you
```bash
python tools/ctf_recall.py "<paste the challenge prompt / notable strings>" --category hardware -k 8
```

> Scope: for authorized CTF practice, learning, and defensive research. Respect each linked write-up's license before reusing its text.
