"""Build a blind pack from a spec.

The spec (JSON) names the maps and the cards. Each card is one window of one map, with a role:

- ``green``: a window with known writing. A gate card: the pack is valid only if the judge calls it.
- ``red``: a window where no writing is expected (the other face of a known line, a shuffled copy, blank papyrus).
  A gate card: the pack is valid only if the judge stays quiet on it.
- ``target``: a window you want to know about. It gets a verdict only when the pack is valid.

Set ``"gate": false`` on a green or red card to report it without letting it decide validity. A card may carry
``"truth": "text" | "blank" | "partial"`` (for evaluation only; the judge never sees it) and
``"transform": "phase" | "block"`` (a shuffled control, see ``cards.py``). A map may carry its own ``"pixel_um"``, so one
pack can mix scans of different voxel sizes: every card still shows the same size in millimetres.

The pack folder gets one PNG per card and state under random names, and ``pack.json`` with the SHA-256 of every file.
The key folder (which must be outside the pack folder) gets ``key.json``, which maps the random names back to the
cards. Give the judge the pack folder only. Open the key only after every vote is saved.
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets

import numpy as np

from . import cards as C
from .mapio import load_map

PROMPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "prompt.txt")
ROLES = ("green", "red", "target")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: str) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def pack_hash(files: dict) -> str:
    return sha256_bytes(json.dumps(dict(sorted(files.items())), sort_keys=True).encode())


def check_spec(spec: dict) -> None:
    if not isinstance(spec.get("maps"), dict) or not spec["maps"]:
        raise ValueError("spec: 'maps' must name at least one map")
    cl = spec.get("cards")
    if not isinstance(cl, list) or not cl:
        raise ValueError("spec: 'cards' must list at least one card")
    names = set()
    for c in cl:
        for k in ("name", "map", "yx", "role"):
            if k not in c:
                raise ValueError(f"spec: card {c.get('name', '?')} lacks '{k}'")
        if c["name"] in names:
            raise ValueError(f"spec: card name {c['name']} is used twice")
        names.add(c["name"])
        if c["role"] not in ROLES:
            raise ValueError(f"spec: card {c['name']} has role {c['role']}; use one of {ROLES}")
        if c["map"] not in spec["maps"]:
            raise ValueError(f"spec: card {c['name']} names unknown map {c['map']}")
        if c.get("transform", "none") not in ("none", "phase", "block"):
            raise ValueError(f"spec: card {c['name']} has unknown transform {c.get('transform')}")
        if c.get("transform", "none") != "none" and c["role"] == "green":
            raise ValueError(f"spec: card {c['name']}: a shuffled card cannot be green")
        if len(c["yx"]) != 2:
            raise ValueError(f"spec: card {c['name']}: 'yx' must be [y0, x0]")
    gate = [c for c in cl if c["role"] in ("green", "red") and c.get("gate", True)]
    if not any(c["role"] == "green" for c in gate) or not any(c["role"] == "red" for c in gate):
        raise ValueError("spec: a pack needs at least one gate green and one gate red card")
    lv = spec.get("levels_from")
    ref = [c for c in cl if c["name"] == lv]
    if not ref or ref[0].get("transform", "none") != "none":
        raise ValueError("spec: 'levels_from' must name an unshuffled card of the pack")


def build(spec: dict, pack_dir: str, key_dir: str, seed: int | None = None, loaded: dict | None = None) -> dict:
    """``loaded``: maps that the caller has already read, by name. They are used as they are and not read again."""
    check_spec(spec)
    pack_dir, key_dir = os.path.abspath(pack_dir), os.path.abspath(key_dir)
    if key_dir == pack_dir or key_dir.startswith(pack_dir + os.sep):
        raise ValueError("the key folder must be outside the pack folder")
    for d in (pack_dir, key_dir):
        if os.path.exists(d) and os.listdir(d):
            raise ValueError(f"{d} exists and is not empty")
    seed = int(spec.get("seed", seed if seed is not None else secrets.randbits(63)))
    rng = np.random.default_rng(seed)
    mm = tuple(spec.get("window_mm", C.WINDOW_MM))
    um = float(spec.get("pixel_um", C.PIXEL_UM))
    wpx = C.window_px(um, mm)
    maps = {k: (loaded or {}).get(k) or load_map(v["path"], v.get("tifxyz")) for k, v in spec["maps"].items()}

    raw = {}
    for c in spec["cards"]:
        img, valid = C.cut(maps[c["map"]], int(c["yx"][0]), int(c["yx"][1]),
                           C.window_px(float(spec["maps"][c["map"]].get("pixel_um", um)), mm))
        raw[c["name"]] = (img, valid)
    ref_img, ref_valid = raw[spec["levels_from"]]
    if ref_valid.mean() < C.KEEP_MIN:
        raise C.Void(f"levels card {spec['levels_from']} has mapped share {ref_valid.mean():.3f} < {C.KEEP_MIN}")
    levels = np.sort(ref_img[ref_valid])

    os.makedirs(key_dir, exist_ok=True)
    for s in C.STATES:
        os.makedirs(os.path.join(pack_dir, s), exist_ok=True)
    files, entries, voids = {}, [], []
    used = set()
    for c in spec["cards"]:
        img, valid = raw[c["name"]]
        share = float(valid.mean())
        if share < float(c.get("min_share", C.KEEP_MIN)):   # min_share: for a surface known to be low, set on purpose
            if c["role"] != "target":
                raise C.Void(f"gate card {c['name']} has mapped share {share:.3f} < {C.KEEP_MIN}")
            voids.append({"name": c["name"], "valid_share": round(share, 4)})
            continue
        t = c.get("transform", "none")
        if t == "phase":
            img = C.phase_shuffle(img, valid, rng)
        elif t == "block":
            img = C.block_shuffle(img, valid, rng)
        card = C.u8(C.rank_match(img, valid, levels, rng))
        card[~valid] = 0
        card, orient = C.random_orientation(card, rng)
        cid = secrets.token_hex(6)
        while cid in used:
            cid = secrets.token_hex(6)
        used.add(cid)
        for s, op in C.STATES.items():
            b = C.png_stored(np.ascontiguousarray(op(card)))
            rel = f"{s}/{cid}.png"
            with open(os.path.join(pack_dir, rel), "wb") as f:
                f.write(b)
            files[rel] = sha256_bytes(b)
        entries.append({"id": cid, "name": c["name"], "role": c["role"],
                        "gate": bool(c.get("gate", True)) if c["role"] != "target" else False,
                        "map": c["map"], "yx": [int(c["yx"][0]), int(c["yx"][1])], "transform": t,
                        "orientation": orient, "valid_share": round(share, 4), "truth": c.get("truth")})
    ph = pack_hash(files)
    prompt_sha = sha256_file(PROMPT)
    meta = {"tool": "blindline", "card_px": list(C.CARD), "window_px": list(wpx), "states": list(C.STATES),
            "n_cards": len(entries), "prompt_sha256": prompt_sha, "files": dict(sorted(files.items())),
            "pack_sha256": ph}
    with open(os.path.join(pack_dir, "pack.json"), "w") as f:
        json.dump(meta, f, indent=1)
    key = {"pack_sha256": ph, "seed": seed, "spec_sha256": sha256_bytes(json.dumps(spec, sort_keys=True).encode()),
           "levels_from": spec["levels_from"], "cards": entries, "void": voids}
    with open(os.path.join(key_dir, "key.json"), "w") as f:
        json.dump(key, f, indent=1)
    return {"pack_sha256": ph, "n_cards": len(entries), "void": len(voids)}


def verify(pack_dir: str) -> dict:
    """Check every file of a pack against pack.json. Returns pack.json; raises on any difference."""
    meta = json.load(open(os.path.join(pack_dir, "pack.json")))
    for rel, h in meta["files"].items():
        p = os.path.join(pack_dir, rel)
        if not os.path.exists(p):
            raise ValueError(f"pack file missing: {rel}")
        if sha256_file(p) != h:
            raise ValueError(f"pack file changed: {rel}")
    on_disk = {f"{s}/{n}" for s in meta["states"] for n in os.listdir(os.path.join(pack_dir, s))}
    extra = on_disk - set(meta["files"])
    if extra:
        raise ValueError(f"pack folder holds files not in pack.json: {sorted(extra)[:3]}")
    if pack_hash(meta["files"]) != meta["pack_sha256"]:
        raise ValueError("pack.json: pack_sha256 does not match its file list")
    return meta


# ------------------------------------------------------------------ target lists

def grid_cards(m, map_id: str, wpx, prefix: str = "g", stride=None) -> list:
    """Target cards on a grid over the whole map, half a window apart (windows may hang over the edges; cards with too
    little mapped surface are dropped as void when the pack is built)."""
    wh, ww = wpx
    sy, sx = stride or (wh // 2, ww // 2)
    oy, ox = m.origin
    H, W = m.values.shape
    ys = list(range(oy, max(oy, oy + H - wh) + 1, sy))
    xs = list(range(ox, max(ox, ox + W - ww) + 1, sx))
    if ys[-1] + wh < oy + H:
        ys.append(oy + H - wh)
    if xs[-1] + ww < ox + W:
        xs.append(ox + W - ww)
    out = []
    for i, y in enumerate(ys):
        for j, x in enumerate(xs):
            out.append({"name": f"{prefix}{i:02d}{j:02d}", "map": map_id, "yx": [int(y), int(x)], "role": "target"})
    return out


def scrollrank_cards(windows_json: str, map_id: str, wpx, top: int, origin=(0, 0), prefix: str = "r") -> list:
    """Target cards centred on the top windows of a ScrollRank ``windows.json`` (boxes in original image pixels)."""
    j = json.load(open(windows_json))
    wins = j.get("top_windows", [])[:top]
    wh, ww = wpx
    out = []
    for k, w in enumerate(wins):
        cy, cx = (w["y0"] + w["y1"]) / 2.0, (w["x0"] + w["x1"]) / 2.0
        out.append({"name": f"{prefix}{k + 1:03d}", "map": map_id, "role": "target",
                    "yx": [int(round(origin[0] + cy - wh / 2)), int(round(origin[1] + cx - ww / 2))],
                    "source_rank": k + 1, "source_score": w.get("score")})
    return out
