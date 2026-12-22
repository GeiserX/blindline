import json
import os
import subprocess
import sys

import numpy as np
import pytest

from blindline import cards as C
from blindline import judge as J
from blindline import pack as P
from blindline import score as S
from blindline.mapio import load_map

HERE = os.path.dirname(os.path.abspath(__file__))
EX = os.path.join(os.path.dirname(HERE), "examples")


@pytest.fixture(scope="module")
def example(tmp_path_factory):
    d = tmp_path_factory.mktemp("ex")
    subprocess.run([sys.executable, os.path.join(EX, "synthetic.py"), str(d)], check=True, capture_output=True)
    spec = json.load(open(d / "spec.json"))
    P.build(spec, str(d / "pack"), str(d / "key"))
    return d, spec


# ------------------------------------------------------------------ maps

def test_map_rejects_values_outside_0_1(tmp_path):
    np.save(tmp_path / "m.npy", np.full((10, 10), 3.0, np.float32))
    with pytest.raises(ValueError, match="0..1"):
        load_map(str(tmp_path / "m.npy"))


def test_map_rejects_3d(tmp_path):
    np.save(tmp_path / "m.npy", np.zeros((2, 3, 4), np.float32))
    with pytest.raises(ValueError, match="2D"):
        load_map(str(tmp_path / "m.npy"))


def test_npz_region_sets_origin(tmp_path):
    np.savez(tmp_path / "m.npz", map=np.zeros((5, 6), np.float16), valid=np.ones((5, 6), bool),
             region=np.array([10, 15, 20, 26]))
    m = load_map(str(tmp_path / "m.npz"))
    assert m.origin == (10, 20)


def test_uint8_tif_is_scaled(tmp_path):
    import tifffile
    tifffile.imwrite(tmp_path / "m.tif", np.full((4, 4), 255, np.uint8))
    assert load_map(str(tmp_path / "m.tif")).values.max() == pytest.approx(1.0)


def test_zarr_map(tmp_path):
    import zarr
    z = zarr.open(str(tmp_path / "m.zarr"), mode="w", shape=(8, 8), dtype="f4")
    z[:] = 0.5
    assert load_map(str(tmp_path / "m.zarr")).values.mean() == pytest.approx(0.5)


def test_tifxyz_mask(tmp_path):
    import tifffile
    x = np.ones((4, 4), np.float32)
    x[:2] = -1
    for c in "xyz":
        tifffile.imwrite(tmp_path / f"{c}.tif", x)
    np.save(tmp_path / "m.npy", np.full((8, 8), 0.5, np.float32))
    m = load_map(str(tmp_path / "m.npy"), tifxyz=str(tmp_path))
    assert not m.valid[:4].any() and m.valid[4:].all()


# ------------------------------------------------------------------ cards

def test_rank_match_gives_every_card_the_same_levels():
    rng = np.random.default_rng(0)
    levels = np.sort(rng.random(5000) * 255)
    a = C.u8(C.rank_match(rng.random((40, 50)) * 10, np.ones((40, 50), bool), levels, rng))
    b = C.u8(C.rank_match(rng.random((40, 50)) * 200 + 50, np.ones((40, 50), bool), levels, rng))
    assert np.array_equal(np.sort(a.ravel()), np.sort(b.ravel()))


def test_cut_outside_map_is_no_data():
    m = load_map.__globals__["InkMap"](values=np.ones((100, 100), np.float32), valid=np.ones((100, 100), bool),
                                       origin=(0, 0))
    img, valid = C.cut(m, 5000, 5000, (1728, 5616))
    assert not valid.any()


def test_shuffles_keep_levels_and_change_pixels():
    rng = np.random.default_rng(1)
    img = rng.random(C.CARD) * 255
    v = np.ones(C.CARD, bool)
    ph = C.phase_shuffle(img, v, rng)
    bl = C.block_shuffle(img, v, rng)
    assert np.allclose(np.sort(ph.ravel()), np.sort(img.ravel()))
    assert np.allclose(np.sort(bl.ravel()), np.sort(img.ravel()))
    assert not np.allclose(ph, img) and not np.allclose(bl, img)


def test_png_size_is_constant():
    a = C.png_stored(np.zeros(C.CARD, np.uint8))
    b = C.png_stored(np.random.default_rng(0).integers(0, 255, C.CARD).astype(np.uint8))
    assert len(a) == len(b)


