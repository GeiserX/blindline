"""Scan both faces of a whole map: rank the windows, judge the best ones blind among controls, write one page.

1. A ranker scores windows over both faces. ScrollRank (MIT, ``pip install`` it from its repository) is the default.
   ``--line-find`` adds line_find from a clone of SirProdigle/pherc0306b-first-letters. blindline runs both as separate
   programs and ships neither. line_find's code is MIT, but its glyph weights are CC BY-NC 4.0.
2. The best ``top`` windows become target cards. A ranked window that a chosen card already shows is not cut again.
3. The controls are the known lines you give (``--known``) and shuffled copies of the best window of the scan.
4. The pack is judged and scored as any other pack, and ``scan.html`` shows the result.

Windows below the cut are not judged, and the page says so: it never calls them blank.
"""
from __future__ import annotations

import base64
import hashlib
import html
import io
import json
import os
import re
import subprocess
import sys

import numpy as np

from . import cards as C
from . import judge as J
from . import pack as P
from . import score as S
from .mapio import load_map

FACES = ("face", "other")


# ------------------------------------------------------------------ rankers

def _run(cmd, env=None):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, env=env)
    except FileNotFoundError:
        raise ValueError(f"{cmd[0]} is not installed (see the README, 'Scan a whole map')")
    if p.returncode != 0:
        raise ValueError(f"{os.path.basename(cmd[0])} failed: {(p.stderr or p.stdout)[-600:]}")


def window_mm(maps, um: float) -> float:
    """ScrollRank's window for all faces: its default of 20 mm, or the 10 mm of its own benchmark on a narrow surface.
    A window larger than the surface is never scored, so a narrow map would rank nothing."""
    side = min(min(int(np.ptp(np.flatnonzero(m.valid.any(a)))) + 1 if m.valid.any() else 0 for a in (0, 1)) for m in maps)
    return 20.0 if side * um / 1000 >= 20 else 10.0


def rank_scrollrank(m, um: float, work: str, win: float) -> list:
    """[(score, y, x)]: window centres in canvas pixels, best first."""
    import tifffile
    from PIL import Image
    os.makedirs(work, exist_ok=True)
    tif, mask = os.path.join(work, "map.tif"), os.path.join(work, "mask.png")
    tifffile.imwrite(tif, np.where(m.valid, m.values, 0).astype(np.float32))
    Image.fromarray((m.valid * 255).astype(np.uint8)).save(mask)
    _run(["scrollrank", "score", tif, "--pixel-size-um", str(um), "--mask", mask, "--window-mm", str(win), "--top-k",
          "100000", "--out", work])
    with open(os.path.join(work, "windows.json")) as f:
        wins = json.load(f)["top_windows"]
    return [(float(w["score"]), (w["y0"] + w["y1"]) / 2 + m.origin[0], (w["x0"] + w["x1"]) / 2 + m.origin[1])
            for w in wins]


def _own_copy(repo: str, dst: str) -> str:
    """line_find reads its helpers and scroll list from a fixed folder on its author's computer. Copy those few files,
    without the weights, and point the copy at itself. The clone stays as it is. Returns the script."""
    src = os.path.join(repo, "discovery")
    files = [os.path.join("fl", "scripts", "line_find.py"), os.path.join("fl", "scrolls.json")]
    files += [os.path.join("x_glyph", n) for n in sorted(os.listdir(os.path.join(src, "x_glyph"))) if n.endswith(".py")]
    for rel in files:
        with open(os.path.join(src, rel)) as f:
            text = re.sub(r"^W = .*$", lambda _: f"W = {os.path.abspath(dst)!r}", f.read(), flags=re.M)
        os.makedirs(os.path.dirname(os.path.join(dst, rel)), exist_ok=True)
        with open(os.path.join(dst, rel), "w") as f:
            f.write(text)
    return os.path.join(dst, files[0])


def rank_line_find(m, um: float, work: str, repo: str) -> list:
    """[(score, y, x)]: line centres in canvas pixels, best first. Needs torch and opencv in this Python."""
    os.makedirs(work, exist_ok=True)
    v = m.values[m.valid]
    z = np.where(m.valid, (m.values - v.mean()) / max(float(v.std()), 1e-6), 0).astype(np.float32)
    np.save(os.path.join(work, "z.npy"), z)
    script = _own_copy(repo, os.path.join(work, "line_find"))
    glyph = os.path.join(work, "line_find", "x_glyph")
    out = os.path.join(work, "lines.json")
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([glyph, os.environ.get("PYTHONPATH", "")])}
    _run([sys.executable, script, "--map",
          os.path.join(work, "z.npy"), "--um", str(um), "--device", "cpu", "--glyph",
          os.path.abspath(os.path.join(repo, "discovery", "x_glyph", "models", "gA.pt")), "--out", out], env)
    with open(out) as f:
        cands = json.load(f)["maps"][0]["candidates"]
    pts = [(float(c["score"]), np.mean([p[1] for p in c["poly"]]), np.mean([p[0] for p in c["poly"]])) for c in cands]
    return sorted(((s, y + m.origin[0], x + m.origin[1]) for s, y, x in pts), reverse=True)


