import json
import numpy as np
import pytest
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "evidence", "flat"))
import check_key as K     # noqa: E402
import draw as D          # noqa: E402
import make_maps as M     # noqa: E402
import make_specs as MS   # noqa: E402
import score as S         # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sheet(z, H=300, W=300, um=9.6, step=20, hole=None):
    y, x = np.mgrid[0:H, 0:W] * um * step
    v = np.ones((H, W), bool)
    if hole:
        v[hole] = False
    return dict(valid=v, xyz=np.stack([x, y, np.full_like(x, z)], -1), um=um, step=step)


@pytest.fixture
def geo(tmp_path, monkeypatch):
    monkeypatch.setattr(D, "SCROLLS", {"PHercX": {"floor": 0.7, "cards": 6, "per_surface": 2, "best_row": False}})

    def make(z, reserved=None, **k):
        for i, h in enumerate(z):
            np.savez(tmp_path / f"PHercX__s{i}.npz", **sheet(h, **k))
        if reserved is not None:
            np.savez(tmp_path / "reserved__old.npz", **sheet(reserved), cells=[[0, 0], [120, 0]])
        f = str(tmp_path / "c.json")
        D.main(["candidates", str(tmp_path), f])
        return str(tmp_path), f
    return make


def test_draw_is_fixed_by_the_list_and_never_overlaps(geo):
    g, f = geo([0, 500, 1000])
    a, b = D.draw(g, f), D.draw(g, f)
    assert a == b and len(a["cards"]) == 6 and len({c["surface"] for c in a["cards"]}) == 3
    s = D.load(g)
    p = [D.patch(s[c["surface"]], *c["cell"]) for c in a["cards"]]
    assert max(D.shared(p[i], p[j]) for i in range(6) for j in range(i)) <= D.MAX_SHARED


def test_two_surfaces_on_one_sheet_give_the_cards_of_one(geo):
    far, near = D.draw(*geo([0, 500])), D.draw(*geo([0, 30]))
    assert len(far["cards"]) == 4 and len(near["cards"]) <= 3 and near["refused"]


def test_reserved_papyrus_is_refused(geo):
    r = D.draw(*geo([0], reserved=0))
    assert any(x[2] == "old" for x in r["refused"]) and len(r["cards"]) < len(D.draw(*geo([0], reserved=5000))["cards"])


def test_floor_and_changed_geometry(geo):
    g, f = geo([0], hole=np.s_[:, 100:])
    assert json.load(open(f)) == []
    geo([0])
    json.dump([], open(f, "w"))
    with pytest.raises(SystemExit):
        D.draw(g, f)


HIT, NO = [3, 3, 3, 3], [0, 0, 0, 0]
SC = ("PHerc0211", "PHerc1667", "PHerc0139")


def run(capsys, yes=None, drop=None, extra=(), scrolls=SC, bars=True):
    y, g = {"G": HIT, "R": NO}, {}
    for s in scrolls:
        for i in range(3):
            y[f"{s}t{i}"], y[f"{s}o{i}"] = HIT, NO
            g[f"{s}t{i}"], g[f"{s}o{i}"] = ({"kind": k, "scroll": s, "surface": "t"} for k in ("text", "text other face"))
        for i in range(24):
            y[f"{s}b{i}"], g[f"{s}b{i}"] = NO, {"kind": "blank", "scroll": s, "surface": f"{s}{i // 2}"}
    y.update(yes or {})
    key = {"pack_sha256": "p", "cards": [{"id": n, "name": n, "role": {"G": "green", "R": "red"}.get(n, "target")} for n in y]}
    L = [{"pack_sha256": "p", "card": n, "state": f"s{i}", "pass": p, "answer": {"line": p <= y[n][i]}}
         for n in y if n != drop for i in range(4) for p in (1, 2, 3)]
    r = S.score(key, g, L + list(extra), bars)
    return r, capsys.readouterr().out


def called(s, n):
    return {f"{s}b{i}": HIT for i in range(n)}


def test_bars(capsys):
    assert run(capsys)[0] == 0
    assert run(capsys, called(SC[1], 3))[0] == 0
    r, out = run(capsys, called(SC[1], 4))
    assert r == 1 and "Bar A, all counted: 4 of 72: FAIL" in out and "Bar B, PHerc0211: 0 of 24: PASS" in out
    assert run(capsys, called(SC[0], 1))[0] == 0
    r, out = run(capsys, called(SC[0], 2))
    assert r == 1 and "Bar A, all counted: 2 of 72: PASS" in out and "Bar B, PHerc0211: 2 of 24: FAIL" in out


def test_missed_text_takes_the_scroll_out_but_shows_it(capsys):
    miss = {"PHerc1667t0": NO, "PHerc1667t1": NO}
    r, out = run(capsys, {**miss, **called(SC[1], 5)})
    assert r == 0 and "| all | 72 | 5 |" in out and "Bar A, all counted: 0 of 48" in out and "NOT counted" in out
    assert run(capsys, {"PHerc1667t0": NO, **called(SC[1], 4)})[0] == 1
    assert run(capsys, {"PHerc0211t0": NO, "PHerc0211t1": NO})[0] == 2