# ------------------------------------------------------------------ pack

def test_pack_verifies(example):
    d, _ = example
    m = P.verify(str(d / "pack"))
    assert m["n_cards"] == 6 and len(m["files"]) == 24


def test_pack_names_hide_cards(example):
    d, spec = example
    names = {c["name"] for c in spec["cards"]}
    for s in C.STATES:
        for f in os.listdir(d / "pack" / s):
            assert f[:-4] not in names
    assert "name" not in open(d / "pack" / "pack.json").read()


def test_verify_catches_a_changed_byte(example, tmp_path):
    import shutil
    d, _ = example
    q = tmp_path / "pack"
    shutil.copytree(d / "pack", q)
    f = next((q / "s0").iterdir())
    b = bytearray(f.read_bytes())
    b[-20] ^= 1
    f.write_bytes(bytes(b))
    with pytest.raises(ValueError, match="changed"):
        P.verify(str(q))


def test_verify_catches_an_extra_file(example, tmp_path):
    import shutil
    d, _ = example
    q = tmp_path / "pack"
    shutil.copytree(d / "pack", q)
    (q / "s1" / "extra.png").write_bytes(b"x")
    with pytest.raises(ValueError, match="not in pack.json"):
        P.verify(str(q))


def test_key_inside_pack_is_refused(example, tmp_path):
    _, spec = example
    with pytest.raises(ValueError, match="outside"):
        P.build(spec, str(tmp_path / "p"), str(tmp_path / "p" / "key"))


def test_spec_needs_gate_controls(example, tmp_path):
    _, spec = example
    s2 = dict(spec, cards=[c for c in spec["cards"] if c["role"] != "red"])
    with pytest.raises(ValueError, match="gate"):
        P.build(s2, str(tmp_path / "p"), str(tmp_path / "k"))


def test_min_share_keeps_a_low_surface_only_where_it_is_set(example, tmp_path):
    s = json.loads(json.dumps(example[1]))
    t = next(c for c in s["cards"] if c["role"] == "green")
    np.save(tmp_path / "low.npy", np.load(s["maps"][t["map"]]["path"])[:480])
    s["maps"]["low"] = {"path": str(tmp_path / "low.npy")}
    s["cards"] = [c for c in s["cards"] if c["role"] != "target"] + [
        {"name": n, "role": "target", "map": "low", "yx": [-600, 0], **k} for n, k in (("a", {}), ("b", {"min_share": 0.2}))]
    r = P.build(s, str(tmp_path / "p"), str(tmp_path / "k"))
    key = json.load(open(tmp_path / "k" / "key.json"))
    assert [v["name"] for v in key["void"]] == ["a"] and r["void"] == 1 and "b" in [c["name"] for c in key["cards"]]


def test_gate_card_without_surface_is_void(example, tmp_path):
    _, spec = example
    s2 = json.loads(json.dumps(spec))
    s2["cards"][1]["yx"] = [90000, 90000]
    with pytest.raises(C.Void):
        P.build(s2, str(tmp_path / "p"), str(tmp_path / "k"))


def test_grid_covers_map():
    m = load_map.__globals__["InkMap"](values=np.zeros((4000, 9000), np.float32),
                                       valid=np.ones((4000, 9000), bool), origin=(100, 50))
    g = P.grid_cards(m, "m", (1728, 5616))
    ys = sorted({c["yx"][0] for c in g})
    xs = sorted({c["yx"][1] for c in g})
    assert ys[0] == 100 and ys[-1] + 1728 == 4100 and xs[0] == 50 and xs[-1] + 5616 == 9050


def test_scrollrank_import(tmp_path):
    (tmp_path / "w.json").write_text(json.dumps({"top_windows": [
        {"y0": 0, "x0": 0, "y1": 2000, "x1": 2000, "score": 0.9},
        {"y0": 1000, "x0": 5000, "y1": 3000, "x1": 7000, "score": 0.5}]}))
    c = P.scrollrank_cards(str(tmp_path / "w.json"), "m", (1728, 5616), top=1)
    assert len(c) == 1 and c[0]["yx"] == [1000 - 864, 1000 - 2808]


# ------------------------------------------------------------------ judge

A = '{"line": true, "confidence": 0.9, "note": "x"}'


