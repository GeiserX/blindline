#!/usr/bin/env python3
"""Write the two PHerc0211 specs by the rule in RULE-0211.md. Reads map sizes and the cuts' records; looks at no image.

  python evidence/pherc0211/make_specs.py MAPS_DIR OUT_DIR pilot|main

MAPS_DIR holds the masked maps (mask_maps.py) of make_maps.py, known/ (the 306B and 343 maps of the first evidence round), author/ (the prize
winner's probability maps) and opendata/ (the four other models' maps of the prize surface).
"""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
from blindline import cards as C          # noqa: E402
from blindline.mapio import load_map      # noqa: E402

UM = 9.362
WH, WW = C.window_px(UM)                   # 1595 x 5183 px
WIDEST_MM = 0.7                            # a cut is used only if no sheet crossing is wider than this
PILOT_TEXT, PILOT_CUTS = ("v9_a", "v9_f"), 4


def main(md, out, part):
    maps, size = {}, {}

    def m(i, path, um=UM):
        if i not in maps:
            maps[i] = {"path": os.path.join(md, path), "pixel_um": um}
            size[i] = load_map(maps[i]["path"]).values.shape if os.path.exists(maps[i]["path"]) else (WH, WW)
        return i

    def mid(i, dx=0):                      # a card centred on the map
        h, w = size[i]
        return [(h - WH) // 2, (w - WW) // 2 + dx]

    gates = [("G306", "green", "l306__argusrot__fwd", (-28, 1978)), ("R306", "red", "l306__argusrot__rev", (-28, 1978)),
             ("G343", "green", "l343__argusrot__rev", (267, 380)), ("R343", "red", "l343__argusrot__fwd", (267, 380))]
    G = [{"name": n, "role": r, "map": m(f, f"known/{f}.npz", 8.64), "yx": list(yx), "truth": "text" if r == "green" else "blank"}
         for n, r, f, yx in gates]
    cards, group = [], {}

    def add(name, i, yx, truth, grp, **k):
        cards.append({"name": name, "role": "target", "map": i, "yx": [int(v) for v in yx], "truth": truth, **k})
        group[name] = grp

    m("v9", "author/v9_studio.npz"), m("v6", "author/v6_studio.npz")
    for n, (y, x) in zip("abcdef", [(y, x) for y in (0, 145) for x in (0, 418, 837)]):
        add(f"v9_{n}", "v9", (y, x), "text", "text")
    add("v6_a", "v6", (mid("v6")[0], 0), "text", "text")
    add("v6_b", "v6", (mid("v6")[0], size["v6"][1] - WW), "text", "text")
    m("w034", "w034_fwd.npz")
    for n, dx in (("a", 0), ("b", -WW // 4), ("c", WW // 4)):
        add(f"w034_{n}", "w034", mid("w034", dx), "text", "text")
    for t in ("phase", "block"):
        for n, i, yx in (("v9", "v9", (72, 418)), ("v6", "v6", mid("v6")), ("w034", "w034", mid("w034"))):
            add(f"{t}_{n}", i, yx, "blank", "shuffled", transform=t)
    for n, x in (("a", 0), ("b", 418), ("c", 837)):
        add(f"v9rev_{n}", m("v9rev", "v9_rev.npz"), (72, x), "blank", "other face")
    add("v6rev", m("v6rev", "v6_rev.npz"), mid("v6rev"), "blank", "other face")
    for w in ("032", "033", "034", "035", "036"):
        i = m(f"w{w}rev", f"w{w}_rev.npz")
        add(i, i, mid(i), "blank", "other face")
    for c in cards:                        # the line-two surface is 5.6 mm high and fills 29% of a card; the rule judges it
        if c["map"] in ("v6", "v6rev"):
            c["min_share"] = 0.25
    used, dropped = 0, []
    for f in sorted(glob.glob(os.path.join(md, "cut*.json"))):
        n, r = os.path.basename(f)[:-5], json.load(open(f))
        if r["widest_mm"] > WIDEST_MM:
            dropped.append([n, r["widest_mm"]])
            continue
        add(n, m(n, f"{n}.npz"), (0, 0), "blank", "oblique cut")
        used += 1
    # reported, no bar
    for f in sorted(glob.glob(os.path.join(md, "opendata", "*.npz"))):
        i = os.path.basename(f)[:-4]
        for n, x in (("a", 0), ("b", 817)):
            add(f"{i}_{n}", m(i, f"opendata/{i}.npz"), (62, x), None, "prize text, other ink models")
    for w in ("032", "033", "035", "036"):
        i = m(f"w{w}", f"w{w}_fwd.npz")
        add(i, i, mid(i), None, "other windings, contents unknown")
    for w in ("032", "034", "036"):
        for d in ("+15", "-15"):
            i = m(f"w{w}off{d}", f"w{w}_off{d}.npz")
            add(i, i, mid(i), None, "15 voxels off the surface, contents unknown")

    cuts = [c["name"] for c in cards if group[c["name"]] == "oblique cut"]
    pilot = set(PILOT_TEXT) | {"v9rev_b", "phase_v9", "block_v9"} | set(cuts[:PILOT_CUTS])
    os.makedirs(out, exist_ok=True)
    sel, seed = (([c for c in cards if c["name"] in pilot], 20261225) if part == "pilot" else
                 ([c for c in cards if c["name"] not in pilot], 20261226))
    use = {c["map"] for c in sel + G}
    missing = [maps[k]["path"] for k in use if not os.path.exists(maps[k]["path"])]
    if missing:
        raise SystemExit(f"maps missing: {missing}")
    spec = {"pixel_um": UM, "seed": seed, "levels_from": "G306", "maps": {k: v for k, v in maps.items() if k in use},
            "cards": G + sel}
    json.dump(spec, open(os.path.join(out, f"0211-{part}.spec.json"), "w"), indent=1)
    print(part, len(spec["cards"]), "cards")
    if part == "main":
        json.dump(group, open(os.path.join(out, "0211.groups.json"), "w"), indent=1)
    print("cuts used", used, "dropped", dropped)


if __name__ == "__main__":
    main(*sys.argv[1:4])
