#!/usr/bin/env python3
"""Make a small synthetic example: two ink maps (a face with rows of letter-sized marks, and its blank other face) and
a spec with a target grid. Nothing here is scroll data.

  python examples/synthetic.py OUTDIR
"""
import json
import os
import sys

import numpy as np


def text_face(rng, h=2400, w=9000):
    a = rng.normal(0.08, 0.04, (h, w))
    yy, xx = np.mgrid[0:h, 0:w]
    for row in range(300, h - 200, 560):            # rows of marks ~ 4.8 mm apart at 8.64 um
        x = 200
        while x < w - 300:
            r = rng.integers(70, 160)                 # marks ~ 1.2 to 2.8 mm
            cy, cx = row + rng.integers(-25, 25), x + r
            ring = np.abs(np.hypot(yy[cy - 200:cy + 200, cx - 200:cx + 200] - cy,
                                   xx[cy - 200:cy + 200, cx - 200:cx + 200] - cx) - r * 0.7) < r * 0.25
            a[cy - 200:cy + 200, cx - 200:cx + 200] += 0.6 * ring
            x += 2 * r + rng.integers(60, 200)
    return np.clip(a, 0, 1).astype(np.float32)


def blank_face(rng, h=2400, w=9000):
    a = rng.normal(0.1, 0.05, (h, w))
    k = np.ones(41) / 41                                 # fibre-like streaks along x
    a = np.apply_along_axis(lambda r: np.convolve(r, k, "same"), 1, a)
    return np.clip(a * 2.0, 0, 1).astype(np.float32)


def main(out):
    os.makedirs(out, exist_ok=True)
    rng = np.random.default_rng(7)
    np.save(os.path.join(out, "text_face.npy"), text_face(rng))
    np.save(os.path.join(out, "blank_face.npy"), blank_face(rng))
    spec = {
        "pixel_um": 8.64, "seed": 1, "levels_from": "LINE",
        "maps": {"text": {"path": os.path.join(out, "text_face.npy")},
                 "blank": {"path": os.path.join(out, "blank_face.npy")}},
        "cards": [
            {"name": "LINE", "role": "green", "map": "text", "yx": [100, 400]},
            {"name": "OTHER", "role": "red", "map": "blank", "yx": [100, 400]},
            {"name": "PHASE", "role": "red", "map": "text", "yx": [100, 400], "transform": "phase"},
            {"name": "BLOCK", "role": "red", "map": "text", "yx": [100, 400], "transform": "block"},
            {"name": "T1", "role": "target", "map": "text", "yx": [600, 3000], "truth": "text"},
            {"name": "T2", "role": "target", "map": "blank", "yx": [600, 3000], "truth": "blank"},
        ]}
    with open(os.path.join(out, "spec.json"), "w") as f:
        json.dump(spec, f, indent=1)
    print(os.path.join(out, "spec.json"))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "example-out")
