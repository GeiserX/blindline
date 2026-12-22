"""Do the maps of windings w032 to w036 show the prize text? Run beside make_maps.py, after it.

Each grid point of the prize surface is paired with the nearest point of the winding, at most 12 voxels away. We correlate
the winner's map with our map of the winding over those pairs. The control moves the winding's map by 2 to 8 mm (24 shifts).
"""
import numpy as np
import tifffile
from PIL import Image
from render import tifxyz
from scipy import ndimage
from scipy.spatial import cKDTree


def points(g):
    ok = np.isfinite(g).all(-1)
    y, x = np.nonzero(ok)
    return g[ok], y * 20, x * 20


def at(im, y, x):
    return im[np.clip(y, 0, im.shape[0] - 1), np.clip(x, 0, im.shape[1] - 1)]


prize = ndimage.gaussian_filter(tifffile.imread("data/v9_studio.tif").astype(np.float32), 12)
p, y, x = points(tifxyz("data/v9m/mesh/normalized-tifxyz")[0])
print("| Winding | Part of the prize surface | Points | r, reading face | r, other face | Largest r of 24 shifts |\n|---|---|---|---|---|---|")
for w in ("032", "033", "034", "035", "036"):
    q, wy, wx = points(tifxyz(f"iso/w{w}")[0])
    d, i = cKDTree(q).query(p)
    fwd, rev = (ndimage.gaussian_filter(np.asarray(Image.open(f"maps/w{w}_{f}.png")).astype(np.float32), 12) for f in ("fwd", "rev"))
    for name, lo, hi in (("left, x < 3600", 0, 3600), ("right, x >= 3600", 3600, 10**6)):
        s = (x >= lo) & (x < hi) & (d < 12)
        if s.sum() < 1000:
            print(f"| w{w} | {name} | {s.sum()} | too few | | |")
            continue
        a, yy, xx = at(prize, y[s], x[s]), wy[i[s]], wx[i[s]]
        r = [np.corrcoef(a, at(m, yy, xx))[0, 1] for m in (fwd, rev)]
        null = [np.corrcoef(a, at(fwd, yy + dy, xx + dx))[0, 1] for dy in (-300, -200, 200, 300) for dx in (-900, -600, -300, 300, 600, 900)]
        print(f"| w{w} | {name} | {s.sum()} | {r[0]:.2f} | {r[1]:.2f} | {max(null):.2f} |")
