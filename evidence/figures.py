#!/usr/bin/env python3
"""Side-by-side figures of a scored pack: each card as the judge saw it (state s0, turned back to map orientation),
with the yes counts of each backend under it.

  python evidence/figures.py PACK_DIR KEY.json OUT.png "Title" REPORT_A.json:LABEL_A [REPORT_B.json:LABEL_B ...] \\
      --cards T306,K306,P306,B306 [--cols 4]
"""
import argparse
import json
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def font(size):
    for p in ("/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def to_map(a, o):
    if o["mirror_lr"]:
        a = a[:, ::-1]
    if o["rot180"]:
        a = a[::-1, ::-1]
    return a


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pack")
    ap.add_argument("key")
    ap.add_argument("out")
    ap.add_argument("title")
    ap.add_argument("reports", nargs="+")
    ap.add_argument("--cards", required=True)
    ap.add_argument("--cols", type=int, default=2)
    o = ap.parse_args()
    key = {c["name"]: c for c in json.load(open(o.key))["cards"]}
    reps = []
    for r in o.reports:
        path, label = r.split(":", 1)
        reps.append((label, {c["name"]: c for c in json.load(open(path))["cards"]}))
    names = o.cards.split(",")
    W, H = 936, 288
    pad, cap = 16, 30 + 26 * len(reps)
    cols = o.cols
    rows = (len(names) + cols - 1) // cols
    top = 50
    canvas = Image.new("RGB", (cols * (W + pad) + pad, top + rows * (H + cap + pad)), (18, 18, 18))
    d = ImageDraw.Draw(canvas)
    d.text((pad, 12), o.title, fill=(235, 235, 235), font=font(24))
    for i, n in enumerate(names):
        c = key[n]
        a = np.asarray(Image.open(os.path.join(o.pack, "s0", f"{c['id']}.png")))
        a = np.ascontiguousarray(to_map(a, c["orientation"]))
        x = pad + (i % cols) * (W + pad)
        y = top + (i // cols) * (H + cap + pad)
        canvas.paste(Image.fromarray(a).convert("RGB"), (x, y))
        what = {"none": "", "phase": ", phases shuffled", "block": ", blocks shuffled"}[c["transform"]]
        d.text((x, y + H + 4), f"{n}: {c['role']}, truth {c['truth']}{what}", fill=(235, 235, 235), font=font(20))
        for j, (label, rep) in enumerate(reps):
            r = rep.get(n)
            if r:
                tot = sum(r["yes"])
                d.text((x, y + H + 30 + 26 * j), f"{label}: yes {tot} of {sum(r['answers'])}  ({r['verdict']})",
                       fill=(170, 200, 255) if j == 0 else (255, 200, 150), font=font(19))
        d.rectangle([x + 10, y + H - 18, x + 10 + 193, y + H - 12], fill=(255, 255, 255))   # 1 cm at 51.84 um/px
        d.text((x + 10, y + H - 40), "1 cm", fill=(255, 255, 255), font=font(16))
    canvas.save(o.out, optimize=True)
    print(o.out)


if __name__ == "__main__":
    main()