@pytest.mark.parametrize("text", [A, f"  {A}\n", f"```json\n{A}\n```", f"```\n{A}\n```\n", f"````json\n{A}\n````", f"```\n{A}\n````",
                                  A + '\n{"model_used": ["m"]}', f'```json\n{A}\n```\n{{"model_used": ["m"]}}'])
def test_parse_answer_takes_a_reply_that_is_only_the_answer(text):
    assert J.parse_answer(text) == {"line": True, "confidence": 0.9, "note": "x"}


@pytest.mark.parametrize("text", [f"I cannot judge this image. An answer would look like {A}", f"{A} is only an example.",
                                  f"I cannot see it.\n```json\n{A}\n```", f"````\n{A}\n```", f'{A}\n{{"line": false}}', f'{{"a": 1}} {A}',
                                  '{"line": "yes"}', '{"a": 1}', "[1]", "no json", "", None])
def test_parse_answer_voids_anything_else(text):
    assert J.parse_answer(text) is None


def _judge(tmp_path, reply):
    p = tmp_path / f"judge{len(list(tmp_path.glob('judge*')))}.py"
    p.write_text(f"print({reply!r})\n")
    return J.make_backend("command", None, f"{sys.executable} {p} {{image}}")


def test_journal_of_another_judge_is_refused(example, tmp_path):
    d, _ = example
    j = str(tmp_path / "v.jsonl")
    one, two = _judge(tmp_path, A), _judge(tmp_path, A)
    J.run(str(d / "pack"), j, one, 1, limit=2, log=lambda *_: None)
    J.run(str(d / "pack"), j, one, 1, limit=1, log=lambda *_: None)
    with pytest.raises(ValueError, match="another judge"):
        J.run(str(d / "pack"), j, two, 1, limit=1, log=lambda *_: None)
    assert len(open(j).readlines()) == 3


def test_score_refuses_votes_of_two_judges_or_another_pack(example, tmp_path):
    d, _ = example
    sha = json.load(open(d / "pack" / "pack.json"))["pack_sha256"]
    base = {"state": "s0", "card": "c", "pass": 1, "answer": {"line": True}, "pack_sha256": sha, "judge": "a"}
    for change, msg in (({"judge": "b"}, "another judge"), ({"judge": None}, "another judge"),
                        ({"pack_sha256": "0" * 64}, "another pack")):
        j = tmp_path / "v.jsonl"
        j.write_text("".join(json.dumps(x) + "\n" for x in (base, {**base, **change})))
        with pytest.raises(ValueError, match=msg):
            S.score(str(d / "pack"), str(d / "key" / "key.json"), str(j), 1)


def _old_line(**kw):
    return json.dumps({"state": "s0", "card": "c", "pass": 1, "answer": {"line": True}, "backend": "gemini", **kw}) + "\n"


def test_untagged_journal_is_scored_only_with_one_model_and_never_resumed(example, tmp_path):
    d, _ = example
    j = tmp_path / "v.jsonl"
    j.write_text(_old_line(model="a") + _old_line(model="a"))
    S.score(str(d / "pack"), str(d / "key" / "key.json"), str(j), 1)
    with pytest.raises(ValueError, match="unknown one"):
        J.run(str(d / "pack"), str(j), J.make_backend("gemini", "a", None), 1, limit=1, log=lambda *_: None)
    j.write_text(_old_line(model="a") + _old_line(model="b"))
    with pytest.raises(ValueError, match="another judge"):
        S.score(str(d / "pack"), str(d / "key" / "key.json"), str(j), 1)


def _recount(rows, tmp_path):
    root = os.path.dirname(HERE)
    j = tmp_path / "v.jsonl"
    j.write_text("".join(json.dumps(x) + "\n" for x in rows))
    return subprocess.run([sys.executable, os.path.join(root, "evidence", "recount.py"),
                           os.path.join(root, "evidence", "keys", "validation.key.json"), str(j), "3"],
                          capture_output=True, text=True)


