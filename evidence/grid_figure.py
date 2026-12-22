#!/usr/bin/env python3
"""Overview of a grid check: the whole map, reduced, with every grid window drawn and coloured by the verdicts of two
backends (green CALLED by both, grey QUIET by both, orange any other mix), and the label outline when given.

  python evidence/grid_figure.py MAP.npz MAP_ID KEY.json REPORT_A.json REPORT_B.json OUT.png "Title" [LABELS.png]
"""
import json
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from figures import font

F = 6   # reduction, as the cards


def main(mp, mid, keyp, ra, rb, out, title, labels=None):
    z = np.load(mp)
    m = np.where(z["valid"], z["map"].astype(np.float32), 0.0)
    oy, ox = int(z["region"][0]), int(z["region"][2])
    h, w = m.shape[0] // F, m.shape[1] // F
    small = m[:h * F, :w * F].reshape(h, F, w, F).mean((1, 3))
    hi = np.percentile(small[small > 0], 99.5) if (small > 0).any() else 1.0
    img = Image.fromarray(np.clip(small / hi * 255, 0, 255).astype(np.uint8)).convert("RGB")
    top = 40
    canvas = Image.new("RGB", (img.width + 20, img.height + top + 60), (18, 18, 18))
    canvas.paste(img, (10, top))
    d = ImageDraw.Draw(canvas)
    d.text((10, 8), title, fill=(235, 235, 235), font=font(20))
    if labels:
        lab = np.asarray(Image.open(labels).convert("L")) > 127
        lab = lab[oy:oy + h * F, ox:ox + w * F]
        ls = lab.reshape(lab.shape[0] // F, F, lab.shape[1] // F, F).max((1, 3))
        edge = ls & ~np.pad(ls, 1)[2:, 1:-1] | ls & ~np.pad(ls, 1)[:-2, 1:-1] | ls & ~np.pad(ls, 1)[1:-1, 2:] | \
            ls & ~np.pad(ls, 1)[1:-1, :-2]
        ys, xs = np.nonzero(edge)
        for y, x in zip(ys, xs):
            d.point((10 + x, top + y), fill=(80, 160, 255))
    key = {c["name"]: c for c in json.load(open(keyp))["cards"]}
    A = {c["name"]: c["verdict"] for c in json.load(open(ra))["cards"]}
    B = {c["name"]: c["verdict"] for c in json.load(open(rb))["cards"]}
    for n, c in key.items():
        if c["map"] != mid or c["role"] != "target":
            continue
        y, x = c["yx"]
        y0, x0 = (y - oy) / F, (x - ox) / F
        col = (60, 220, 90) if A[n] == B[n] == "CALLED" else ((150, 150, 150) if A[n] == B[n] == "QUIET" else (255, 150, 40))
        d.rectangle([10 + x0, top + y0, 10 + x0 + 936, top + y0 + 288], outline=col, width=3)
        d.text((14 + x0, top + y0 + 4), f"{n}: {A[n]}/{B[n]}", fill=col, font=font(15))
    d.text((10, top + img.height + 10), "green: CALLED by both backends   grey: QUIET by both   orange: they differ"
           + ("   blue: public ink-label outline" if labels else ""), fill=(200, 200, 200), font=font(16))
    canvas.save(out, optimize=True)
    print(out)


if __name__ == "__main__":
    main(*sys.argv[1:])