def merge(lists: dict) -> list:
    """Rankers have different scales, so their lists are taken in turn: first of each, second of each, and so on.
    ``lists``: ranker -> [(score, face, y, x)], best first."""
    out = []
    for i in range(max((len(v) for v in lists.values()), default=0)):
        for name, v in lists.items():
            if i < len(v):
                s, face, y, x = v[i]
                out.append({"rank": len(out) + 1, "ranker": name, "ranker_place": i + 1, "score": round(s, 4),
                            "face": face, "centre": [round(float(y)), round(float(x))]})
    return out


def _place(c: float, size: int, lo: int, length: int) -> int:
    """Start of a card centred on ``c``, moved inside the map where the map is longer than the card."""
    s = int(round(c - size / 2))
    return min(max(s, lo), lo + length - size) if length >= size else lo + (length - size) // 2


def choose(ranked: list, maps: dict, wpx, top: int) -> list:
    """Mark every ranked window: ``judged`` (its own card), ``covered`` (its centre is well inside a chosen card of the
    same face: a quarter card from the sides) or ``not judged``. Returns the cards."""
    wh, ww = wpx
    cards = []
    for r in ranked:
        cy, cx = r["centre"]
        hit = [c for c in cards if c["map"] == r["face"] and c["yx"][0] <= cy < c["yx"][0] + wh
               and c["yx"][1] + ww / 4 <= cx < c["yx"][1] + ww * 3 / 4]
        if hit:
            r["status"], r["card"] = "covered", hit[0]["name"]
        elif len(cards) < top:
            m = maps[r["face"]]
            H, W = m.values.shape
            yx = [_place(cy, wh, m.origin[0], H), _place(cx, ww, m.origin[1], W)]
            same = [c for c in cards if c["map"] == r["face"] and c["yx"] == yx]
            if same:
                r["status"], r["card"] = "covered", same[0]["name"]
                continue
            r["status"], r["card"] = "judged", f"W{len(cards) + 1:02d}"
            cards.append({"name": r["card"], "map": r["face"], "yx": yx, "role": "target"})
        else:
            r["status"], r["card"] = "not judged", None
    return cards


# ------------------------------------------------------------------ spec

def build_spec(known: dict, base: str, paths: dict, um: float, cards: list) -> dict:
    """Known-line cards, two shuffled copies of the best scan window, and the scan's targets, in one spec."""
    maps = {}
    for k, v in known.get("maps", {}).items():
        if k in FACES:
            raise ValueError(f"known: the map names {FACES} are taken by the scan")
        v = dict(v)
        for p in ("path", "tifxyz"):
            if v.get(p):
                v[p] = os.path.normpath(os.path.join(base, v[p]))
        v.setdefault("pixel_um", known.get("pixel_um", C.PIXEL_UM))
        maps[k] = v
    ctl = [dict(c) for c in known.get("cards", [])]
    if any(c.get("role") == "target" for c in ctl):
        raise ValueError("known: give only green and red cards; the targets come from the scan")
    greens = [c for c in ctl if c.get("role") == "green" and c.get("gate", True)]
    if not greens:
        raise ValueError("known: a scan needs at least one gate green card, a window with known writing")
    for f in FACES:
        maps[f] = {"path": os.path.abspath(paths[f]), "pixel_um": um}
    best = cards[0]
    ctl += [{"name": f"scan_{t}", "map": best["map"], "yx": best["yx"], "role": "red", "transform": t}
            for t in ("phase", "block")]
    return {"pixel_um": um, "levels_from": greens[0]["name"], "maps": maps, "cards": ctl + cards}


# ------------------------------------------------------------------ page

CSS = """body{background:#14161a;color:#dfe3e8;font:15px/1.5 system-ui,sans-serif;max-width:1100px;margin:2em auto;
padding:0 1em}table{border-collapse:collapse;width:100%}td,th{padding:.35em .6em;border-bottom:1px solid #2c3138;
text-align:left}img{max-width:100%;background:#000}.b{padding:.7em 1em;border-left:4px solid #6b7480;background:#1d2026}
.CALLED{color:#f5c04f;font-weight:600}.QUIET{color:#8d97a3}.UNDECIDED{color:#7fb2e5}h2{margin-top:1.6em}"""
COLOUR = {"CALLED": (245, 192, 79), "UNDECIDED": (127, 178, 229)}


