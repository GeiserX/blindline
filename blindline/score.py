"""Score a judged pack against its key, by the fixed bars (see docs/walkthrough.md).

With K passes per state, a card has a yes count from 0 to K in each of the 4 states.

- A state is a **hit** when its yes count is at least ``hit(K) = ceil(0.8 K)``.
- A card is **quiet** when no state is a hit and its total yes over all states is at most ``floor(0.1 * 4K)``.
- The pack is **VALID** when every gate green is a hit in at least 3 of its 4 states, every gate red is quiet, and
  no gate card lacks an answer. Otherwise it is **INVALID** (or **INCOMPLETE** while answers are missing).
- In a VALID pack a target is **CALLED** when it is a hit in at least 2 of its 4 states, **QUIET** when it is quiet,
  and **UNDECIDED** otherwise. In a pack that is not VALID, targets get **NO READING**.

A CALLED target means: this judge, on this day, says a papyrologist would plausibly see a line of writing in the card,
in at least two orientations, while it called the known lines and stayed quiet on the controls of the same pack. It is
not a reading and it does not prove ink.
"""
from __future__ import annotations

import csv
import json
import math
import os

from .judge import check_journal
from .pack import verify

STATE_FLIP = {"s0": (0, 0), "s1": (1, 1), "s2": (0, 1), "s3": (1, 0)}   # (flip top-bottom, flip left-right)
VIEW = {(0, 0): "as map", (1, 1): "turned 180", (0, 1): "mirrored", (1, 0): "flipped"}


def hit_bar(k: int) -> int:
    return math.ceil(0.8 * k)


def quiet_max(k: int) -> int:
    return math.floor(0.1 * 4 * k)


def votes(journal: str) -> dict:
    """(state, card id, pass) -> bool, the first valid answer of each job."""
    out = {}
    for line in open(journal):
        line = line.strip()
        if not line:
            continue
        j = json.loads(line)
        a = j.get("answer")
        if isinstance(a, dict) and isinstance(a.get("line"), bool):
            out.setdefault((j["state"], j["card"], int(j["pass"])), a["line"])
    return out


def score(pack_dir: str, key_path: str, journal: str, k: int) -> dict:
    meta = verify(pack_dir)
    key = json.load(open(key_path))
    if key["pack_sha256"] != meta["pack_sha256"]:
        raise ValueError("the key belongs to another pack")
    check_journal(journal, meta["pack_sha256"])
    v = votes(journal)
    hb, qm = hit_bar(k), quiet_max(k)
    rows, missing_gate, missing_any = [], 0, 0
    for c in key["cards"]:
        counts, answers = [], []
        by_view = {name: 0 for name in VIEW.values()}
        stored = (int(c["orientation"]["rot180"]),
                  int(c["orientation"]["rot180"]) ^ int(c["orientation"]["mirror_lr"]))
        for s in meta["states"]:
            got = [v[(s, c["id"], p)] for p in range(1, k + 1) if (s, c["id"], p) in v]
            counts.append(sum(got))
            answers.append(len(got))
            f = STATE_FLIP[s]
            by_view[VIEW[(f[0] ^ stored[0], f[1] ^ stored[1])]] += sum(got)
        miss = sum(k - a for a in answers)
        missing_any += miss
        if c["role"] in ("green", "red") and c["gate"]:
            missing_gate += miss
        hits = sum(1 for n in counts if n >= hb)
        quiet = hits == 0 and sum(counts) <= qm
        rows.append({**{x: c[x] for x in ("name", "role", "gate", "map", "yx", "transform", "truth")},
                     "id": c["id"], "yes": counts, "answers": answers, "hits": hits, "quiet": quiet,
                     "yes_by_view": by_view})
    green_ok = all(r["hits"] >= 3 for r in rows if r["role"] == "green" and r["gate"])
    red_ok = all(r["quiet"] for r in rows if r["role"] == "red" and r["gate"])
    if missing_gate:
        status = "INCOMPLETE"
    else:
        status = "VALID" if (green_ok and red_ok) else "INVALID"
    for r in rows:
        if r["role"] == "target":
            if status != "VALID" or sum(r["answers"]) < 4 * k:
                r["verdict"] = "NO READING"
            elif r["hits"] >= 2:
                r["verdict"] = "CALLED"
            elif r["quiet"]:
                r["verdict"] = "QUIET"
            else:
                r["verdict"] = "UNDECIDED"
        elif r["role"] == "green":
            r["verdict"] = "called" if r["hits"] >= 3 else "missed"
        else:
            r["verdict"] = "quiet" if r["quiet"] else "not quiet"
    return {"status": status, "k": k, "hit_bar": hb, "quiet_max": qm, "pack_sha256": meta["pack_sha256"],
            "prompt_sha256": meta["prompt_sha256"], "answers": len(v), "missing": missing_any, "cards": rows}


def write_reports(res: dict, out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "report.json"), "w") as f:
        json.dump(res, f, indent=1)
    with open(os.path.join(out_dir, "cards.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["name", "role", "gate", "truth", "map", "y0", "x0", "transform", "s0", "s1", "s2", "s3",
                    "hits", "verdict"])
        for r in res["cards"]:
            w.writerow([r["name"], r["role"], r["gate"], r["truth"] or "", r["map"], r["yx"][0], r["yx"][1],
                        r["transform"], *r["yes"], r["hits"], r["verdict"]])
    lines = [f"# blindline report", "", f"**Pack {res['status']}.** K = {res['k']} answers per state; a state is a hit "
             f"at {res['hit_bar']} of {res['k']}; a card is quiet with no hit and at most {res['quiet_max']} yes in "
             f"all. {res['answers']} answers, {res['missing']} missing.", "",
             "| Card | Role | Truth | Map | Transform | Yes per state (s0, s1, s2, s3) | Verdict |",
             "|---|---|---|---|---|---|---|"]
    for r in res["cards"]:
        lines.append(f"| {r['name']} | {r['role']}{'' if r['gate'] or r['role'] == 'target' else ' (reported)'} | "
                     f"{r['truth'] or ''} | {r['map']} | {r['transform']} | {r['yes']} of {r['k'] if 'k' in r else res['k']} | "
                     f"{r['verdict']} |")
    with open(os.path.join(out_dir, "report.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
