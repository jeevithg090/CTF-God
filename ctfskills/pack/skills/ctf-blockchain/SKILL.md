---
name: ctf-blockchain
description: >-
  Use when a CTF challenge deploys a smart contract (usually Solidity/EVM) and the goal is to manipulate its state or drain it by exploiting a logic or access flaw.
---

# Smart contracts / blockchain

*953 write-ups in the dataset, 2014–2026. This skill orients you and points at real past write-ups; the depth lives in those links and in `tools/ctf_recall.py`.*

## First moves (triage)
1. Read the contract source and the win condition (often an `isSolved()` the challenge checks).
2. Set up a local toolchain (Foundry/`cast`, or Hardhat/web3.py) pointed at the provided RPC and player key.
3. Static-scan with `slither` to surface the obvious classes before reasoning by hand.

## Common challenge archetypes
- Reentrancy and checks-effects-interactions violations.
- Broken access control / unprotected initializers / `delegatecall` misuse.
- Arithmetic and accounting flaws, price/oracle manipulation.
- Bad randomness (block values), signature replay, and storage-collision bugs.

## How solvers usually work
- Write an attacker contract or a `cast`/web3 script; test against a local fork before the live instance.
- Confirm the win condition flips on a local fork, then run once against the real deployment.

## Standard toolchain
*(ranked by how many write-ups in this category mention each one)*

- [foundry](https://github.com/foundry-rs/foundry) — mentioned in 120 write-ups
- [cast](https://book.getfoundry.sh/cast/) — mentioned in 99 write-ups
- [etherscan](https://etherscan.io/) — mentioned in 81 write-ups
- [hardhat](https://hardhat.org/) — mentioned in 65 write-ups
- [remix](https://remix.ethereum.org/) — mentioned in 44 write-ups
- [slither](https://github.com/crytic/slither) — mentioned in 13 write-ups
- [web3py](https://github.com/ethereum/web3.py) — mentioned in 9 write-ups

## Representative write-ups (permissively licensed)
- [Web3笔记 — NoobCTF 0x1](https://github.com/Lo4pca/NoobCTF/blob/2d121bb3af32c667ea8253ee17fa88c80ae5e4c0/笔记/Web3/Web3笔记.md)
- [Blockchain](https://github.com/tyd2000/CTFwriteUp/blob/2c72522d058557bcd114e97c9dbc9652ec0d4cdb/Blockchain.md)
- [2017-03 — audits](https://github.com/sajjadium/ctf-archives/blob/e1531e41772d80b034bd2dc171b47773008e9c51/ctfs/BlazCTF/2023/Eazy_NFT/project/lib/openzeppelin-contracts/audits/2017-03.md)
- [[CTF]_Blockchain — CTF-detailed-writeups](https://github.com/kokifish/CTF-detailed-writeups/blob/beddb05fe80b82f17fdd799b162281e74279625a/[CTF]_Blockchain.md)
- [smart-contract-web3-attacks — techniques](https://github.com/Encod3d-Sec/TORCH/blob/d21b6c94982cec09c88ae9c0e98f4e3865de7148/wiki/techniques/blockchain/smart-contract-web3-attacks.md)

## Events well-represented here
Paradigm CTF 2023, Web3-CTF-Intensive-CoLearning, Ethernaut CTF 2024, ctf-challenges, Ha2ryzhang, Ching367436, CTF-notes

## Find more like the challenge in front of you
```bash
python tools/ctf_recall.py "<paste the challenge prompt / notable strings>" --category blockchain -k 8
```

> Scope: for authorized CTF practice, learning, and defensive research. Respect each linked write-up's license before reusing its text.