def _png64(im) -> str:
    b = io.BytesIO()
    im.save(b, "PNG")
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


def _overview(m, cards, verdicts, wpx) -> str:
    from PIL import Image, ImageDraw
    v = np.where(m.valid, m.values, 0)
    hi = float(np.percentile(v[m.valid], 99.5)) if m.valid.any() else 1.0
    f = max(1, int(np.ceil(max(v.shape) / 2000)))
    im = Image.fromarray(np.clip(v / max(hi, 1e-6) * 255, 0, 255).astype(np.uint8)).reduce(f).convert("RGB")
    d = ImageDraw.Draw(im)
    for c in cards:
        y, x = (c["yx"][0] - m.origin[0]) / f, (c["yx"][1] - m.origin[1]) / f
        col = COLOUR.get(verdicts.get(c["name"]), (110, 120, 132))
        x0, y0 = max(0, x), max(0, y)
        d.rectangle([x0, y0, min(im.width - 1, x + wpx[1] / f), min(im.height - 1, y + wpx[0] / f)], outline=col, width=2)
        d.text((x0 + 5, y0 + 3), c["name"], fill=col)
    return _png64(im)


def write_page(path: str, res: dict, scan: dict, maps: dict, pack_dir: str) -> None:
    e = html.escape
    rows = {r["name"]: r for r in res["cards"]}
    seen = {c["name"] for c in scan["cards"] if sum(rows[c["name"]]["answers"]) == 4 * res["k"]}      # not those with missing answers
    n = {s: sum(1 for r in scan["ranked"] if r["status"] == s and r["card"] in seen) for s in ("judged", "covered")}
    n["not judged"] = len(scan["ranked"]) - sum(n.values())
    wpx = scan["window_px"]
    first = {r["card"]: r for r in scan["ranked"] if r["status"] == "judged"}
    verdict = {c["name"]: rows[c["name"]]["verdict"] for c in scan["cards"]}
    called = [c for c in scan["cards"] if verdict[c["name"]] == "CALLED"]
    if res["status"] == "VALID":
        head = (f"<b>Pack VALID.</b> The judge called every known line that is a gate and stayed quiet on every gate control. It called "
                f"{len(called)} of the {len(seen)} windows it judged.")
    else:
        head = (f"<b>Pack {e(res['status'])}: no reading.</b> The controls did not hold or answers are missing, so this "
                "scan says nothing about any window.")
    p = [f"<!doctype html><meta charset=utf-8><title>blindline scan</title><style>{CSS}</style><h1>blindline scan</h1>",
         f"<p class=b>{head}</p>",
         f"<p class=b><b>{n['not judged']} of the {len(scan['ranked'])} ranked windows were not judged.</b> "
         f"{'They ranked below the cut, or their card has too little surface or lacks answers' if n['not judged'] else 'None ranked below the cut'} "
         f"({scan['top']} cards). "
         f"{n['covered']} more lie inside a judged card. A window that was not judged is not "
         "blank: nobody looked at it. The ranker can also place writing below the cut. "
         f"ScrollRank used windows of {scan['ranker_window_mm']:g} mm.</p>",
         "<p>A CALLED window is a place to look, not a reading, and it does not prove ink.</p>",
         "<h2>Judged windows</h2><table><tr><th>Card<th>Verdict<th>Face<th>Best rank<th>Ranker, score<th>Window y, x (px)"
         f"<th>Yes per state, of {res['k']}</tr>"]
    for c in scan["cards"]:
        r, v = first[c["name"]], verdict[c["name"]]
        yes = rows[c["name"]]["yes"]
        p.append(f"<tr><td>{c['name']}<td class='{v}'>{v}<td>{'MAP' if c['map'] == 'face' else 'other face'}<td>{r['rank']}"
                 f"<td>{r['ranker']}, {r['score']}<td>{c['yx'][0]}, {c['yx'][1]}<td>{yes}</tr>")
    p.append("</table><h2>Controls</h2><table><tr><th>Card<th>Role<th>Verdict<th>Yes per state</tr>")
    p += [f"<tr><td>{e(r['name'])}<td>{r['role']}{'' if r['gate'] else ' (reported)'}<td>{r['verdict']}<td>{r['yes']}</tr>"
          for r in res["cards"] if r["role"] != "target"]
    p.append("</table>")
    for f in FACES:
        p.append(f"<h2>{'MAP' if f == 'face' else 'Other face'}</h2><p>{e(os.path.basename(scan['paths'][f]))}</p>"
                 f"<img alt='map with judged windows' src='{_overview(maps[f], [c for c in scan['cards'] if c['map'] == f], verdict, wpx)}'>")
    if called:
        p.append("<h2>Called windows, as the map shows them</h2>")
        for c in called:
            img, ok = C.cut(maps[c["map"]], c["yx"][0], c["yx"][1], wpx)
            hi = np.percentile(img[ok], 99.5)
            from PIL import Image
            p.append(f"<p>{c['name']}</p><img alt='{c['name']}' src='"
                     f"{_png64(Image.fromarray(C.u8(img / max(hi, 1e-6) * 255)))}'>")
    p.append(f"<p>{res['answers']} answers, {res['missing']} missing. Pack {res['pack_sha256'][:12]}. Judge: {e(scan['judge'])}.</p>")
    with open(path, "w") as fh:
        fh.write("\n".join(p) + "\n")


