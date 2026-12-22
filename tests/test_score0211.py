"""The scorer of evidence/RULE-0211.md on made-up votes: each bar can fail, and a failed gate gives no reading."""
import importlib.util
import json
import os

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("score0211", os.path.join(HERE, "evidence", "pherc0211", "score.py"))
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)

TEXT = ["v9_a", "v9_b", "v9_c", "v9_d", "v9_e", "v9_f", "v6_a", "v6_b", "w034_a", "w034_b", "w034_c"]
CUTS = [f"cut{i:02d}" for i in range(1, 41)]
PILOT = ["v9_a", "v9_f", "cut01"]
HIT, NONE = [3, 3, 3, 3], [0, 0, 0, 0]


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(S, "E", str(tmp_path))
    for d in ("keys", "votes", "specs"):
        (tmp_path / d).mkdir()

    def go(yes=None, drop=(), sha="p", absent=None):
        yes = {"G": HIT, "R": NONE, **{n: HIT for n in TEXT}, **{n: NONE for n in CUTS}, **(yes or {})}
        role = {"G": "green", "R": "red"}
        json.dump({n: "gate" if n in role else "text" if n in TEXT else "oblique cut" for n in yes},
                  open(tmp_path / "specs" / "0211.groups.json", "w"))
        for part in ("pilot", "main"):
            names = [n for n in yes if n in role or (n in PILOT) == (part == "pilot")]
            cards = [{"id": n, "name": n, "role": role.get(n, "target")} for n in names]
            json.dump({"pack_sha256": "p", "cards": cards}, open(tmp_path / "keys" / f"0211-{part}.key.json", "w"))
            votes = tmp_path / "votes" / f"0211-{part}-C.jsonl"
            votes.unlink(missing_ok=True)
            if part == absent:
                continue
            with open(votes, "w") as f:
                for n in names:
                    for i in range(4):
                        for p in range(1, 4):
                            if (n, i, p) not in drop:
                                f.write(json.dumps({"pack_sha256": sha, "card": n, "state": f"s{i}", "pass": p,
                                                    "answer": {"line": p <= yes[n][i]}}) + "\n")
        r = S.main("C")
        return r, capsys.readouterr().out
    return go


def test_both_bars_pass(run):
    r, out = run()
    assert r == 0 and "Detection: 11 of 11 called: PASS" in out and "False calls: 0 of 40: PASS" in out


def test_detection_needs_nine_cards_and_every_surface(run):
    assert run({n: NONE for n in ("v9_b", "v9_c")})[0] == 0
    assert run({n: NONE for n in ("v9_b", "v9_c", "v9_d")})[0] == 1
    assert run({n: NONE for n in ("v6_a", "v6_b")})[0] == 1  # nine called, but none on the line-two surface


def test_false_calls_stop_at_five_percent_and_undecided_is_listed(run):
    assert run({n: HIT for n in CUTS[:2]})[0] == 0
    r, out = run({n: HIT for n in CUTS[:3]})
    assert r == 1 and "False calls: 3 of 40: FAIL" in out
    r, out = run({"cut01": [3, 0, 0, 0], "cut02": [1, 1, 0, 0]})  # one hit; two stray yes and no hit
    assert r == 0 and "('cut01', [3, 0, 0, 0], 'UNDECIDED')" in out and "| oblique cut | 40 | 0 | 2 | 38 | 0 |" in out


@pytest.mark.parametrize("bad", [{"G": [3, 3, 0, 0]}, {"R": [3, 0, 0, 0]}])
def test_a_failed_gate_gives_no_reading(run, bad):
    r, out = run(bad)
    assert r == 2 and "NOT VALID" in out and "NO READING" in out


def test_a_missing_answer_gives_no_reading(run):
    assert run(drop={("cut05", 2, 3)})[0] == 2
    assert run(drop={("R", 0, 1)})[0] == 2
    r, out = run(drop={("v9_a", 0, 1)})      # incomplete, not a miss of known text
    assert r == 2 and "STOP" not in out


@pytest.mark.parametrize("part", ["pilot", "main"])
def test_one_part_alone_gives_no_reading(run, part):
    r, out = run(absent=part)
    assert r == 2 and "NO READING" in out and "PASS" not in out


@pytest.mark.parametrize("card", ["v9_a", "v9_f"])
def test_a_first_part_that_misses_known_text_stops(run, card):
    r, out = run({card: NONE})
    assert r == 1 and "STOP" in out and "PASS" not in out


def test_votes_of_another_pack_are_refused(run):
    with pytest.raises(SystemExit, match="another pack"):
        run(sha="q")
