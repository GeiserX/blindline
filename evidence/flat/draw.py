#!/usr/bin/env python3
"""Choose the flat blank cards by the rule. Reads geometry only: no ink map, no card image.

  python draw.py candidates GEO_DIR candidates.json      every allowed window (push this file first)
  python draw.py draw GEO_DIR candidates.json cards.json      the seed is the SHA-256 of candidates.json

GEO_DIR holds one <scroll>__<surface>.npz per surface: valid (cells with papyrus), xyz (cell centres in um), um (pixel size) and step
(pixels per cell). reserved__<name>.npz holds papyrus that no card may show again: the windows in its cells, or the whole surface if it has none.
"""
import glob
import hashlib
import json
import os
import random
import sys

import numpy as np
from scipy.spatial import cKDTree

WINDOW_MM = (14.93, 48.52)
SCROLLS = {                                 # floor: least share of the card with papyrus. best_row: keep only the fullest row
    "PHerc0211": {"floor": 0.55, "cards": 24, "per_surface": 1, "best_row": True},
    "PHerc1667": {"floor": 0.70, "cards": 24, "per_surface": 3, "best_row": False},
    "PHerc0139": {"floor": 0.70, "cards": 24, "per_surface": 1, "best_row": False},
}
SKIP = {"PHerc0139__w042_20260206000000", "PHerc0139__w046_20260325000000",      # the same papyrus as w041 and w045
        "PHerc0211__w058"}                  # its other face was judged before
LATTICE = 8                                 # candidates lie 1/8 card apart
NEAR_UM, MAX_SHARED = 50.0, 0.05            # same papyrus: within 50 um. A card may share at most 5% with another


def load(geo):
    out = {}
    for f in sorted(glob.glob(os.path.join(geo, "*.npz"))):
        n = os.path.basename(f)[:-4]
        if not n.startswith("reserved__") and n not in SKIP:
            z = np.load(f)
            out[n] = {"valid": z["valid"].astype(bool), "xyz": z["xyz"].astype(np.float64), "um": float(z["um"]), "step": int(z["step"])}
    return out


def cells(s):
    return tuple(int(round(mm * 1000 / s["um"] / s["step"])) for mm in WINDOW_MM)


def windows(s, floor, best_row):
    """[(row, column, share)] in cells. A window may pass the edge of the surface; what lies outside counts as empty."""
    h, w = cells(s)
    H, W = s["valid"].shape
    I = np.zeros((H + 1, W + 1))
    I[1:, 1:] = s["valid"].cumsum(0).cumsum(1)

    def starts(n, size, d):
        if n <= size:
            return [(n - size) // 2]        # smaller than the card: centred
        return sorted(set(range(0, n - size + 1, d)) | {n - size})
    out = []
    for y in starts(H, h, max(1, h // LATTICE)):
        for x in starts(W, w, max(1, w // LATTICE)):
            a, b, c, d = max(0, y), min(H, y + h), max(0, x), min(W, x + w)
            share = (I[b, d] - I[a, d] - I[b, c] + I[a, c]) / (h * w)
            if share >= floor:
                out.append((y, x, round(float(share), 4)))
    if best_row and out:
        best = {}
        for y, x, sh in out:
            if x not in best or sh > best[x][2]:
                best[x] = (y, x, sh)
        out = [best[x] for x in sorted(best)]
    return out


def candidates(geo):
    rows = []
    for n, s in load(geo).items():
        r = SCROLLS[n.split("__")[0]]
        rows += [{"surface": n, "cell": [y, x], "yx": [y * s["step"], x * s["step"]], "share": sh}
                 for y, x, sh in windows(s, r["floor"], r["best_row"])]
    return rows


def patch(s, y=None, x=None):
    """points and unit normals of the valid cells of a window, or of the whole surface"""
    a, b, c, d = 0, None, 0, None
    if y is not None:
        h, w = cells(s)
        a, b, c, d = max(0, y), y + h, max(0, x), x + w
    with np.errstate(invalid="ignore", divide="ignore"):
        n = np.cross(np.gradient(s["xyz"], axis=1), np.gradient(s["xyz"], axis=0))
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
    ok = s["valid"][a:b, c:d] & np.isfinite(n[a:b, c:d]).all(-1) & np.isfinite(s["xyz"][a:b, c:d]).all(-1)
    return s["xyz"][a:b, c:d][ok], n[a:b, c:d][ok], s["um"] * s["step"]


def shared(p, q):
    """larger of the two shares of points that lie within NEAR_UM of the other sheet (distance along its normal)"""
    def one(a, b):
        if not len(a[0]) or not len(b[0]):
            return 0.0
        far = 1.5 * b[2]
        if (a[0].min(0) > b[0].max(0) + far).any() or (a[0].max(0) < b[0].min(0) - far).any():
            return 0.0                      # the boxes do not touch
        d, i = cKDTree(b[0]).query(a[0], distance_upper_bound=far)
        ok = np.isfinite(d)
        off = np.abs(((a[0][ok] - b[0][i[ok]]) * b[1][i[ok]]).sum(-1))
        return float((off <= NEAR_UM).sum()) / len(a[0])
    return max(one(p, q), one(q, p))


def draw(geo, cand_file):
    raw = open(cand_file, "rb").read()
    rows, seed = json.loads(raw), hashlib.sha256(raw).hexdigest()
    S = load(geo)
    if candidates(geo) != rows:
        raise SystemExit("the candidate list does not belong to this geometry")
    held = {}
    for f in sorted(glob.glob(os.path.join(geo, "reserved__*.npz"))):
        z = np.load(f)
        s = {"valid": z["valid"].astype(bool), "xyz": z["xyz"].astype(np.float64), "um": float(z["um"]), "step": int(z["step"])}
        p, n, c = [], [], 0
        for y, x in (z["cells"].tolist() if "cells" in z else [[None, None]]):
            a, b, c = patch(s, y, x)
            p.append(a), n.append(b)
        held[os.path.basename(f)[10:-4]] = (np.concatenate(p), np.concatenate(n), c)
    rng, cards, refused = random.Random(int(seed[:16], 16)), [], []
    for scroll, r in SCROLLS.items():
        pool = {}
        for c in rows:
            if c["surface"].startswith(scroll + "__"):
                pool.setdefault(c["surface"], []).append(c)
        order = sorted(pool)
        rng.shuffle(order)
        for n in order:
            rng.shuffle(pool[n])
        taken, got = {n: 0 for n in order}, 0
        for turn in range(r["per_surface"]):
            for n in order:
                while got < r["cards"] and taken[n] == turn and pool[n]:
                    c = pool[n].pop()
                    p = patch(S[n], *c["cell"])
                    clash = next((k for k, q in held.items() if shared(p, q) > MAX_SHARED), None)
                    if clash:
                        refused.append([n, c["cell"], clash])
                        continue
                    name = f"{scroll[5:]}_{got + 1:02d}"
                    held[name] = p
                    cards.append({"name": name, "scroll": scroll, **c})
                    taken[n] += 1
                    got += 1
        print(f"{scroll}: {got} of {r['cards']} cards on {sum(v > 0 for v in taken.values())} surfaces")
    return {"seed": seed, "cards": cards, "refused": refused}


def main(a):
    if a[0] == "candidates":
        out, res = a[2], candidates(a[1])
        print(len(res), "candidates")
    else:
        out, res = a[3], draw(a[1], a[2])
    json.dump(res, open(out, "w"), indent=0)


if __name__ == "__main__":
    main(sys.argv[1:])
