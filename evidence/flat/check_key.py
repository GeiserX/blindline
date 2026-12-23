#!/usr/bin/env python3
"""Does the key name the right window for each card? Rebuilds the pack and compares images.

  python evidence/flat/check_key.py NAME MAPS_DIR        NAME: flat or flat-second

The pack hash was public before the first vote, and it covers the SHA-256 of every card image. The seed in the spec fixes the image of each
window. So a rebuilt pack must give, for each window, the image hashes that the frozen pack lists under the card ID in the key.
MAPS_DIR holds rot/, studio/ and known/. We do not publish the maps.
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
E = os.path.dirname(HERE)
sys.path.insert(0, os.path.dirname(E))
from blindline import pack as P          # noqa: E402


def differences(key, frozen, key2, files2):
    """names of the windows whose rebuilt images are not the ones that the key points to"""
    ids = {c["name"]: c["id"] for c in key2["cards"]}
    if set(ids) != {c["name"] for c in key["cards"]} or len(ids) != len(key["cards"]):
        raise SystemExit("the key and the spec name different cards")
    states = {f.split("/")[0] for f in frozen}
    return [c["name"] for c in key["cards"]
            if any(frozen.get(f"{s}/{c['id']}.png") != files2[f"{s}/{ids[c['name']]}.png"] for s in states)]


def main(name, maps_dir):
    key, frozen, spec = (json.load(open(os.path.join(E, d, f"{name}.{k}.json"))) for d, k in (("keys", "key"), ("packs", "pack"), ("specs", "spec")))
    if P.pack_hash(frozen["files"]) != key["pack_sha256"]:
        raise SystemExit("the key belongs to another pack")
    for m in spec["maps"].values():
        m["path"] = os.path.join(maps_dir, *m["path"].split("/")[-2:])
    with tempfile.TemporaryDirectory() as t:
        P.build(spec, t + "/pack", t + "/key")
        key2, files2 = json.load(open(t + "/key/key.json")), json.load(open(t + "/pack/pack.json"))["files"]
    bad = differences(key, frozen["files"], key2, files2)
    print(f"{name}: {len(key['cards']) - len(bad)} of {len(key['cards'])} cards show the window that the key names", *bad)
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
