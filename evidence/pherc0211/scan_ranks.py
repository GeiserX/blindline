#!/usr/bin/env python3
"""Where the prize area ranked when `blindline scan --line-find` ranked both faces of windings w032 to w036.

  python evidence/pherc0211/scan_ranks.py collect SCAN_DIR   (SCAN_DIR/w032/scan.json and so on; writes scan_ranks.json)
  python evidence/pherc0211/scan_ranks.py                    (prints the table from scan_ranks.json)

A window counts as prize area when its centre lies on the reading face of w034, inside the strip where the prize surface
meets that winding: y 300 to 840, x 660 to 4240. The strip was measured from the two surfaces, not from the ink.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "scan_ranks.json")


def prize(r):
    y, x = r["centre"]
    return r["winding"] == "w034" and r["face"] == "face" and 300 <= y <= 840 and 660 <= x <= 4240


if sys.argv[1:2] == ["collect"]:
    rows = []
    for w in ("w032", "w033", "w034", "w035", "w036"):
        with open(os.path.join(sys.argv[2], w, "scan.json")) as f:
            rows += [{"winding": w, **{k: r[k] for k in ("ranker", "score", "face", "centre")}} for r in json.load(f)["ranked"]]
    rows.sort(key=lambda r: (r["ranker"], -r["score"]))
    with open(OUT, "w") as f:
        f.write("[\n" + ",\n".join(json.dumps(r) for r in rows) + "\n]\n")
with open(OUT) as f:
    rows = json.load(f)
for ranker in ("scrollrank", "line_find"):
    v = [r for r in rows if r["ranker"] == ranker]
    print(f"{ranker}: {len(v)} windows on five windings, both faces")
    print("  prize area at places", [i for i, r in enumerate(v, 1) if prize(r)])
    print("  first five:", [(r["winding"], r["face"], r["centre"], r["score"]) for r in v[:5]])