# ------------------------------------------------------------------ the whole scan

def _map_sha(m) -> str:
    """Hash of what was loaded, so that a Zarr folder changed in place counts as another map."""
    h = hashlib.sha256(json.dumps([list(m.values.shape), [int(v) for v in m.origin]]).encode())
    for a in (np.where(m.valid, m.values, 0).astype("<f4"), m.valid.astype(np.uint8)):
        h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()


def scan(face: str, other: str, known_path: str, out: str, um: float, top: int, backend, k: int, workers: int = 4,
         label: str = "", line_find: str | None = None, prepare_only: bool = False, log=print) -> dict:
    """Run or resume a scan in ``out``. A folder belongs to one set of inputs; the judge may only fill missing answers."""
    if top < 1:
        raise ValueError("--top must be at least 1")
    paths = {"face": face, "other": other}
    with open(known_path) as f:
        known = json.load(f)
    maps = {f: load_map(p) for f, p in paths.items()}
    inputs = hashlib.sha256(json.dumps([_map_sha(maps["face"]), _map_sha(maps["other"]), known, um, top, bool(line_find)],
                                       sort_keys=True).encode()).hexdigest()
    wpx = C.window_px(um)
    state, pack, key = (os.path.join(out, n) for n in ("scan.json", "pack", "key"))
    if os.path.exists(state):
        with open(state) as f:
            sc = json.load(f)
        if sc["inputs"] != inputs:
            raise ValueError(f"{out} holds a scan of other inputs; use a new folder")
        log(f"blindline scan: resuming {out}")
    else:
        lists, win = {}, window_mm(maps.values(), um)
        for name in ("scrollrank",) + (("line_find",) if line_find else ()):
            got = []
            for f in FACES:
                w = os.path.join(out, "rank", name, f)
                pts = rank_scrollrank(maps[f], um, w, win) if name == "scrollrank" else rank_line_find(maps[f], um, w, line_find)
                got += [(s, f, y, x) for s, y, x in pts]
            lists[name] = sorted(got, key=lambda t: -t[0])
        ranked = merge(lists)
        if not ranked:
            raise ValueError("the ranker found no window on either face")
        cards = choose(ranked, maps, wpx, top)
        spec = build_spec(known, os.path.dirname(os.path.abspath(known_path)), paths, um, cards)
        P.build(spec, pack, key, loaded=maps)      # the maps that were ranked, also if a file changes meanwhile
        with open(os.path.join(key, "key.json")) as f:
            void = {v["name"] for v in json.load(f)["void"]}      # the pack left these out: too little mapped surface
        cards = [c for c in cards if c["name"] not in void]
        for r in ranked:
            if r["card"] in void:
                r["status"], r["card"] = "not judged", None
        sc = {"inputs": inputs, "paths": paths, "pixel_um": um, "top": top, "window_px": list(wpx), "ranker_window_mm": win,
              "cards": cards, "ranked": ranked}
        with open(state, "w") as f:
            json.dump(sc, f, indent=1)
        n = sum(1 for r in ranked if r["status"] == "not judged")
        log(f"blindline scan: {len(ranked)} windows ranked, {len(cards)} to judge, {n} below the cut and not judged")
    if prepare_only:
        return {"status": "PREPARED", "pack": pack}
    st = J.run(pack, os.path.join(out, "votes.jsonl"), backend, k, workers, label, log=log)
    if st.get("stopped"):
        return {"status": "STOPPED", **st}
    res = S.score(pack, os.path.join(key, "key.json"), os.path.join(out, "votes.jsonl"), k)
    S.write_reports(res, os.path.join(out, "report"))
    sc["judge"] = " ".join(x for x in (backend.name, backend.model or "", label) if x)
    write_page(os.path.join(out, "scan.html"), res, sc, maps, pack)
    return {"status": res["status"], "missing": res["missing"], "page": os.path.join(out, "scan.html"),
            "called": [r["name"] for r in res["cards"] if r.get("verdict") == "CALLED"]}
