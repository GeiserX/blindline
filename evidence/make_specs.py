#!/usr/bin/env python3
"""Write the specs of the public evidence packs, by the rule in evidence/RULE.md. No vote, no card image is read.

  python evidence/make_specs.py MAPS_DIR W058_LABELS_DIR OUT_DIR

MAPS_DIR holds the Argus V3 rot maps <scroll>__argusrot__<face>.npz (map, valid, region, canvas). The labels are the
public ink labels of PHerc1447 w058 (inklabels.png, on the w058 canvas). Every window is in canvas pixels.
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from blindline import cards as C          # noqa: E402
from blindline import pack as P           # noqa: E402
from blindline.mapio import load_map      # noqa: E402

WPX = C.window_px(8.64)                    # (1728, 5616)
QUARTER = WPX[1] // 4                      # 1404 px
# Known-text windows, fixed in our earlier work from the published letter positions (306B, 343) and the public ink
# labels (1447 w058), before this pack existed. Reading faces as measured for these maps.
SCROLLS = {
    "306": {"file": "l306", "read": "fwd", "other": "rev", "text": (-28, 1978)},
    "343": {"file": "l343", "read": "rev", "other": "fwd", "text": (267, 380)},
    "058": {"file": "w058", "read": "rev", "other": "fwd", "text": (2592, -702), "blank": (432, 3510)},
}


def maps_block(md):
    out = {}
    for s, v in SCROLLS.items():
        out[f"s{s}r"] = {"path": os.path.join(md, f"{v['file']}__argusrot__{v['read']}.npz")}
        out[f"s{s}o"] = {"path": os.path.join(md, f"{v['file']}__argusrot__{v['other']}.npz")}
    return out


def validation_spec(md):
    cards = []
    for s, v in SCROLLS.items():
        y, x = v["text"]
        cards += [
            {"name": f"T{s}", "role": "green", "map": f"s{s}r", "yx": [y, x], "truth": "text"},
            {"name": f"T{s}q", "role": "green", "gate": False, "map": f"s{s}r", "yx": [y, x + QUARTER],
             "truth": "text"},
            {"name": f"K{s}", "role": "red", "map": f"s{s}o", "yx": [y, x], "truth": "blank"},
            {"name": f"P{s}", "role": "red", "map": f"s{s}r", "yx": [y, x], "transform": "phase", "truth": "blank"},
            {"name": f"B{s}", "role": "red", "map": f"s{s}r", "yx": [y, x], "transform": "block", "truth": "blank"},
        ]
        if "blank" in v:
            by, bx = v["blank"]
            cards += [{"name": f"N{s}", "role": "red", "map": f"s{s}r", "yx": [by, bx], "truth": "blank"},
                      {"name": f"N{s}o", "role": "red", "map": f"s{s}o", "yx": [by, bx], "truth": "blank"}]
    return {"pixel_um": 8.64, "seed": 20261222, "levels_from": "T306", "maps": maps_block(md), "cards": cards}


def overlap_share(a, b):
    """area of window a inside window b, as a share of the window area"""
    (ay, ax), (by, bx) = a, b
    dy = max(0, min(ay + WPX[0], by + WPX[0]) - max(ay, by))
    dx = max(0, min(ax + WPX[1], bx + WPX[1]) - max(ax, bx))
    return dy * dx / float(WPX[0] * WPX[1])


def label_share(lab, y, x):
    H, W = lab.shape
    p, q, r, s = max(0, y), min(H, y + WPX[0]), max(0, x), min(W, x + WPX[1])
    if q <= p or s <= r:
        return 0.0
    return float(lab[p:q, r:s].sum()) / float(WPX[0] * WPX[1])


def search_spec(md, labdir):
    from PIL import Image
    lab = np.asarray(Image.open(os.path.join(labdir, "inklabels.png")).convert("L")) > 127
    cards, truth_log = [], []
    for s, v in SCROLLS.items():
        for face in ("r", "o"):
            mid = f"s{s}{face}"
            m = load_map(maps_block(md)[mid]["path"])
            for c in P.grid_cards(m, mid, WPX, prefix=f"{mid}_"):
                y, x = c["yx"]
                if face == "o":
                    t, why = "blank", "other face"
                elif s == "058":
                    ls = label_share(lab, y, x)
                    t = "text" if ls >= 0.01 else ("blank" if ls == 0 else "partial")
                    why = f"label share {ls:.4f}"
                else:
                    ov = overlap_share((y, x), v["text"])
                    t, why = ("text" if ov >= 0.5 else "unknown"), f"overlap with known window {ov:.3f}"
                c["truth"] = t
                cards.append(c)
                truth_log.append({"name": c["name"], "yx": c["yx"], "truth": t, "why": why})
    for s in ("306", "343"):
        y, x = SCROLLS[s]["text"]
        cards += [{"name": f"G{s}", "role": "green", "map": f"s{s}r", "yx": [y, x], "truth": "text"},
                  {"name": f"R{s}", "role": "red", "map": f"s{s}o", "yx": [y, x], "truth": "blank"}]
    return ({"pixel_um": 8.64, "seed": 20261223, "levels_from": "G306", "maps": maps_block(md), "cards": cards},
            truth_log)


def main(md, labdir, out):
    os.makedirs(out, exist_ok=True)
    v = validation_spec(md)
    s, log = search_spec(md, labdir)
    json.dump(v, open(os.path.join(out, "validation.spec.json"), "w"), indent=1)
    json.dump(s, open(os.path.join(out, "search.spec.json"), "w"), indent=1)
    json.dump(log, open(os.path.join(out, "search.truth.json"), "w"), indent=1)
    print(f"validation: {len(v['cards'])} cards; search: {len(s['cards'])} cards")
    for r in log:
        print(f"  {r['name']:>12} {str(r['yx']):>14} {r['truth']:>8}  {r['why']}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
