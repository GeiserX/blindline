#!/usr/bin/env python3
"""Apply the bars of the flat-blank rule to the votes of one judge.

  python score.py KEY.json GROUPS.json VOTES.jsonl [--no-bar]

--no-bar is for the second row (the same PHerc0211 windows on maps of another ink model). It prints counts and never a pass.
GROUPS.json: card name -> {"kind": "text" | "text other face" | "blank", "scroll", "surface"}.
Exit code: 0 pass (or, with --no-bar, a row that counts), 1 fail, 2 no reading.
"""
import json
import math
import sys

K, STATES = 3, ("s0", "s1", "s2", "s3")
UNSEEN = "PHerc0211"
MAX_RATE, MAX_UNSEEN = 0.05, 1              # bar A: share of all counted blanks. Bar B: calls on the unseen scroll
TEXT_NEEDED = 2                             # of the 3 known-text windows of a scroll


def cdf(k, n, p):
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


def interval(k, n, a=0.05):
    """exact (Clopper-Pearson) interval"""
    def solve(f):
        lo, hi = 0.0, 1.0
        for _ in range(60):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if f(m) else (lo, m)
        return lo
    if not n:
        return 0.0, 1.0
    return (0.0 if k == 0 else solve(lambda p: 1 - cdf(k - 1, n, p) < a / 2)), (1.0 if k == n else solve(lambda p: cdf(k, n, p) > a / 2))


def verdicts(key, lines):
    """{name: (yes per state, verdict)} and whether every gate held. A missing answer is never quiet."""
    votes, labels = {}, set()
    for j in lines:
        if j["pack_sha256"] != key["pack_sha256"]:
            raise SystemExit("votes of another pack")
        labels.add((j.get("judge"), j.get("label")))
        a = j.get("answer")
        if isinstance(a, dict) and isinstance(a.get("line"), bool):
            if votes.setdefault((j["card"], j["state"], j["pass"]), a["line"]) != a["line"]:
                raise SystemExit("two different answers for one question")
    if len(labels) > 1:
        raise SystemExit("votes of more than one judge")
    out, ok = {}, True
    for c in key["cards"]:
        got = [[votes.get((c["id"], s, p)) for p in range(1, K + 1)] for s in STATES]
        full = all(v is not None for g in got for v in g)
        yes = [sum(bool(v) for v in g) for g in got]
        hits = sum(y >= math.ceil(0.8 * K) for y in yes)
        quiet = hits == 0 and sum(yes) <= math.floor(0.4 * K)
        if c["role"] == "target":
            out[c["name"]] = (yes, "NO READING" if not full else "CALLED" if hits >= 2 else "QUIET" if quiet else "UNDECIDED")
        else:
            ok &= full and (hits >= 3 if c["role"] == "green" else quiet)
    return out, ok


def row(name, v):
    n, k = len(v), v.count("CALLED")
    lo, hi = interval(k, n)
    return f"| {name} | {n} | {k} | {v.count('UNDECIDED')} | {v.count('QUIET')} | {100 * lo:.1f}% to {100 * hi:.1f}% |"


def score(key, group, lines, bars=True):
    v, ok = verdicts(key, lines)
    if set(v) != set(group):
        raise SystemExit("the key and the groups name different cards")
    if not ok or any(s == "NO READING" for _, s in v.values()):
        print("NO READING: a control failed or an answer is missing")
        return 2

    def of(kind, scroll=None):
        return [n for n, g in group.items() if g["kind"] == kind and scroll in (None, g["scroll"])]
    scrolls = sorted({g["scroll"] for g in group.values()}, key=lambda s: (s != UNSEEN, s))
    counted = []
    for s in scrolls:
        t = [v[n][1] for n in of("text", s)]
        if t.count("CALLED") >= TEXT_NEEDED:
            counted.append(s)
        print(f"{s}: known text {t.count('CALLED')} of {len(t)} called: blanks {'counted' if s in counted else 'reported, NOT counted'}")
    print("\n| Blanks | Cards | CALLED | UNDECIDED | QUIET | Exact 95% interval |\n|---|---|---|---|---|---|")
    for s in scrolls:
        print(row(s + (" (unseen)" if s == UNSEEN else " (seen)"), [v[n][1] for n in of("blank", s)]))
    seen = [v[n][1] for s in scrolls if s != UNSEEN for n in of("blank", s)]
    if seen:
        print(row("seen scrolls together", seen))
    allb = of("blank")
    print(row("all", [v[n][1] for n in allb]))
    use = [n for s in counted for n in of("blank", s)]
    print(row("all counted", [v[n][1] for n in use]))

    def grouped(names):
        """one verdict per surface: CALLED if any of its cards is called"""
        surf = {}
        for n in names:
            surf.setdefault((group[n]["scroll"], group[n]["surface"]), []).append(v[n][1])
        return ["CALLED" if "CALLED" in x else "QUIET" if set(x) == {"QUIET"} else "UNDECIDED" for x in surf.values()]
    for s in scrolls:
        print(row(f"{s}, surfaces as groups", grouped(of("blank", s))))
    if seen:
        print(row("seen scrolls together, surfaces as groups", grouped([n for n in allb if group[n]["scroll"] != UNSEEN])))
    print(row("all, surfaces as groups", grouped(allb)))
    if of("text other face"):
        print(row("other faces of the text windows, no bar", [v[n][1] for n in of("text other face")]))
    print("\nBlanks not quiet:", [(n, *v[n]) for n in allb if v[n][1] != "QUIET"])
    if UNSEEN not in counted:
        print("\nNO READING on an unseen scroll: no pass is possible")
        return 2
    if not bars:
        print("\nNo bar for this row.")
        return 0
    a = sum(v[n][1] == "CALLED" for n in use)
    b = sum(v[n][1] == "CALLED" for n in of("blank", UNSEEN))
    A, B = a <= MAX_RATE * len(use), b <= MAX_UNSEEN
    print(f"\nBar A, all counted: {a} of {len(use)}: {'PASS' if A else 'FAIL'}\nBar B, {UNSEEN}: {b} of {len(of('blank', UNSEEN))}: {'PASS' if B else 'FAIL'}")
    return 0 if A and B else 1


if __name__ == "__main__":
    k, g, f = sys.argv[1:4]
    if sys.argv[4:] not in ([], ["--no-bar"]):
        raise SystemExit(__doc__)
    sys.exit(score(json.load(open(k)), json.load(open(g)), [json.loads(x) for x in open(f)], not sys.argv[4:]))