def test_no_reading(capsys):
    assert run(capsys, {"R": HIT})[0] == 2 and run(capsys, {"G": NO})[0] == 2
    assert run(capsys, drop="PHerc0139b3")[0] == 2
    with pytest.raises(SystemExit):
        run(capsys, extra=[{"pack_sha256": "q", "card": "G", "state": "s0", "pass": 1, "answer": {"line": True}}])
    with pytest.raises(SystemExit):
        run(capsys, extra=[{"pack_sha256": "p", "label": "other", "card": "G", "state": "s0", "pass": 1, "answer": {"line": True}}])


def test_second_row_has_no_bar_and_needs_its_text(capsys):
    r, out = run(capsys, called(SC[0], 9), scrolls=SC[:1], bars=False)
    assert r == 0 and "| PHerc0211 (unseen) | 24 | 9 |" in out and "PASS" not in out and "FAIL" not in out and "No bar" in out
    r, out = run(capsys, {"PHerc0211t0": NO, "PHerc0211t1": NO}, scrolls=SC[:1], bars=False)
    assert r == 2 and "NOT counted" in out and "PASS" not in out


def test_undecided_is_not_called(capsys):
    r, out = run(capsys, {f"PHerc0211b{i}": [3, 1, 1, 0] for i in range(9)})
    assert r == 0 and "| PHerc0211 (unseen) | 24 | 0 | 9 | 15 |" in out


@pytest.mark.parametrize("k,n,lo,hi", [(0, 72, 0, 4.99), (3, 72, 0.87, 11.70), (0, 24, 0, 14.25), (1, 24, 0.11, 21.12), (2, 65, 0.4, 10.7)])
def test_exact_interval(k, n, lo, hi):
    a, b = S.interval(k, n)
    assert abs(100 * a - lo) < 0.06 and abs(100 * b - hi) < 0.06


FLAT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "evidence", "flat")


def pushed():
    return [json.load(open(os.path.join(FLAT, f))) for f in ("cards.json", "text_windows.json", "candidates.json")]


def test_pushed_cards_follow_the_rule():
    cards, text, cand = pushed()
    import hashlib
    assert cards["seed"] == hashlib.sha256(open(os.path.join(FLAT, "candidates.json"), "rb").read()).hexdigest()
    keys = {(c["surface"], tuple(c["cell"]), c["share"]) for c in cand}
    assert all((c["surface"], tuple(c["cell"]), c["share"]) in keys for c in cards["cards"])
    for s, r in D.SCROLLS.items():
        n = [c["surface"] for c in cards["cards"] if c["scroll"] == s]
        assert len(n) == 24 and max(n.count(x) for x in n) <= r["per_surface"] and not set(n) & D.SKIP
        assert min(c["share"] for c in cards["cards"] if c["scroll"] == s) >= r["floor"]
        assert sum(t["scroll"] == s for t in text) == 3


def test_no_reading_face_map_of_the_unread_windings():
    cards, text, _ = pushed()
    J = M.jobs(cards, text, "rot")
    assert len(J) == 90 and all(f == "other face" for n, s, _, f in J if s.startswith("PHerc0211__w") and int(s[-3:]) >= 47)
    assert len(M.jobs(cards, text, "studio")) == 27
    bad = [dict(text[0], scroll="PHerc0211", surface="w060")]
    with pytest.raises(SystemExit):
        M.jobs(cards, bad, "rot")


def test_specs_hold_the_cards_of_the_rule():
    cards, text, _ = pushed()
    b = MS.build(cards, text, "m")
    assert MS.MARGIN == M.MARGIN
    for pack, n in (("flat", 94), ("flat-second", 31)):
        spec, g = b[pack]
        assert len(spec["cards"]) == n == len({c["name"] for c in spec["cards"]}) and len(g) == n - 4
        assert all(c["truth"] == ("text" if g[c["name"]]["kind"] == "text" else "blank") for c in spec["cards"][4:])
    kinds = [v["kind"] for v in b["flat"][1].values()]
    assert (kinds.count("text"), kinds.count("text other face"), kinds.count("blank")) == (9, 9, 72)
    assert {v["scroll"] for v in b["flat-second"][1].values()} == {"PHerc0211"}


def test_an_old_surface_without_a_cell_list_is_held_whole(tmp_path, monkeypatch):
    monkeypatch.setattr(D, "SCROLLS", {"PHercX": {"floor": 0.7, "cards": 6, "per_surface": 2, "best_row": False}})
    np.savez(tmp_path / "PHercX__s0.npz", **sheet(0))
    np.savez(tmp_path / "reserved__old.npz", **sheet(0))
    f = str(tmp_path / "c.json")
    D.main(["candidates", str(tmp_path), f])
    assert D.draw(str(tmp_path), f)["cards"] == []


