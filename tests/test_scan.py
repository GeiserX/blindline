"""`blindline scan`, with small stand-ins for the two rankers (neither is a dependency)."""
import json
import os
import stat
import subprocess
import sys

import numpy as np
import pytest

from blindline import cards as C
from blindline import cli
from blindline import pack as P
from blindline import scan as N
from blindline.mapio import InkMap, load_map

EX = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "examples")
TOY = f"{sys.executable} {os.path.join(EX, 'toy_judge.py')} {{image}}"
# Scores a 20 mm window every 10 mm by its spread, so the face with marks wins. Refuses a map without its mask.
FAKE_RANKER = """#!{py}
import json, os, sys
import numpy as np, tifffile
from PIL import Image
a = sys.argv
um, out = float(a[a.index("--pixel-size-um") + 1]), a[a.index("--out") + 1]
m, ok = tifffile.imread(a[2]), np.asarray(Image.open(a[a.index("--mask") + 1])) > 0
assert m.shape == ok.shape
w = int(float(a[a.index("--window-mm") + 1]) * 1000 / um)
wins = [dict(x0=x, y0=y, x1=x + w, y1=y + w, score=float(m[y:y + w, x:x + w].std()))
        for y in range(0, m.shape[0] - w + 1, w // 2) for x in range(0, m.shape[1] - w + 1, w // 2)]
json.dump(dict(top_windows=sorted(wins, key=lambda v: -v["score"])), open(os.path.join(out, "windows.json"), "w"))
"""


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    d = tmp_path_factory.mktemp("scan")
    subprocess.run([sys.executable, os.path.join(EX, "synthetic.py"), str(d)], check=True, capture_output=True)
    (d / "bin").mkdir()
    exe = d / "bin" / "scrollrank"
    exe.write_text(FAKE_RANKER.format(py=sys.executable))
    exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
    json.dump({"pixel_um": 8.64, "maps": {"kn": {"path": "text_face.npy"}, "ko": {"path": "blank_face.npy"}},
               "cards": [{"name": "LINE", "role": "green", "map": "kn", "yx": [100, 400]},
                         {"name": "OTHER", "role": "red", "map": "ko", "yx": [100, 400]}]}, open(d / "known.json", "w"))
    return d


@pytest.fixture
def ranked_path(world, monkeypatch):
    monkeypatch.setenv("PATH", f"{world / 'bin'}{os.pathsep}{os.environ['PATH']}")


def args(world, out, *more):
    return ["scan", str(world / "text_face.npy"), "--other-face", str(world / "blank_face.npy"), "--known",
            str(world / "known.json"), "--out", str(out), "--pixel-um", "8.64", "--backend", "command", "--cmd", TOY,
            "--k", "1", *more]


def test_scan_end_to_end_says_what_was_not_judged(world, ranked_path, tmp_path, capsys):
    out = tmp_path / "s"
    assert cli.main(args(world, out, "--top", "3")) == 0
    sc = json.load(open(out / "scan.json"))
    n = {s: sum(r["status"] == s for r in sc["ranked"]) for s in ("judged", "covered", "not judged")}
    assert n["judged"] == 3 and n["not judged"] > 0
    page = open(out / "scan.html").read()
    assert f"{n['not judged']} of the {len(sc['ranked'])} ranked windows were not judged" in page
    assert "A window that was not judged is not blank" in " ".join(page.split())
    rep = {c["name"]: c for c in json.load(open(out / "report" / "report.json"))["cards"]}
    assert {"LINE", "OTHER", "scan_phase", "scan_block", "W01", "W02", "W03"} == set(rep)
    assert rep["W01"]["map"] == "face" and rep["W01"]["verdict"] == "CALLED"
    assert "Pack VALID" in page and "CALLED" in page


def test_scan_page_gives_no_reading_when_the_controls_fail(world, ranked_path, tmp_path):
    always = tmp_path / "yes.py"
    always.write_text("print('{\"line\": true, \"confidence\": 1, \"note\": \"\"}')")
    a = args(world, tmp_path / "s", "--top", "2")
    a[a.index("--cmd") + 1] = f"{sys.executable} {always} {{image}}"
    assert cli.main(a) == 4
    page = open(tmp_path / "s" / "scan.html").read()
    assert "no reading" in page and "Pack VALID" not in page and "'CALLED'" not in page


def test_scan_resumes_and_refuses_other_inputs(world, ranked_path, tmp_path, capsys):
    out = tmp_path / "s"
    assert cli.main(args(world, out, "--top", "2", "--prepare-only")) == 0
    assert not (out / "votes.jsonl").exists()
    before = open(out / "pack" / "pack.json").read()
    assert cli.main(args(world, out, "--top", "2")) == 0
    assert open(out / "pack" / "pack.json").read() == before
    with pytest.raises(ValueError, match="other inputs"):
        cli.main(args(world, out, "--top", "3"))


