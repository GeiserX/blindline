#!/usr/bin/env python3
"""Write the two specs of RULE-flat.md and the group of each card. Looks at no image.

  python evidence/flat/make_specs.py MAPS_DIR OUT_DIR

MAPS_DIR holds rot/ and studio/ (from make_maps.py) and known/ (the maps of the four gate cards, as in the PHerc0211 test).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MARGIN = 128                                # as in make_maps.py
UM = {"PHerc0211": 9.362, "PHerc1667": 9.596, "PHerc0139": 9.362}
GATES = [("G306", "green", "l306__argusrot__fwd", (-28, 1978)), ("R306", "red", "l306__argusrot__rev", (-28, 1978)),
         ("G343", "green", "l343__argusrot__rev", (267, 380)), ("R343", "red", "l343__argusrot__fwd", (267, 380))]


def build(cards, text, md):
    """{pack: (spec, groups)}"""
    out = {}
    for pack, sub, seed in (("flat", "rot", 20261227), ("flat-second", "studio", 20261228)):
        maps = {f: {"path": f"{md}/known/{f}.npz", "pixel_um": 8.64} for _, _, f, _ in GATES}
        C = [{"name": n, "role": r, "map": f, "yx": list(yx), "truth": "text" if r == "green" else "blank"} for n, r, f, yx in GATES]
        groups = {}

        def add(name, scroll, surface, kind):
            maps[name] = {"path": f"{md}/{sub}/{name}.npz", "pixel_um": UM[scroll]}
            C.append({"name": name, "role": "target", "map": name, "yx": [MARGIN, MARGIN], "truth": "text" if kind == "text" else "blank"})
            groups[name] = {"kind": kind, "scroll": scroll, "surface": surface}
        for t in text:
            if sub == "rot" or t["scroll"] == "PHerc0211":
                add(t["name"] + "_read", t["scroll"], t["surface"], "text")
                if sub == "rot":
                    add(t["name"] + "_other", t["scroll"], t["surface"], "text other face")
        for c in cards["cards"]:
            if sub == "rot" or c["scroll"] == "PHerc0211":
                add(c["name"], c["scroll"], c["surface"].split("__")[1], "blank")
        out[pack] = ({"pixel_um": 9.362, "seed": seed, "levels_from": "G306", "maps": maps, "cards": C}, groups)
    return out


def main(md, out):
    cards, text = (json.load(open(os.path.join(HERE, f))) for f in ("cards.json", "text_windows.json"))
    os.makedirs(out, exist_ok=True)
    for pack, (spec, groups) in build(cards, text, md).items():
        json.dump(spec, open(f"{out}/{pack}.spec.json", "w"), indent=1)
        json.dump(groups, open(f"{out}/{pack}.groups.json", "w"), indent=1)
        print(pack, len(spec["cards"]), "cards")


if __name__ == "__main__":
    main(*sys.argv[1:3])
