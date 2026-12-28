"""`ctf-brain` command-line interface: works with any agent that can run a shell.

    ctf-brain brief   "<challenge text>"   [-k 6] [--excerpt 2] [--json]
    ctf-brain search  "<query>"            [-k 8] [--category web] [--json]
    ctf-brain classify "<challenge text>"  [--json]
    ctf-brain fetch   <doc_id> [<doc_id>…] [--grep REGEX] [--context 4] [--json]   # several ids = one call
    ctf-brain docs    "<query>"            [--set win32-api] [-k 6] [--json]   # official documentation
    ctf-brain docs-fetch <doc_id>          [--grep REGEX] [--context 4] [--json]
    ctf-brain status                        # which brain is loaded (version, build, size, search mode)
    ctf-brain update                        # re-sync the brain from the Hub now
    ctf-brain warm                          # download + load everything, then exit
"""
from __future__ import annotations

import argparse
import json
import sys


def _read(arg: str | None) -> str:
    if arg and arg != "-":
        return arg
    return sys.stdin.read()


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ctf-brain", description="Grounded CTF retrieval for agents.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("brief", "search", "classify"):
        p = sub.add_parser(name)
        p.add_argument("text", nargs="?", help="challenge text, or '-' / omit to read stdin")
        p.add_argument("-k", type=int, default=6 if name != "search" else 8)
        p.add_argument("--json", action="store_true")
        if name == "search":
            p.add_argument("--category", default=None)
        if name == "brief":
            p.add_argument("--excerpt", type=int, default=0,
                           help="also print the opening of the N closest write-ups (one call to start reading)")
    pf = sub.add_parser("fetch")
    pf.add_argument("doc_id", nargs="+", help="one or more doc_ids (read several in one call)")
    pf.add_argument("--json", action="store_true")
    pf.add_argument("--grep", default=None, help="only lines matching this regex, with context")
    pf.add_argument("--context", type=int, default=4)
    sub.add_parser("warm"); sub.add_parser("status"); sub.add_parser("update")
    pp = sub.add_parser("playbook"); pp.add_argument("technique", help="e.g. ret2libc, padding-oracle, xor, sqli")
    pd = sub.add_parser("docs"); pd.add_argument("text", nargs="?"); pd.add_argument("-k", type=int, default=6)
    pd.add_argument("--set", dest="docset", default=None); pd.add_argument("--json", action="store_true")
    pdf = sub.add_parser("docs-fetch"); pdf.add_argument("doc_id"); pdf.add_argument("--json", action="store_true")
    pdf.add_argument("--grep", default=None); pdf.add_argument("--context", type=int, default=4)
    args = ap.parse_args(argv)

    if args.cmd == "playbook":                 # curated steps; needs no brain load
        from .playbooks import render
        print(render(args.technique)); return

    from . import format as F
    from .core import Brain, get_brain
    b = Brain(refresh=True) if args.cmd == "update" else get_brain()

    if args.cmd in ("status", "update"):
        print(json.dumps(b.status(), indent=2)); return
    if args.cmd in ("docs", "docs-fetch"):
        d = b.docs
        if d is None:
            print("no documentation index installed with this brain", file=sys.stderr); sys.exit(1)
        if args.cmd == "docs":
            res = d.search(_read(args.text), k=args.k, docset=args.docset)
            print(json.dumps(res, indent=2) if args.json else F.fmt_docs_search(res, [x["name"] for x in d.cfg["docsets"]]))
        else:
            res = d.fetch(args.doc_id, grep=args.grep, context=args.context)
            if res is None:
                print("not found", file=sys.stderr); sys.exit(1)
            print(json.dumps(res, indent=2) if args.json else F.fmt_docs_fetch(res, args.doc_id))
        return
    if args.cmd == "warm":
        b.classify("warmup aes ecb oracle"); b.search("warmup", k=1)
        print("ctf-brain warm: ready."); return

    if args.cmd == "brief":
        text = _read(args.text); res = b.brief(text, k=args.k, excerpt=max(0, args.excerpt))
        print(json.dumps(res, indent=2) if args.json else F.fmt_brief(text, res, args.k))
    elif args.cmd == "search":
        res = b.search(_read(args.text), k=args.k, category=args.category)
        print(json.dumps(res, indent=2) if args.json else F.fmt_search(res))
    elif args.cmd == "classify":
        res = b.classify(_read(args.text))
        print(json.dumps(res, indent=2) if args.json else F.fmt_classify(res))
    elif args.cmd == "fetch":
        ids = args.doc_id
        if len(ids) > 1:
            res = b.fetch_many(ids, grep=args.grep, context=args.context)
            if not res:
                print("not found", file=sys.stderr); sys.exit(1)
            print(json.dumps(res, indent=2) if args.json else F.fmt_fetch(res, " ".join(ids)))
        else:
            res = b.fetch(ids[0], grep=args.grep, context=args.context)
            if res is None:
                print("not found", file=sys.stderr); sys.exit(1)
            print(json.dumps(res, indent=2) if args.json else F.fmt_fetch(res, ids[0]))


if __name__ == "__main__":
    main()