def test_a_surface_narrower_than_the_ranker_window_gets_a_smaller_one():
    def m(h, w):
        v = np.zeros((2200, 6000), bool)
        v[5:5 + h, 7:7 + w] = True
        return InkMap(v.astype(np.float32), v, (0, 0))
    assert N.window_mm([m(2000, 5000)], 10) == 20
    assert N.window_mm([m(1999, 5000)], 10) == 10
    assert N.window_mm([m(2100, 1500)], 10) == 10
    assert N.window_mm([m(2100, 5000), m(1300, 5000)], 10) == 10  # one window for both faces


def test_scan_sees_a_zarr_changed_in_place(world, ranked_path, tmp_path):
    import zarr
    z = zarr.open(str(tmp_path / "m.zarr"), mode="w", shape=np.load(world / "text_face.npy").shape, dtype="f4")
    z[:] = np.load(world / "text_face.npy")
    a = args(world, tmp_path / "s", "--top", "1", "--prepare-only")
    a[1] = str(tmp_path / "m.zarr")
    assert cli.main(a) == 0 and cli.main(a) == 0
    z[0, 0] = 0.123
    with pytest.raises(ValueError, match="other inputs"):
        cli.main(a)


def test_scan_does_not_count_a_dropped_card_as_judged(world, ranked_path, tmp_path, monkeypatch):
    real = N.choose

    def choose(ranked, maps, wpx, top):            # W02 hangs far off the map
        cards = real(ranked, maps, wpx, top)
        cards[1]["yx"] = [-1500, cards[1]["yx"][1]]
        return cards
    monkeypatch.setattr(N, "choose", choose)
    assert cli.main(args(world, tmp_path / "s", "--top", "2")) == 0
    sc = json.load(open(tmp_path / "s" / "scan.json"))
    assert [c["name"] for c in sc["cards"]] == ["W01"] and {r["card"] for r in sc["ranked"]} == {"W01", None}
    assert "of the 1 windows it judged" in open(tmp_path / "s" / "scan.html").read()


def test_scan_builds_the_cards_from_the_map_it_ranked(world, ranked_path, tmp_path, monkeypatch):
    path = tmp_path / "m.npy"
    np.save(path, np.load(world / "text_face.npy"))
    real = N.choose

    def choose(ranked, maps, wpx, top):            # the file changes after it was ranked
        np.save(path, np.load(world / "blank_face.npy"))
        return real(ranked, maps, wpx, top)
    monkeypatch.setattr(N, "choose", choose)
    a = args(world, tmp_path / "s", "--top", "1")
    a[1] = str(path)
    assert cli.main(a) == 0
    got = {c["name"]: c for c in json.load(open(tmp_path / "s" / "report" / "report.json"))["cards"]}
    assert got["W01"]["map"] == "face" and got["W01"]["verdict"] == "CALLED"


def test_scan_does_not_count_a_card_without_answers_as_judged(world, ranked_path, tmp_path, monkeypatch):
    real = N.S.score

    def score(*a):                                 # W02 lost one answer
        res = real(*a)
        for r in res["cards"]:
            if r["name"] == "W02":
                r["answers"], r["verdict"] = [0, 1, 1, 1], "NO READING"
        return res
    monkeypatch.setattr(N.S, "score", score)
    assert cli.main(args(world, tmp_path / "s", "--top", "2")) == 0
    sc, page = json.load(open(tmp_path / "s" / "scan.json")), open(tmp_path / "s" / "scan.html").read()
    left = sum(r["card"] != "W01" for r in sc["ranked"])
    assert "of the 1 windows it judged" in page and f"{left} of the {len(sc['ranked'])} ranked windows were not judged" in page