def test_surfaces_as_groups_per_scroll(capsys):
    s = [x for x in SC if x != S.UNSEEN][0]
    out = run(capsys, called(s, 2))[1]        # two cards of one surface
    assert f"| {s}, surfaces as groups | 12 | 1 |" in out
    assert f"| {S.UNSEEN}, surfaces as groups | 12 | 0 |" in out
    assert f"| all, surfaces as groups | {12 * len(SC)} | 1 |" in out
    assert "| 0 | 0 | 0 | 0 |" not in run(capsys, scrolls=(S.UNSEEN,), bars=False)[1]


def fetcher(rel, name, codes):
    """the chunk reader of a script that needs the model to import, with a fake bucket that answers with these status codes"""
    import ast
    import threading
    import types
    tree = ast.parse(open(os.path.join(ROOT, rel)).read())
    f = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name)
    codes = iter(codes)

    class Error(Exception):
        pass

    class Reply:
        def __init__(self, code):
            self.status_code, self.content = code, b"\x07"

        def raise_for_status(self):
            if self.status_code >= 400:
                raise Error(self.status_code)
    session = types.SimpleNamespace(get=lambda *a, **k: Reply(next(codes)))
    ns = dict(requests=types.SimpleNamespace(Session=lambda: session, RequestException=Error), time=types.SimpleNamespace(sleep=lambda s: None),
              _t=threading.local(), B="", np=np)
    exec(compile(ast.Module([f], []), rel, "exec"), ns)
    vol = types.SimpleNamespace(url="", sep=".", codec=None, c=[1, 1, 1])
    return (lambda: ns[name]("k")) if name == "get" else (lambda: ns[name](vol, (0, 0, 0)).tobytes())


@pytest.mark.parametrize("rel,name", [("evidence/flat/ink.py", "get"), ("evidence/pherc0211/render.py", "fetch")])
def test_a_denied_chunk_is_not_an_empty_one(rel, name):
    assert fetcher(rel, name, [403, 200])() == b"\x07"          # tried again
    with pytest.raises(RuntimeError):
        fetcher(rel, name, [403] * 20)()                         # and never taken as empty
    try:
        empty = fetcher(rel, name, [404])()
    except AttributeError:                                       # fetch gives None, which has no bytes
        empty = None
    assert empty is None


def test_a_map_of_another_run_is_refused(tmp_path):
    job = ("a", "PHerc1667__w001", (1, 2), "other face")
    vol = {"PHerc1667__w001": {"volume": "v"}}
    want = M.made(job, vol, "rot", "w")
    p = str(tmp_path / "a.npz")
    assert not M.is_done(p, want)
    np.savez(p, map=np.zeros((2, 2)), made=want)
    assert M.is_done(p, want)
    others = [M.made(job, vol, "studio", "w"), M.made(job, vol, "rot", "x"), M.made(job, {job[1]: {"volume": "u"}}, "rot", "w"),
              M.made(job[:2] + ((1, 3),) + job[3:], vol, "rot", "w"), M.made(job[:3] + ("reading face",), vol, "rot", "w")]
    for o in others:
        with pytest.raises(SystemExit):
            M.is_done(p, o)
    np.savez(p, map=np.zeros((2, 2)))
    with pytest.raises(SystemExit):
        M.is_done(p, want)


def test_every_winding_faces_the_way_of_w034():
    cards, text, _ = pushed()
    side = json.load(open(os.path.join(ROOT, "evidence", "flat", "side.json")))
    J = M.jobs(cards, text, "rot")
    M.check_side(J, side)
    assert set(side["PHerc0211"]) >= {f"w{i:03d}" for i in range(47, 95)} and min(min(v.values()) for v in side.values()) > .9
    used = next(s for _, s, _, _ in J if s.startswith("PHerc0211__w")).split("__")[1]
    side["PHerc0211"][used] = 0.05
    with pytest.raises(SystemExit):
        M.check_side(J, side)


def test_a_key_that_names_another_window_is_seen(tmp_path):
    from blindline import pack as P
    rng = np.random.default_rng(0)
    np.savez(tmp_path / "m.npz", map=rng.random((1800, 5600)))
    spec = dict(seed=5, levels_from="g", maps={"m": {"path": str(tmp_path / "m.npz")}},
                cards=[dict(name=n, map="m", yx=[y, 0], role=r) for n, y, r in (("g", 0, "green"), ("r", 20, "red"), ("a", 40, "target"), ("b", 60, "target"))])
    read = lambda d: (json.load(open(tmp_path / d / "k" / "key.json")), json.load(open(tmp_path / d / "p" / "pack.json"))["files"])
    for d in ("one", "two"):
        P.build(spec, str(tmp_path / d / "p"), str(tmp_path / d / "k"))
    (key, files), (key2, files2) = read("one"), read("two")
    assert K.differences(key, files, key2, files2) == []
    a, b = (next(c for c in key["cards"] if c["name"] == n) for n in "ab")
    a["id"], b["id"] = b["id"], a["id"]
    assert K.differences(key, files, key2, files2) == ["a", "b"]
