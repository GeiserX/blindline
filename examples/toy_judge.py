#!/usr/bin/env python3
"""A toy judge for the example and the tests: no model, no network. It says "line" when the card's bright pixels
gather in horizontal bands (the row profile of the top 10% pixels varies strongly). It is NOT a useful judge on real
maps; it only lets the pipeline run end to end without an API key.

  python examples/toy_judge.py CARD.png
"""
import json
import sys

import numpy as np
from PIL import Image


def main(p):
    a = np.asarray(Image.open(p)).astype(np.float64)
    v = a > 0
    t = np.percentile(a[v], 90) if v.any() else 255
    bright = (a >= t) & v
    rows = bright.mean(1)
    k = np.ones(15) / 15
    sm = np.convolve(rows, k, "same")
    score = float(sm.std() / (sm.mean() + 1e-9))
    print(json.dumps({"line": score > 0.6, "confidence": round(min(score, 1.0), 2), "note": f"row score {score:.2f}"}))


if __name__ == "__main__":
    main(sys.argv[1])