def test_recount_accepts_the_evidence_and_refuses_what_score_refuses(tmp_path):
    root = os.path.dirname(HERE)
    rows = [json.loads(x) for x in open(os.path.join(root, "evidence", "votes", "validation-C.jsonl"))]
    good = _recount(rows, tmp_path)
    assert good.returncode == 0 and "\nVALID" in good.stdout
    short = _recount(rows[1:], tmp_path)
    assert short.returncode == 1 and "INCOMPLETE" in short.stdout
    flipped = _recount([{**x, "answer": {"line": False}} for x in rows], tmp_path)
    assert flipped.returncode == 1 and "INVALID" in flipped.stdout
    mixed = _recount([{**rows[0], "model": "other"}] + rows[1:], tmp_path)
    assert mixed.returncode == 1 and "more than one judge" in mixed.stderr
    labels = _recount([{**rows[0], "label": "other"}] + rows[1:], tmp_path)
    assert labels.returncode == 1 and "more than one judge" in labels.stderr
    other = _recount([{**rows[0], "pack_sha256": "0" * 64}] + rows[1:], tmp_path)
    assert other.returncode == 1 and "another pack" in other.stderr


@pytest.mark.parametrize("cls,var", [(J.OpenAI, "OPENAI_API_KEY"), (J.Anthropic, "ANTHROPIC_API_KEY"),
                                     (J.Gemini, "GEMINI_API_KEY")])
def test_api_backends_send_image_and_read_answer(monkeypatch, tmp_path, cls, var):
    png = tmp_path / "c.png"
    png.write_bytes(C.png_stored(np.zeros((4, 4), np.uint8)))
    monkeypatch.setenv(var, "test-key")
    seen = {}
    reply = '{"line": true, "confidence": 0.8, "note": "a row"}'

    def fake_post(url, body, headers):
        seen.update(url=url, body=json.dumps(body), headers=headers)
        if cls is J.OpenAI:
            return {"output_text": reply}
        if cls is J.Anthropic:
            return {"content": [{"type": "text", "text": reply}]}
        return {"candidates": [{"content": {"parts": [{"text": reply}]}}]}

    monkeypatch.setattr(J, "_post", fake_post)
    ans, _ = cls(model="m").ask(str(png), "prompt")
    assert ans["line"] is True
    assert "test-key" in json.dumps(seen["headers"]) and "base64" in seen["body"] or "iVBOR" in seen["body"]


def test_api_backend_without_key_stops(monkeypatch, tmp_path):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(J.Stop):
        J.OpenAI(model="m").ask(str(tmp_path / "x.png"), "p")


def toy_cmd():
    return f"{sys.executable} {os.path.join(EX, 'toy_judge.py')} {{image}}"


def test_end_to_end_with_toy_judge(example, tmp_path):
    d, _ = example
    jr = str(tmp_path / "votes.jsonl")
    st = J.run(str(d / "pack"), jr, J.make_backend("command", None, toy_cmd()), k=2, workers=4, log=lambda *a: None)
    assert st["missing"] == 0 and st["failed"] == 0
    res = S.score(str(d / "pack"), str(d / "key" / "key.json"), jr, 2)
    byname = {r["name"]: r for r in res["cards"]}
    assert res["status"] == "VALID", [(r["name"], r["yes"]) for r in res["cards"]]
    assert byname["T1"]["verdict"] == "CALLED" and byname["T2"]["verdict"] == "QUIET"
    # rerun fills nothing
    st2 = J.run(str(d / "pack"), jr, J.make_backend("command", None, toy_cmd()), k=2, log=lambda *a: None)
    assert st2["ok"] == 0


def test_command_failure_is_logged_not_counted(example, tmp_path):
    d, _ = example
    jr = str(tmp_path / "v.jsonl")
    st = J.run(str(d / "pack"), jr, J.make_backend("command", None, "false"), k=1, log=lambda *a: None)
    assert st["missing"] == 24 and st["failed"] == 24


def test_command_login_error_stops(example, tmp_path):
    d, _ = example
    jr = str(tmp_path / "v.jsonl")
    cmd = f"{sys.executable} -c \"import sys; print('401 Unauthorized'); sys.exit(1)\""
    st = J.run(str(d / "pack"), jr, J.make_backend("command", None, cmd), k=1, workers=1, log=lambda *a: None)
    assert st["stopped"] and st["missing"] == 24


def test_journal_keeps_the_whole_reply(example, tmp_path):
    d, _ = example
    note = "x" * 5000
    out = json.dumps({"line": True, "note": note})
    for name, tail, answers in (("ok", "", 1), ("bad", "; sys.exit(1)", 0)):
        script = tmp_path / f"{name}.py"
        script.write_text(f"import sys; print({out!r}){tail}")
        jr = str(tmp_path / f"{name}.jsonl")
        J.run(str(d / "pack"), jr, J.make_backend("command", None, f"{sys.executable} {script}"), k=1, limit=1,
              log=lambda *a: None)
        recs = [json.loads(line) for line in open(jr)]
        assert len(S.votes(jr)) == answers and all(note in r["raw"] for r in recs)


