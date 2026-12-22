#!/usr/bin/env python3
"""Turn the PHerc0211 maps into .npz files with a no-data mask: python mask_maps.py RAW_DIR OUT_DIR

A PNG or TIFF has no mask, so an unmapped area would show as "no ink". make_maps.py writes 0 for no data and 1..255 for
the probability. The winner's maps hold exactly 0 where the surface is missing. The open-data maps paint that area, so
they get the winner's mask (same grid, 20 px shorter each way).
"""
import glob
import os
import shutil
import sys

import numpy as np
import tifffile
from PIL import Image


def save(p, v, ok):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    np.savez_compressed(p, map=np.where(ok, v, 0).astype(np.float32), valid=ok)


def main(src, out):
    for f in glob.glob(f"{src}/*.png"):
        p = f"{out}/{os.path.basename(f)[:-4]}.npz"
        if not os.path.exists(p):
            a = np.asarray(Image.open(f)).astype(np.float32)
            save(p, (a - 1) / 254, a > 0)
    for f in glob.glob(f"{src}/cut*.json"):
        shutil.copy(f, out)
    for f in glob.glob(f"{src}/author/*.tif"):
        a = tifffile.imread(f)
        save(f"{out}/author/{os.path.basename(f)[:-4]}.npz", a, a > 0)
    ok = tifffile.imread(f"{src}/author/v9_studio.tif") > 0
    for f in glob.glob(f"{src}/opendata/*.tif"):
        a = tifffile.imread(f)
        save(f"{out}/opendata/{os.path.basename(f)[:-4]}.npz", a.astype(np.float32) / 255, ok[:a.shape[0], :a.shape[1]])


if __name__ == "__main__":
    main(*sys.argv[1:3])
