#!/usr/bin/env python3
"""Recount the votes of a pack from its journal and key alone (no card files needed), by the bars of RULE.md.

  python evidence/recount.py KEY.json VOTES.jsonl K

Exit code 0 only when the pack is VALID and no answer is missing. Votes of two judges or
labels, or of another pack than the key's, are refused.
"""
import json
import math
import sys


def main(keyp, votesp, k):
    k = int(k)
    key = json.load(open(keyp))
    v, judges = {}, set()
    for line in open(votesp):
        j = json.loads(line)
        if j.get("pack_sha256", key["pack_sha256"]) != key["pack_sha256"]:
            raise SystemExit("REFUSED: votes of another pack")
        judges.add((j.get("judge") or ("untagged", j.get("backend"), j.get("model")), j.get("label") or ""))
        a = j.get("answer")
        if isinstance(a, dict) and isinstance(a.get("line"), bool):
            v.setdefault((j["state"], j["card"], int(j["pass"])), a["line"])
    if len(judges) > 1:
        raise SystemExit("REFUSED: votes of more than one judge")
    hb, qm = math.ceil(0.8 * k), math.floor(0.4 * k)
    ok, missing = True, 0
    for c in key["cards"]:
        ys = [sum(v.get((s, c["id"], p), False) for p in range(1, k + 1)) for s in ("s0", "s1", "s2", "s3")]
        n = sum(1 for s in ("s0", "s1", "s2", "s3") for p in range(1, k + 1) if (s, c["id"], p) in v)
        missing += 4 * k - n
        hits = sum(y >= hb for y in ys)
        quiet = hits == 0 and sum(ys) <= qm
        if c["role"] == "green" and c["gate"] and hits < 3 or c["role"] == "red" and c["gate"] and not quiet:
            ok = False
        word = ("CALLED" if hits >= 2 else "QUIET" if quiet else "UNDECIDED") if c["role"] == "target" else \
            ("called" if hits >= 3 else "missed") if c["role"] == "green" else ("quiet" if quiet else "not quiet")
        print(f"{c['name']:>12} {c['role']:>6} {str(c.get('truth')):>8} yes {ys} of {k} ({n} answers)  {word}")
    status = "INCOMPLETE" if missing else "VALID" if ok else "INVALID"
    print(status, f"- {len(v)} answers")
    return 0 if status == "VALID" else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