def test_scan_without_the_ranker_says_so(world, tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(ValueError, match="scrollrank is not installed"):
        cli.main(args(world, tmp_path / "s", "--prepare-only"))


def test_known_needs_a_green_and_no_target(world):
    kn = json.load(open(world / "known.json"))
    paths, tgt = {"face": "a", "other": "b"}, [{"name": "W01", "map": "face", "yx": [0, 0], "role": "target"}]
    red = dict(kn, cards=[c for c in kn["cards"] if c["role"] == "red"])
    with pytest.raises(ValueError, match="gate green"):
        N.build_spec(red, str(world), paths, 8.64, tgt)
    with pytest.raises(ValueError, match="only green and red"):
        N.build_spec(dict(kn, cards=kn["cards"] + tgt), str(world), paths, 8.64, tgt)
    s = N.build_spec(kn, str(world), paths, 9.362, tgt)
    assert s["maps"]["kn"] == {"path": str(world / "text_face.npy"), "pixel_um": 8.64}
    assert s["maps"]["face"]["pixel_um"] == 9.362 and s["levels_from"] == "LINE"


def test_merge_takes_the_rankers_in_turn():
    r = N.merge({"a": [(9, "face", 0, 0), (8, "face", 1, 1)], "b": [(0.2, "other", 2, 2)]})
    assert [(x["ranker"], x["ranker_place"], x["rank"]) for x in r] == [("a", 1, 1), ("b", 1, 2), ("a", 2, 3)]


def test_choose_covers_only_the_middle_of_a_card_on_the_same_face():
    m = InkMap(np.zeros((400, 4000), np.float32), np.ones((400, 4000), bool), (10, 100))
    def r(face, x, y=210):
        return {"face": face, "centre": [y, x]}
    ranked = [r("face", 2000), r("face", 2200), r("other", 2000), r("face", 2450), r("face", 120), r("face", 3900)]
    cards = N.choose(ranked, {"face": m, "other": m}, (200, 1000), 4)
    assert [x["status"] for x in ranked] == ["judged", "covered", "judged", "judged", "judged", "not judged"]
    assert [c["yx"] for c in cards] == [[110, 1500], [110, 1500], [110, 1950], [110, 100]]
    # the last card was moved inside the map; a map smaller than the card is centred in it
    assert N._place(100, 1000, 0, 400) == -300


def test_line_find_is_run_from_the_users_clone(tmp_path):
    repo = tmp_path / "clone"
    (repo / "discovery" / "fl" / "scripts").mkdir(parents=True)
    glyph = repo / "discovery" / "x_glyph"
    (glyph / "models").mkdir(parents=True)
    (glyph / "models" / "gA.pt").write_text("weights")
    (repo / "discovery" / "fl" / "scrolls.json").write_text("{}")
    helper = "import json\nW = '/home/author/work'\nSCROLLS = json.load(open(f'{W}/fl/scrolls.json'))\n"
    (glyph / "common.py").write_text(helper)
    (repo / "discovery" / "fl" / "scripts" / "line_find.py").write_text(
        "import json, os, sys\nW = '/home/author/work'\nsys.path.insert(0, f'{W}/x_glyph')\nimport common\nimport numpy as np\na = sys.argv\nz = np.load(a[a.index('--map') + 1])\n"
        "assert abs(z[z != 0].mean()) < 1e-3 and z[0, 0] == 0 and 'x_glyph' in os.environ['PYTHONPATH']\n"
        "assert open(a[a.index('--glyph') + 1]).read() == 'weights'\n"
        "c = [dict(score=1, poly=[[0, 0], [10, 0], [10, 4], [0, 4]]), dict(score=5, poly=[[20, 20], [40, 20], [40, 24], [20, 24]])]\n"
        "json.dump(dict(maps=[dict(candidates=c)]), open(a[a.index('--out') + 1], 'w'))\n")
    v = np.random.default_rng(0).random((50, 60)).astype(np.float32)
    ok = np.ones(v.shape, bool)
    ok[0] = False
    got = N.rank_line_find(InkMap(v, ok, (100, 200)), 9.362, str(tmp_path / "w"), str(repo))
    assert got == [(5.0, 122.0, 230.0), (1.0, 102.0, 205.0)]
    assert (glyph / "common.py").read_text() == helper  # the clone is untouched, and its weights are not copied
    assert not list((tmp_path / "w").rglob("*.pt"))


def test_maps_of_two_voxel_sizes_show_the_same_millimetres(tmp_path):
    """A bar 10 mm from the left edge lands in the same card column at both pixel sizes."""
    spec = {"levels_from": "a", "maps": {}, "cards": []}
    for n, um in (("a", 8.64), ("b", 17.28)):
        h, w = C.window_px(um)
        a = np.random.default_rng(1).random((h, w)).astype(np.float32) * 0.1
        x = int(10000 / um)
        a[:, x:x + int(1000 / um)] = 1
        np.save(tmp_path / f"{n}.npy", a)
        spec["maps"][n] = {"path": str(tmp_path / f"{n}.npy"), "pixel_um": um}
        spec["cards"].append({"name": n, "map": n, "yx": [0, 0], "role": "green" if n == "a" else "red"})
    P.build(spec, str(tmp_path / "p"), str(tmp_path / "k"))
    from PIL import Image
    peaks = []
    for c in json.load(open(tmp_path / "k" / "key.json"))["cards"]:
        im = np.asarray(Image.open(tmp_path / "p" / "s0" / f"{c['id']}.png")).astype(float)
        o = c["orientation"]
        im = im[:, ::-1] if o["rot180"] ^ o["mirror_lr"] else im
        peaks.append(int(im.mean(0).argmax()))
        assert c["valid_share"] == 1.0
    assert abs(peaks[0] - peaks[1]) <= 20 and 190 <= peaks[0] <= 215


def test_scan_ranks_in_canvas_pixels(world, ranked_path, tmp_path):
    a = np.load(world / "text_face.npy")
    np.savez(tmp_path / "m.npz", map=a, valid=np.ones(a.shape, bool), region=np.array([500, 500 + a.shape[0], 70, 70 + a.shape[1]]))
    s, y, x = N.rank_scrollrank(load_map(str(tmp_path / "m.npz")), 8.64, str(tmp_path / "w"), 20.0)[-1]
    w = int(20000 / 8.64)
    assert (y - 500) % (w // 2) == pytest.approx(w / 2 % (w // 2)) and (x - 70 - w / 2) % (w // 2) == 0
