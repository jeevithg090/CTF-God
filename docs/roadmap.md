# Roadmap

Open work, most valuable first. Pick one up by opening an issue.

## Measure the right thing
- Evaluate retrieval against the full index with short, agent-style queries. Current numbers come from a small
  corpus with queries taken from the write-ups, so they look better than real use.
- Exclude a benchmark's own write-ups during evaluation.
- Compare agent solve rates with and without the brain. Nothing measures this yet.

## Better retrieval
- Split long write-ups into chunks. Today one vector covers only the opening, not the exploit.
- Train with hard negatives, and remove the challenge description from the passage it is paired with.
- Rerank the top results with a small cross-encoder.
- Let `ctf_brief` read challenge files, such as ELF protections or a pcap summary.
- Return the solver script first, rather than the introduction.

## Better data
- Run the optional Claude labeling pass in the notebook, so classifiers stop learning from regex labels alone.
- Remove near-duplicates during `sync`. Only `build` does this now.
- Add technique labels for the categories that have none: ai, cloud, mobile, game, pentest, ppc and hardware.
- Re-visit active repositories. A finished job is never crawled again.

## Engineering
- Generate the notebook's inlined taxonomy and text helpers from `ctfml/`.
- Add solver-focused references to the documentation index: man pages, glibc, pwntools, angr and z3.
