"""blindline command line.

  blindline pack   SPEC.json --pack DIR --key DIR
  blindline grid   MAP --id ID [--pixel-um 8.64] [--prefix g]          > cards.json
  blindline from-scrollrank windows.json --id ID --top N [--origin Y X] > cards.json
  blindline scan   MAP --other-face MAP2 --known known.json --out DIR --top N --backend NAME ...
  blindline judge  DIR --backend NAME [--model M | --cmd TEMPLATE] --k 3 --journal votes.jsonl
  blindline score  DIR --key KEY.json --journal votes.jsonl --k 3 --out OUTDIR
  blindline verify DIR
"""
from __future__ import annotations

import argparse
import json
import sys

from . import cards as C
from . import judge as J
from . import pack as P
from . import scan as N
from . import score as S
from .mapio import load_map


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="blindline", description="Blind vision-model check of ink-map windows, "
                                 "with known-line and shuffled controls in every pack.")
    sub = ap.add_subparsers(dest="command", required=True)

    a = sub.add_parser("pack", help="build a blind pack and its key from a spec")
    a.add_argument("spec")
    a.add_argument("--pack", required=True)
    a.add_argument("--key", required=True)

    a = sub.add_parser("grid", help="print target cards on a grid over a whole map")
    a.add_argument("map")
    a.add_argument("--id", required=True, help="the map's id in the spec")
    a.add_argument("--pixel-um", type=float, default=8.64)
    a.add_argument("--prefix", default="g")
    a.add_argument("--tifxyz")

    a = sub.add_parser("from-scrollrank", help="print target cards centred on ScrollRank's top windows")
    a.add_argument("windows")
    a.add_argument("--id", required=True)
    a.add_argument("--top", type=int, default=20)
    a.add_argument("--pixel-um", type=float, default=8.64)
    a.add_argument("--origin", type=int, nargs=2, default=(0, 0), metavar=("Y", "X"),
                   help="canvas position of the ScrollRank image's pixel (0, 0)")

    a = sub.add_parser("scan", help="rank both faces of a map, judge the best windows among controls, write one page")
    a.add_argument("map")
    a.add_argument("--other-face", required=True, help="the same surface mapped with the depth order reversed")
    a.add_argument("--known", required=True, help="spec part with your known-line maps and their green and red cards")
    a.add_argument("--out", required=True)
    a.add_argument("--pixel-um", type=float, required=True, help="pixel size of both maps")
    a.add_argument("--top", type=int, default=12, help="cards to judge (default 12); windows below the cut are not judged")
    a.add_argument("--line-find", metavar="REPO", help="also rank with line_find from this clone of "
                   "SirProdigle/pherc0306b-first-letters (its glyph weights are CC BY-NC 4.0)")
    a.add_argument("--prepare-only", action="store_true", help="rank and build the pack, ask no model")
    a.add_argument("--backend", choices=sorted(J.BACKENDS))
    a.add_argument("--model")
    a.add_argument("--cmd")
    a.add_argument("--k", type=int, default=3)
    a.add_argument("--workers", type=int, default=4)
    a.add_argument("--label", default="")

    a = sub.add_parser("judge", help="ask a vision model about every card, state and pass")
    a.add_argument("pack")
    a.add_argument("--backend", required=True, choices=sorted(J.BACKENDS))
    a.add_argument("--model")
    a.add_argument("--cmd", help="command template for the command backend, with {image}, {prompt_file}, {prompt}")
    a.add_argument("--k", type=int, default=3, help="passes per state (default 3)")
    a.add_argument("--journal", required=True)
    a.add_argument("--workers", type=int, default=4)
    a.add_argument("--label", default="")
    a.add_argument("--limit", type=int, help="run at most this many jobs (for a smoke test)")

    a = sub.add_parser("score", help="score a judged pack against its key")
    a.add_argument("pack")
    a.add_argument("--key", required=True)
    a.add_argument("--journal", required=True)
    a.add_argument("--k", type=int, default=3)
    a.add_argument("--out", required=True)

    a = sub.add_parser("verify", help="check a pack's files against pack.json")
    a.add_argument("pack")

    o = ap.parse_args(argv)
    if o.command == "pack":
        r = P.build(json.load(open(o.spec)), o.pack, o.key)
        print(json.dumps(r))
    elif o.command == "grid":
        m = load_map(o.map, o.tifxyz)
        json.dump(P.grid_cards(m, o.id, C.window_px(o.pixel_um), o.prefix), sys.stdout, indent=1)
        print()
    elif o.command == "from-scrollrank":
        json.dump(P.scrollrank_cards(o.windows, o.id, C.window_px(o.pixel_um), o.top, tuple(o.origin)), sys.stdout,
                  indent=1)
        print()
    elif o.command == "scan":
        if not o.prepare_only and not o.backend:
            ap.error("scan needs --backend, or --prepare-only")
        b = None if o.prepare_only else J.make_backend(o.backend, o.model, o.cmd)
        r = N.scan(o.map, o.other_face, o.known, o.out, o.pixel_um, o.top, b, o.k, o.workers, o.label, o.line_find,
                   o.prepare_only)
        print(json.dumps(r))
        if r["status"] == "STOPPED":
            return 75
        return 0 if r["status"] == "PREPARED" or (r["status"] == "VALID" and not r["missing"]) else 4
    elif o.command == "judge":
        b = J.make_backend(o.backend, o.model, o.cmd)
        st = J.run(o.pack, o.journal, b, o.k, o.workers, o.label, o.limit)
        print(json.dumps(st))
        if st.get("stopped"):
            print(f"STOPPED: {st['stopped']}", file=sys.stderr)
            return 75
        return 0 if st["missing"] == 0 or o.limit else 3
    elif o.command == "score":
        res = S.score(o.pack, o.key, o.journal, o.k)
        S.write_reports(res, o.out)
        print(f"{res['status']}: {res['answers']} answers, {res['missing']} missing -> {o.out}/report.md")
        return 0 if res["status"] == "VALID" and not res["missing"] else 4
    elif o.command == "verify":
        m = P.verify(o.pack)
        print(f"OK {m['n_cards']} cards, pack {m['pack_sha256'][:12]}")
    else:
        raise SystemExit(f"unknown command {o.command}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
