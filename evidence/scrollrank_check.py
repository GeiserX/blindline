#!/usr/bin/env python3
"""Run ScrollRank (MIT, https://github.com/FrankTheRope/scrollrank) with its default settings on the six evidence maps
and report where the windows over known text rank, so blindline can read its output instead of shipping a ranker.

  python evidence/scrollrank_check.py MAPS_DIR W058_LABELS_DIR OUT_DIR

A ScrollRank window "holds known text" when its box overlaps the known-text window of the scroll (306B, 343) by at
least half the ScrollRank box, or holds at least 1% label pixels (w058). The other face holds no known text.
"""
import json
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_specs import SCROLLS, WPX  # noqa: E402


def main(md, labdir, out):
    import tifffile
    from PIL import Image
    lab = np.asarray(Image.open(os.path.join(labdir, "inklabels.png")).convert("L")) > 127
    os.makedirs(out, exist_ok=True)
    rows = []
    for s, v in SCROLLS.items():
        for face in (v["read"], v["other"]):
            z = np.load(os.path.join(md, f"{v['file']}__argusrot__{face}.npz"))
            img = np.where(z["valid"], z["map"].astype(np.float32), 0.0)
            oy, ox = int(z["region"][0]), int(z["region"][2])
            name = f"{s}_{'read' if face == v['read'] else 'other'}"
            tif = os.path.join(out, f"{name}.tif")
            mask = os.path.join(out, f"{name}_mask.png")
            tifffile.imwrite(tif, img)
            Image.fromarray((z["valid"] * 255).astype(np.uint8)).save(mask)
            od = os.path.join(out, name)
            subprocess.run(["scrollrank", "score", tif, "--pixel-size-um", "8.64", "--mask", mask, "--top-k", "1000",
                            "--out", od], check=True, capture_output=True)
            wins = json.load(open(os.path.join(od, "windows.json")))["top_windows"]
            ty, tx = v["text"]
            for rank, w in enumerate(wins, 1):
                y0, x0, y1, x1 = w["y0"] + oy, w["x0"] + ox, w["y1"] + oy, w["x1"] + ox
                area = (y1 - y0) * (x1 - x0)
                if face != v["read"]:
                    truth = "other face"
                elif s == "058":
                    p, q, a, b = max(0, y0), min(lab.shape[0], y1), max(0, x0), min(lab.shape[1], x1)
                    share = lab[p:q, a:b].sum() / area if q > p and b > a else 0.0
                    truth = "text" if share >= 0.01 else ("blank" if share == 0 else "partial")
                else:
                    dy = max(0, min(y1, ty + WPX[0]) - max(y0, ty))
                    dx = max(0, min(x1, tx + WPX[1]) - max(x0, tx))
                    truth = "text" if dy * dx >= 0.5 * area else "unknown"
                rows.append({"map": name, "rank": rank, "of": len(wins), "score": round(w["score"], 4),
                             "box": [y0, x0, y1, x1], "truth": truth})
    json.dump(rows, open(os.path.join(out, "scrollrank_rows.json"), "w"), indent=1)
    print("| Map | Windows | Text windows | Text windows in top 3 | Best rank of a text window | Top score, text | Top score, not text |")
    print("|---|---|---|---|---|---|---|")
    for name in sorted({r["map"] for r in rows}):
        rr = [r for r in rows if r["map"] == name]
        t = [r for r in rr if r["truth"] == "text"]
        nt = [r for r in rr if r["truth"] != "text"]
        print(f"| {name} | {len(rr)} | {len(t)} | {sum(1 for r in t if r['rank'] <= 3)} | "
              f"{min((r['rank'] for r in t), default='-')} | {max((r['score'] for r in t), default='-')} | "
              f"{max((r['score'] for r in nt), default='-')} |")
    # pooled across faces of each scroll: do the reading-face text windows outrank the other face?
    print()
    for s in SCROLLS:
        rr = [r for r in rows if r["map"].startswith(s + "_")]
        rr.sort(key=lambda r: -r["score"])
        top = rr[:5]
        print(f"{s}: top 5 by score across both faces: " + ", ".join(f"{r['map']}:{r['truth']}:{r['score']}" for r in top))


if __name__ == "__main__":
    main(*sys.argv[1:4])