# ------------------------------------------------------------------ Codex CLI adapter

ANSWER = '{"line":true,"confidence":0.9,"note":"n"}'


def codex_judge(tmp_path, events, code=0, stderr=""):
    """Run codex_cli.py with a stub in place of codex; the stub writes its arguments to args.json."""
    stub = tmp_path / "codex_stub.py"
    stub.write_text("import json, os, sys\n"
                    f"json.dump([sys.argv[1:], os.listdir(sys.argv[sys.argv.index('-C') + 1])], open({str(tmp_path / 'args.json')!r}, 'w'))\n"
                    f"sys.stderr.write({stderr!r})\n"
                    f"print({chr(10).join(json.dumps(e) for e in events)!r})\n"
                    f"sys.exit({code})\n")
    (tmp_path / "card.png").write_bytes(b"png")
    cmd = (f"{sys.executable} {os.path.join(EX, 'cli_judges', 'codex_cli.py')} --model m1 --effort high "
           f"--codex '{sys.executable} {stub}' {{image}} {{prompt_file}}")
    return J.make_backend("command", None, cmd).ask(str(tmp_path / "card.png"), "the prompt")


def item(kind, stage="completed", **kw):
    return {"type": f"item.{stage}", "item": {"id": "i", "type": kind, **kw}}


def test_codex_adapter_reads_a_clean_session(tmp_path):
    ans, raw = codex_judge(tmp_path, [{"type": "turn.started"}, item("reasoning", text="r"),
                                      item("agent_message", text=ANSWER),
                                      {"type": "turn.completed", "usage": {"output_tokens": 7}}])
    assert ans["line"] is True
    last = json.loads(raw.strip().splitlines()[-1])
    assert last == {"model_asked": "m1", "effort_asked": "high", "model_reported": None, "usage": {"output_tokens": 7}}


def test_codex_adapter_sends_the_card_and_turns_the_tools_off(tmp_path):
    codex_judge(tmp_path, [item("agent_message", text=ANSWER)])
    args, folder = json.load(open(tmp_path / "args.json"))
    off = {args[i + 1] for i, a in enumerate(args) if a == "--disable"}
    assert {"shell_tool", "unified_exec", "view_image", "browser_use", "computer_use", "image_generation"} <= off
    assert args[args.index("-i") + 1] == str(tmp_path / "card.png") and args[-2:] == ["--", "the prompt"]
    assert 'model_reasoning_effort="high"' in args and 'web_search="disabled"' in args
    assert {"--ephemeral", "--ignore-user-config", "--ignore-rules"} <= set(args)
    assert args[args.index("-m") + 1] == "m1" and args[args.index("-s") + 1] == "read-only" and folder == []


@pytest.mark.parametrize("extra", [item("command_execution"), item("command_execution", "started"),
                                   item("web_search"), item("some_new_tool"), item("error", message="w")])
def test_codex_adapter_voids_a_reply_after_a_tool_call(tmp_path, extra):
    ans, raw = codex_judge(tmp_path, [extra, item("agent_message", text=ANSWER)])
    assert ans is None and "answer discarded" in raw and ANSWER in raw


