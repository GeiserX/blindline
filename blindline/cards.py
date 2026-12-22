"""Cut a window of an ink map into a judge card.

A card shows one window of a map, by default 14.93 x 48.52 mm (1728 x 5616 px at 8.64 um), reduced by area means over
the mapped pixels to 288 x 936 px. Its grey levels are then replaced rank for rank by one fixed set of levels (the
levels of a reference card), so every card in a pack has the same histogram, and brightness alone cannot tell a card
apart. No-data pixels are black.

Controls made from a card:
- ``phase``: the same Fourier amplitudes (averaged over rings), random phases, the card's own grey levels and no-data.
  It keeps the texture statistics and destroys every shape.
- ``block``: the card cut into square blocks of about 1.9 mm, shuffled among the fully mapped blocks. It keeps the
  local marks and destroys the rows.
"""
from __future__ import annotations

import struct
import zlib

import numpy as np

CARD = (288, 936)                    # card height, width in px
WINDOW_MM = (14.93, 48.52)           # window height, width in mm (1728 x 5616 px at 8.64 um)
PIXEL_UM = 8.64                      # map pixel size when a spec names none
KEEP_MIN = 0.30                      # a card needs this share of mapped pixels
BLOCK = 36                           # block shuffle: block side in card px


class Void(Exception):
    """A card that cannot be made (too little mapped surface)."""


def window_px(pixel_um: float, window_mm=WINDOW_MM):
    return (int(round(window_mm[0] * 1000.0 / pixel_um)), int(round(window_mm[1] * 1000.0 / pixel_um)))


def _box_resize(a: np.ndarray, shape) -> np.ndarray:
    from PIL import Image
    im = Image.fromarray(a.astype(np.float32), mode="F")
    return np.asarray(im.resize((shape[1], shape[0]), resample=Image.BOX), dtype=np.float64)


def cut(m, y0: int, x0: int, wpx) -> tuple:
    """Window (y0, x0, height, width in canvas px) of map ``m`` -> (card image float 0..255, valid mask) at CARD size.
    Pixels outside the map are no data."""
    wh, ww = wpx
    num = np.zeros((wh, ww), np.float32)
    den = np.zeros((wh, ww), np.float32)
    oy, ox = m.origin
    H, W = m.values.shape
    p, q = max(y0, oy), min(y0 + wh, oy + H)
    r, s = max(x0, ox), min(x0 + ww, ox + W)
    if q > p and s > r:
        vv = m.values[p - oy:q - oy, r - ox:s - ox]
        mm = m.valid[p - oy:q - oy, r - ox:s - ox]
        num[p - y0:q - y0, r - x0:s - x0] = np.where(mm, np.rint(vv * 255.0), 0.0)
        den[p - y0:q - y0, r - x0:s - x0] = mm
    n = _box_resize(num, CARD)
    d = _box_resize(den, CARD)
    valid = d >= 0.5
    img = np.where(valid, n / np.maximum(d, 1e-6), 0.0)
    return img, valid


def rank_match(img: np.ndarray, valid: np.ndarray, levels: np.ndarray, rng) -> np.ndarray:
    """Replace the valid pixels' values, rank for rank, by the sorted ``levels``; ties broken by a seeded draw."""
    out = np.zeros(img.shape, np.float64)
    n = int(valid.sum())
    if n == 0:
        return out
    t = np.sort(np.asarray(levels, np.float64))
    order = np.lexsort((rng.random(n), img[valid]))
    ranks = np.empty(n, np.int64)
    ranks[order] = np.arange(n)
    out[valid] = t[np.minimum(((ranks + 0.5) / n * len(t)).astype(np.int64), len(t) - 1)]
    return out


def u8(img: np.ndarray) -> np.ndarray:
    return np.clip(np.round(img), 0, 255).astype(np.uint8)


def phase_shuffle(img: np.ndarray, valid: np.ndarray, rng) -> np.ndarray:
    amp = np.abs(np.fft.fft2(np.where(valid, img, 0.0)))
    h, w = img.shape
    ring = np.round(np.hypot(np.fft.fftfreq(h)[:, None], np.fft.fftfreq(w)[None, :]) * w).astype(np.int64)
    amp = (np.bincount(ring.ravel(), amp.ravel()) / np.maximum(np.bincount(ring.ravel()), 1))[ring]
    ph = np.angle(np.fft.fft2(rng.standard_normal(img.shape)))
    x = np.real(np.fft.ifft2(amp * np.exp(1j * ph)))
    return rank_match(x, valid, img[valid], rng)


def block_shuffle(img: np.ndarray, valid: np.ndarray, rng, block: int = BLOCK) -> np.ndarray:
    out = img.copy()
    h, w = img.shape
    cells = [(y, x) for y in range(0, h - block + 1, block) for x in range(0, w - block + 1, block)
             if valid[y:y + block, x:x + block].all()]
    if len(cells) < 2:
        raise Void("block shuffle needs at least two fully mapped blocks")
    perm = rng.permutation(len(cells))
    src = [img[y:y + block, x:x + block].copy() for y, x in cells]
    for (y, x), k in zip(cells, perm):
        out[y:y + block, x:x + block] = src[k]
    return out


# The four states of a card. The stored card already has a random turn and mirror; the states then show it as stored,
# turned by 180 degrees, mirrored left-right, and flipped top-bottom. Each state is a separate judge call.
STATES = {
    "s0": lambda a: a,
    "s1": lambda a: a[::-1, ::-1],
    "s2": lambda a: a[:, ::-1],
    "s3": lambda a: a[::-1, :],
}


def random_orientation(a: np.ndarray, rng) -> tuple:
    rot, mir = bool(rng.integers(2)), bool(rng.integers(2))
    if rot:
        a = a[::-1, ::-1]
    if mir:
        a = a[:, ::-1]
    return np.ascontiguousarray(a), {"rot180": rot, "mirror_lr": mir}


def _chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def png_stored(a: np.ndarray) -> bytes:
    """Grey 8-bit PNG with uncompressed blocks: every card of one size has the same file size, so the size says
    nothing about the content."""
    h, w = a.shape
    px = np.ascontiguousarray(a, np.uint8).tobytes()
    raw = b"".join(b"\x00" + px[y * w:(y + 1) * w] for y in range(h))
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0))
            + _chunk(b"IDAT", zlib.compress(raw, 0)) + _chunk(b"IEND", b""))
