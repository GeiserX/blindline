#!/usr/bin/env python3
"""Recompute every frozen hash of the evidence run and check it.

  python evidence/check_hashes.py [PACKS_DIR]

Three kinds of hash appear in the records:

- **File hashes** (RULE.md "Frozen values" for the prompt and the spec files): SHA-256 of the file bytes, as
  `shasum -a 256 FILE` prints.
- **Pack hashes** (RULE.md for each pack, `pack_sha256` in pack.json and in the key): SHA-256 of the pack's file list,
  written as compact JSON with sorted keys, `json.dumps(dict(sorted(files.items())), sort_keys=True)`. It is not
  the hash of the pack.json file itself, which also holds other fields.
- **Spec hashes in a key** (`spec_sha256`): SHA-256 of the spec as compact JSON with sorted keys,
  `json.dumps(spec, sort_keys=True)`, not of the spec file bytes.

With PACKS_DIR (the folder holding smoke/, validation/ and search/), every card file is also checked against its
pack.json.
"""
import hashlib
import json
import os
import sys

E = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(E)

FROZEN_FILES = {
    "blindline/prompt.txt": "b2aed9faaf38b5ef933aa7e2c0a21142923f72cd0f7228bd34945ff56717e715",
    "evidence/specs/smoke.spec.json": "1cf3f5172574f1c07afb848951b84f400674dfd149f8d2e790627db96734c422",
    "evidence/specs/validation.spec.json": "b4ca56bd0fedaf10e6f8d1f1537e054bde6a71bcb92b20b4458c9ebe3844d5d1",
    "evidence/specs/search.spec.json": "d0820dab01fc16dd24c59dc77557a49b46fb63d55fb4579c7699441b7f9c25b6",
    "evidence/RULE-0211.md": "3bba01a8221c781794ac3fb336920a5a8b2133c52089cf6eb875e8392583b5cb",
    "evidence/RULE-flat.md": "e8f8cde8e21c2dfc49ff01c19153a371253afd261a41a773f4f80549a944e9bd",
    "evidence/flat/candidates.json": "a1be03d5898526608cb94ec0f1e2d80baedbeef6caea2c889d2ea83067fb697c",
    "evidence/flat/cards.json": "c447b14e5ea3125770bcacbf3ad91302b21d2c8582f280531a95b25645af4166",
    "evidence/flat/text_windows.json": "d9a25b5dc6d2d7bdd0f680636f2646a8fba80a502592583f3ec2391917204ab7",
    "evidence/specs/flat.spec.json": "bfc0bd9453de36fe57d77ba3cdcedfa0acab4fc9ff154aa4bf0de3fbdd105e25",
    "evidence/specs/flat.groups.json": "070e9ac7dc6b4459dec34585e4fd548acf7c007e94b8adc78212870588f7dd95",
    "evidence/specs/flat-second.spec.json": "eb9fa2a0aa38e9068abcfb728f32d9fe301264bb84abda70c405796ae1aeaec8",
    "evidence/specs/flat-second.groups.json": "38ded1327ad30517873232467434159a0fee39467dabb24056f6167737783453",
    # each vote file belongs to one judge, so a file cannot stand in for another
    "evidence/votes/flat-C.jsonl": "7b40b3a6cce24a30662eaee94e893106f013e00b2c0a7bd911fa99bce6aa91bc",
    "evidence/votes/flat-G.jsonl": "0c982cd4f406ccd99293440dcfa9a02c1e10b10a543472cae345da49db5b575f",
    "evidence/votes/flat-second-C.jsonl": "db022ebf720239952ce71d18048f3a2e810087b1d7bb8dc06c2e85d72d2193bd",
    "evidence/votes/flat-second-G.jsonl": "d687f897bc57227e5646728b3eda43b77416a2d3a32058cf5b373cb21a6afc5b",
    # the keys, as published after the votes. evidence/flat/check_key.py ties them to the pack hashes from before the votes
    "evidence/keys/flat.key.json": "3d95a3dc11885ef8b5dd07d9ab957ced5dc616305ac265023e62ed1053a83da4",
    "evidence/keys/flat-second.key.json": "474a821ca3f7e47684d64580071906574541d2fd0d8cdf7318f83ff767a36d38",
    "evidence/specs/0211-pilot.spec.json": "70040f037b60aef373f65934e7377125d6fefef2db08975f038e366f5f88ca3c",
    "evidence/specs/0211-main.spec.json": "eeb87b75642537a4508abf771bc691b3e0e6b4649d16d53b7e98c6e7bf7ce9fd",
    "evidence/specs/search.truth.json": "e8094ada8538f5cea6e9ae1290d58c491a9dfa19d83f49b4f7adc080bcddc7fc",
}
FROZEN_PACKS = {
    "smoke": "f422ad81346df873f2c080ac83df51cba5295359da3a2a33c97e65d49f30895b",
    "validation": "a22bf218ad48c4bda523246f023e524d3e4572bca1bdc614806074675abf016a",
    "0211-pilot": "bbef5f4a2704036c714f0cd560614d630e000417546ba3165ab67d9b8edd34ad",
    "0211-main": "e4b0fe3d08c8e46a7a860e6dae00cb7d45cb701b26fd3c06078e36e2ffc8342b",
    "flat": "a109a6f1d368088948af93b737a69393add85fd9be2ebe206f11d03a112e1be8",
    "flat-second": "63d77e533c514403675498b798317134bd6ccfb717fce3afbe8605cb29e8b538",
    "search": "d30dfbc4ce537d212f2dedf6d81c7340b0ff94d228241d76c257ebb22a84760f",
}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main(packs_dir=None):
    bad = 0

    def check(label, got, want):
        nonlocal bad
        ok = got == want
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {label}: {got[:16]}…" + ("" if ok else f" (frozen {want[:16]}…)"))

    for rel, want in FROZEN_FILES.items():
        check(f"file {rel}", sha(open(os.path.join(R, rel), "rb").read()), want)
    for name, want in FROZEN_PACKS.items():
        meta = json.load(open(os.path.join(E, "packs", f"{name}.pack.json")))
        canon = sha(json.dumps(dict(sorted(meta["files"].items())), sort_keys=True).encode())
        check(f"pack {name}, file list", canon, want)
        check(f"pack {name}, pack.json field", meta["pack_sha256"], want)
        check(f"pack {name}, prompt in pack.json", meta["prompt_sha256"], FROZEN_FILES["blindline/prompt.txt"])
        kp = os.path.join(E, "keys", f"{name}.key.json")
        if os.path.exists(kp):
            key = json.load(open(kp))
            spec = json.load(open(os.path.join(E, "specs", f"{name}.spec.json")))
            check(f"key {name}, pack", key["pack_sha256"], want)
            check(f"key {name}, spec (sorted JSON)", key["spec_sha256"], sha(json.dumps(spec, sort_keys=True).encode()))
        if packs_dir:
            for rel, h in meta["files"].items():
                p = os.path.join(packs_dir, name, rel)
                if not os.path.exists(p) or sha(open(p, "rb").read()) != h:
                    bad += 1
                    print(f"FAIL card {name}/{rel}")
            print(f"     {name}: {len(meta['files'])} card files checked")
    print("ALL HASHES MATCH" if not bad else f"{bad} MISMATCH(ES)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:2]))