def codex_bytes(tmp_path, data, **env):
    """Run codex_cli.py on a session of raw bytes."""
    (tmp_path / "s.py").write_text(f"import sys\nsys.stdout.buffer.write({data!r})\n")
    (tmp_path / "p.txt").write_text("p")
    return subprocess.run([sys.executable, os.path.join(EX, "cli_judges", "codex_cli.py"), "--model", "m", "--codex",
                           f"{sys.executable} {tmp_path / 's.py'}", str(tmp_path / "c.png"), str(tmp_path / "p.txt")],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", env=dict(os.environ, **env))


def test_codex_adapter_voids_a_session_with_a_broken_byte(tmp_path):
    """The broken byte sits in the type of a tool event, which would otherwise pass unseen."""
    tool = json.dumps(item("command_execution")).encode().replace(b"item.", b"it\xffem.")
    r = codex_bytes(tmp_path, tool + b"\n" + json.dumps(item("agent_message", text=ANSWER)).encode() + b"\n")
    assert r.returncode == 1 and "bytes that are not text" in r.stderr and ANSWER in r.stdout
    assert "command_execution" in r.stderr  # the damaged event itself is kept


def test_codex_adapter_reads_utf8_and_prints_under_any_locale(tmp_path, monkeypatch):
    import importlib.util
    spec = importlib.util.spec_from_file_location("codex_cli", os.path.join(EX, "cli_judges", "codex_cli.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    real, seen = subprocess.Popen, []
    monkeypatch.setattr(m.subprocess, "Popen", lambda *a, **k: seen.append(k.get("encoding")) or real(*a, **k))
    assert m.run([sys.executable, "-c", "print(1)"], 20)[0] == 0 and seen == ["utf-8"]
    note = ANSWER.replace('"note":"', '"note":"\u03c0 ')
    assert note != ANSWER
    event = json.dumps(item("agent_message", text=note), ensure_ascii=False).encode()
    r = codex_bytes(tmp_path, event + b"\n", PYTHONIOENCODING="latin-1")
    assert r.returncode == 0 and J.parse_answer(r.stdout)["note"].startswith("\u03c0")


def test_codex_adapter_voids_text_beside_the_answer(tmp_path):
    ans, raw = codex_judge(tmp_path, [item("agent_message", text="Let me look."), item("agent_message", text=ANSWER)])
    assert ans is None and "Let me look." in raw


def test_codex_adapter_failed_session_is_no_answer_and_a_limit_stops(tmp_path):
    ans, raw = codex_judge(tmp_path, [item("agent_message", text=ANSWER)], code=1, stderr="stream lost" + "x" * 3000)
    assert ans is None and ANSWER in raw and "stream lost" + "x" * 3000 in raw
    with pytest.raises(J.Stop):
        codex_judge(tmp_path, [{"type": "turn.failed", "error": {"message": "You've hit your usage limit"}}], code=1)


def test_codex_adapter_timeout_keeps_the_reply_and_kills_the_whole_session(tmp_path):
    import time
    late = tmp_path / "late"
    stub = tmp_path / "stuck.sh"
    # The launcher starts a child that would write a file later. It must die with the call.
    stub.write_text(f"echo '{json.dumps(item('agent_message', text='half'))}'\nprintf '{{\"type\":\"item.comp'\n(sleep 4; touch {late}) &\nwait\n")
    (tmp_path / "p.txt").write_text("p")
    r = subprocess.run([sys.executable, os.path.join(EX, "cli_judges", "codex_cli.py"), "--model", "m", "--timeout", "2",
                        "--codex", f"bash {stub}", str(tmp_path / "c.png"), str(tmp_path / "p.txt")],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "half" in r.stdout and "no end of the session" in r.stderr
    assert '{"type":"item.comp' in r.stderr
    time.sleep(3)
    assert not late.exists()


def test_codex_adapter_refuses_a_timeout_past_blindlines_own(tmp_path):
    r = subprocess.run([sys.executable, os.path.join(EX, "cli_judges", "codex_cli.py"), "--model", "m", "--timeout", "700",
                        "--codex", "true", "c.png", "p.txt"], capture_output=True, text=True)
    assert r.returncode == 2 and "at most 570" in r.stderr and J.TIMEOUT > 570


def test_a_call_that_stops_the_run_is_in_the_journal(example, tmp_path):
    d, _ = example
    script, jr = tmp_path / "s.py", str(tmp_path / "v.jsonl")
    script.write_text(f"import sys; print('reply' + 'x' * 2000); print({ANSWER!r}); sys.exit('429 usage limit')")
    st = J.run(str(d / "pack"), jr, J.make_backend("command", None, f"{sys.executable} {script}"), k=1, workers=1,
               log=lambda *a: None)
    recs = [json.loads(line) for line in open(jr)]
    assert st["stopped"] and len(recs) == 1 and recs[0]["answer"] is None and recs[0]["error"].startswith("Stop: ")
    assert "reply" + "x" * 2000 in recs[0]["raw"] and ANSWER in recs[0]["raw"]


def test_two_labels_do_not_share_a_journal(example, tmp_path):
    d, _ = example
    jr = str(tmp_path / "v.jsonl")
    b = J.make_backend("command", None, toy_cmd())
    J.run(str(d / "pack"), jr, b, k=1, limit=2, label="account A", log=lambda *a: None)
    with pytest.raises(ValueError, match="label"):
        J.run(str(d / "pack"), jr, b, k=1, label="account B", log=lambda *a: None)
    J.run(str(d / "pack"), jr, b, k=1, limit=1, label="account A", log=lambda *a: None)
    assert len(S.votes(jr)) == 3


def test_missing_target_answer_fails_score_and_recount(tmp_path, monkeypatch):
    from blindline import cli
    root = os.path.dirname(HERE)
    key = os.path.join(root, "evidence", "keys", "search.key.json")
    target = next(c["id"] for c in json.load(open(key))["cards"] if c["role"] == "target")
    rows = open(os.path.join(root, "evidence", "votes", "search-codexA.jsonl")).read().splitlines()
    i = next(i for i, x in enumerate(rows) if json.loads(x)["card"] == target)
    (tmp_path / "v.jsonl").write_text("\n".join(rows[:i] + rows[i + 1:]) + "\n")
    r = subprocess.run([sys.executable, os.path.join(root, "evidence", "recount.py"), key, str(tmp_path / "v.jsonl"), "2"],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "INCOMPLETE" in r.stdout
    args = ["score", "p", "--key", "k", "--journal", "j", "--out", str(tmp_path)]
    monkeypatch.setattr(S, "write_reports", lambda *a: None)
    for missing, code in ((0, 0), (1, 4)):
        monkeypatch.setattr(S, "score", lambda *a, m=missing: {"status": "VALID", "answers": 1, "missing": m})
        assert cli.main(args) == code


# ------------------------------------------------------------------ score

def _write_votes(path, key, k, yes_for):
    with open(path, "w") as f:
        for c in key["cards"]:
            for s in C.STATES:
                for p in range(1, k + 1):
                    f.write(json.dumps({"state": s, "card": c["id"], "pass": p,
                                        "answer": {"line": yes_for(c, s, p), "confidence": 1, "note": ""}}) + "\n")


def _truth(c, s, p):
    return c["role"] == "green" or c.get("truth") == "text"


def test_score_valid_and_verdicts(example, tmp_path):
    d, _ = example
    key = json.load(open(d / "key" / "key.json"))
    _write_votes(tmp_path / "v.jsonl", key, 3, _truth)
    res = S.score(str(d / "pack"), str(d / "key" / "key.json"), str(tmp_path / "v.jsonl"), 3)
    assert res["status"] == "VALID"
    v = {r["name"]: r["verdict"] for r in res["cards"]}
    assert v["T1"] == "CALLED" and v["T2"] == "QUIET"


def test_target_hit_in_one_state_is_undecided(example, tmp_path):
    d, _ = example
    key = json.load(open(d / "key" / "key.json"))
    _write_votes(tmp_path / "v.jsonl", key, 3,
                 lambda c, s, p: c["role"] == "green" or (c["name"] == "T1" and s == "s1"))
    res = S.score(str(d / "pack"), str(d / "key" / "key.json"), str(tmp_path / "v.jsonl"), 3)
    v = {r["name"]: r["verdict"] for r in res["cards"]}
    assert res["status"] == "VALID" and v["T1"] == "UNDECIDED"


def test_score_red_yes_makes_pack_invalid(example, tmp_path):
    d, _ = example
    key = json.load(open(d / "key" / "key.json"))
    _write_votes(tmp_path / "v.jsonl", key, 3, lambda c, s, p: _truth(c, s, p) or (c["name"] == "PHASE" and s == "s2"))
    res = S.score(str(d / "pack"), str(d / "key" / "key.json"), str(tmp_path / "v.jsonl"), 3)
    assert res["status"] == "INVALID"
    assert all(r["verdict"] == "NO READING" for r in res["cards"] if r["role"] == "target")


def test_score_two_stray_red_yes_is_not_quiet_at_k3(example, tmp_path):
    d, _ = example
    key = json.load(open(d / "key" / "key.json"))
    stray = {("s0", 1), ("s3", 2)}
    _write_votes(tmp_path / "v.jsonl", key, 3,
                 lambda c, s, p: _truth(c, s, p) or (c["name"] == "OTHER" and (s, p) in stray))
    res = S.score(str(d / "pack"), str(d / "key" / "key.json"), str(tmp_path / "v.jsonl"), 3)
    assert res["status"] == "INVALID"


def test_score_missed_green_makes_pack_invalid(example, tmp_path):
    d, _ = example
    key = json.load(open(d / "key" / "key.json"))
    _write_votes(tmp_path / "v.jsonl", key, 3,
                 lambda c, s, p: _truth(c, s, p) and not (c["name"] == "LINE" and s in ("s1", "s2")))
    res = S.score(str(d / "pack"), str(d / "key" / "key.json"), str(tmp_path / "v.jsonl"), 3)
    assert res["status"] == "INVALID"


def test_score_missing_gate_answer_is_incomplete(example, tmp_path):
    d, _ = example
    key = json.load(open(d / "key" / "key.json"))
    _write_votes(tmp_path / "v.jsonl", key, 3, _truth)
    lines = open(tmp_path / "v.jsonl").read().splitlines()
    gid = [c["id"] for c in key["cards"] if c["name"] == "LINE"][0]
    lines = [l for l in lines if not (gid in l and '"s1"' in l and '"pass": 3' in l)]
    (tmp_path / "v.jsonl").write_text("\n".join(lines) + "\n")
    res = S.score(str(d / "pack"), str(d / "key" / "key.json"), str(tmp_path / "v.jsonl"), 3)
    assert res["status"] == "INCOMPLETE"


def test_score_refuses_foreign_key(example, tmp_path):
    d, _ = example
    key = json.load(open(d / "key" / "key.json"))
    key["pack_sha256"] = "0" * 64
    (tmp_path / "k.json").write_text(json.dumps(key))
    _write_votes(tmp_path / "v.jsonl", key, 1, _truth)
    with pytest.raises(ValueError, match="another pack"):
        S.score(str(d / "pack"), str(tmp_path / "k.json"), str(tmp_path / "v.jsonl"), 1)


def test_bars():
    assert [S.hit_bar(k) for k in (1, 2, 3, 5)] == [1, 2, 3, 4]
    assert [S.quiet_max(k) for k in (1, 2, 3, 5)] == [0, 0, 1, 2]


# ------------------------------------------------------------------ command line

def test_cli_judge_and_score_run_end_to_end(example, tmp_path):
    from blindline import cli
    d, _ = example
    jr = str(tmp_path / "votes.jsonl")
    rc = cli.main(["judge", str(d / "pack"), "--backend", "command", "--cmd", toy_cmd(), "--k", "1",
                   "--journal", jr, "--workers", "4"])
    assert rc == 0 and len(S.votes(jr)) == 24
    rc = cli.main(["score", str(d / "pack"), "--key", str(d / "key" / "key.json"), "--journal", jr, "--k", "1",
                   "--out", str(tmp_path / "out")])
    assert (tmp_path / "out" / "report.md").exists()


def test_cli_grid_prints_cards(tmp_path, capsys):
    from blindline import cli
    np.save(tmp_path / "m.npy", np.zeros((2000, 6000), np.float32))
    assert cli.main(["grid", str(tmp_path / "m.npy"), "--id", "m"]) == 0
    assert len(json.loads(capsys.readouterr().out)) >= 1


def test_command_backend_with_relative_pack_path(example, tmp_path, monkeypatch):
    d, _ = example
    monkeypatch.chdir(d)
    jr = str(tmp_path / "v.jsonl")
    st = J.run("pack", jr, J.make_backend("command", None, toy_cmd()), k=1, workers=2, log=lambda *a: None)
    assert st["failed"] == 0 and st["missing"] == 0


def test_readme_demo_block_runs_as_written(tmp_path):
    """Run the README's "Try it without a key" block literally, from a folder that holds only examples/."""
    import re
    from pathlib import Path
    import shutil
    import subprocess
    root = Path(__file__).resolve().parent.parent
    exe = shutil.which("blindline")
    if exe is None:
        pytest.skip("blindline is not installed")
    readme = (root / "README.md").read_text()
    block = re.search(r"## Try it without a key\s+```sh\n(.*?)```", readme, re.S).group(1)
    shutil.copytree(root / "examples", tmp_path / "examples")
    env = dict(os.environ, PATH=os.path.dirname(exe) + os.pathsep + os.environ.get("PATH", ""))
    p = subprocess.run(["bash", "-euo", "pipefail", "-c", block.replace("python ", sys.executable + " ")],
                       cwd=tmp_path, env=env, capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    report = json.loads((tmp_path / "demo" / "report" / "report.json").read_text())
    assert report["status"] == "VALID" and report["missing"] == 0
