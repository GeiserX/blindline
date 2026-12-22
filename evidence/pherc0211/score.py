#!/usr/bin/env python3
"""Pool the two PHerc0211 parts of one judge and apply the bars of RULE-0211.md.

  python evidence/pherc0211/score.py C        (or G; reads evidence/keys, votes and specs)

The packs must first pass their own gates. A card whose pack gave no reading counts as NO READING, never as quiet.
Exit code: 0 when both bars pass, 1 when one fails or the first part misses known text, 2 when there is no reading.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
E = os.path.dirname(HERE)
K = 3
BLANK = ("oblique cut", "other face", "shuffled")
SURFACES = ("v9_", "v6_", "w034_")


def pack_rows(part, judge):
    """[(name, yes per state, verdict)] and the pack status, from the key and the votes alone."""
    key = json.load(open(os.path.join(E, "keys", f"0211-{part}.key.json")))
    votes = {}
    for line in open(os.path.join(E, "votes", f"0211-{part}-{judge}.jsonl")):
        j = json.loads(line)
        if j["pack_sha256"] != key["pack_sha256"]:
            raise SystemExit("votes of another pack")
        a = j.get("answer")
        if isinstance(a, dict) and isinstance(a.get("line"), bool):
            votes.setdefault((j["card"], j["state"], j["pass"]), a["line"])
    rows, ok = [], True
    for c in key["cards"]:
        got = [[votes.get((c["id"], s, p)) for p in range(1, K + 1)] for s in ("s0", "s1", "s2", "s3")]
        full = all(v is not None for g in got for v in g)
        yes = [sum(bool(v) for v in g) for g in got]
        hits = sum(y >= math.ceil(0.8 * K) for y in yes)
        quiet = hits == 0 and sum(yes) <= math.floor(0.4 * K)
        if c["role"] == "target":
            rows.append((c["name"], yes, "NO READING" if not full else "CALLED" if hits >= 2 else "QUIET" if quiet else "UNDECIDED"))
        else:
            ok &= full and (hits >= 3 if c["role"] == "green" else quiet)
    return rows if ok else [(n, y, "NO READING") for n, y, _ in rows], "VALID" if ok else "NOT VALID"


def main(judge):
    group = json.load(open(os.path.join(E, "specs", "0211.groups.json")))
    rows = []
    for part in ("pilot", "main"):
        if not os.path.exists(os.path.join(E, "votes", f"0211-{part}-{judge}.jsonl")):
            print(f"0211-{part}: no votes. The rule needs both parts.\n\nNO READING")
            return 2
        r, status = pack_rows(part, judge)
        print(f"0211-{part}: {status}")
        rows += r
        if part == "pilot" and any(s == "NO READING" for _, _, s in r):
            print("\nNO READING")
            return 2
        missed = [a for a, _, s in r if a in ("v9_a", "v9_f") and s != "CALLED"]
        if part == "pilot" and status == "VALID" and missed:
            print(f"\nSTOP: the first part missed known text: {missed}. The main part does not count for this judge.")
            return 1
    print("\n| Group | Cards | CALLED | UNDECIDED | QUIET | No reading |\n|---|---|---|---|---|---|")
    n = {}
    for g in dict.fromkeys(group.values()):
        v = [x[2] for x in rows if group[x[0]] == g]
        n[g] = [len(v)] + [v.count(s) for s in ("CALLED", "UNDECIDED", "QUIET", "NO READING")]
        print(f"| {g} | " + " | ".join(map(str, n[g])) + " |")
    print("\nNot quiet, blank cards:", [(a, y, s) for a, y, s in rows if group[a] in BLANK and s != "QUIET"])
    print("Not called, text cards:", [(a, y, s) for a, y, s in rows if group[a] == "text" and s != "CALLED"])
    if not rows or any(s == "NO READING" for _, _, s in rows):
        print("\nNO READING")
        return 2
    text = [a for a, _, s in rows if group[a] == "text" and s == "CALLED"]
    det = len(text) >= 9 and all(any(a.startswith(p) for a in text) for p in SURFACES)
    blank, false = (sum(n[g][i] for g in BLANK if g in n) for i in (0, 1))
    fc = false <= 0.05 * blank
    print(f"\nDetection: {len(text)} of {n['text'][0]} called: {'PASS' if det else 'FAIL'}")
    print(f"False calls: {false} of {blank}: {'PASS' if fc else 'FAIL'}")
    return 0 if det and fc else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
