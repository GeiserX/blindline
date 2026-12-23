#!/usr/bin/env python3
"""Break the code on purpose, one rule at a time, and check that the test suite fails each time.

  python tests/run_mutants.py

Each mutant replaces one exact piece of source text in a temporary copy of the repo. A mutant whose text is not found
counts as an error (so a refactor cannot silently turn a mutant into a no-op). Exit code 0 only if every mutant is
caught.
"""
import concurrent.futures as cf
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MUTANTS = [
    ("green bar off", "blindline/score.py", 'r["hits"] >= 3 for r in rows if r["role"] == "green"',
     'r["hits"] >= 0 for r in rows if r["role"] == "green"'),
    ("quiet ignores stray yes", "blindline/score.py", 'quiet = hits == 0 and sum(counts) <= qm', 'quiet = hits == 0'),
    ("red gate off", "blindline/score.py", 'red_ok = all(r["quiet"]', 'red_ok = True or all(r["quiet"]'),
    ("target needs one state", "blindline/score.py", 'elif r["hits"] >= 2:', 'elif r["hits"] >= 1:'),
    ("missing answers ignored", "blindline/score.py", "if missing_gate:", "if False:"),
    ("hit bar lowered", "blindline/score.py", "math.ceil(0.8 * k)", "math.ceil(0.6 * k)"),
    ("foreign key accepted", "blindline/score.py", 'if key["pack_sha256"] != meta["pack_sha256"]:', "if False:"),
    ("verify skips hashes", "blindline/pack.py", "if sha256_file(p) != h:", "if False:"),
    ("verify allows extra files", "blindline/pack.py", "if extra:", "if False:"),
    ("key may sit in pack", "blindline/pack.py", "if key_dir == pack_dir or key_dir.startswith(pack_dir + os.sep):",
     "if False:"),
    ("no gate check in spec", "blindline/pack.py", "raise ValueError(\"spec: a pack needs at least one gate green",
     "print(\"spec: a pack needs at least one gate green"),
    ("min_share ignored", "blindline/pack.py", 'float(c.get("min_share", C.KEEP_MIN))', "C.KEEP_MIN"),
    ("min_share for every card", "blindline/pack.py", 'float(c.get("min_share", C.KEEP_MIN))', "0.2"),
    ("void gate card kept", "blindline/pack.py", "raise C.Void(f\"gate card", "print(f\"gate card"),
    ("card name in file name", "blindline/pack.py", "cid = secrets.token_hex(6)\n        while", "cid = c[\"name\"]\n        while"),
    ("no rank match", "blindline/cards.py", "out[valid] = t[np.minimum(", "out[valid] = img[valid] + 0 * t[np.minimum("),
    ("block shuffle no-op", "blindline/cards.py", "out[y:y + block, x:x + block] = src[k]", "pass"),
    ("phase keeps phases", "blindline/cards.py", "ph = np.angle(np.fft.fft2(rng.standard_normal(img.shape)))",
     "ph = np.angle(np.fft.fft2(np.where(valid, img, 0.0)))"),
    ("no-data shown", "blindline/cards.py", "valid = d >= 0.5", "valid = d >= -1"),
    ("png compressed", "blindline/cards.py", "zlib.compress(raw, 0)", "zlib.compress(raw, 9)"),
    ("range check off", "blindline/mapio.py", "if v.size and (v.min() < -1e-3", "if False and (v.min() < -1e-3"),
    ("region ignored", "blindline/mapio.py", "origin = (r[0], r[2])", "origin = (0, 0)"),
    ("tifxyz ignored", "blindline/mapio.py", "ok = ok & tifxyz_valid(tifxyz, v.shape)", "ok = ok"),
    ("login error not a stop", "blindline/judge.py", "if STOP_RE.search(tail):", "if False:"),
    ("no answer counted as no", "blindline/judge.py", 'return objs[0] if isinstance(objs[0].get("line"), bool) else None',
     "return objs[0]"),
    ("text around the answer allowed", "blindline/judge.py", "        except ValueError:\n            return None\n        objs",
     "        except ValueError:\n            i += 1\n            continue\n        objs"),
    ("second answer allowed", "blindline/judge.py", ' or any("line" in o for o in objs[1:])', ""),
    ("journal of another judge accepted", "blindline/judge.py", 'judges.add((j.get("judge") or ("untagged", j.get("backend"), j.get("model")), j.get("label") or ""))', "pass"),
    ("untagged votes not checked", "blindline/judge.py", 'judges.add((j.get("judge") or ("untagged", j.get("backend"), j.get("model")), j.get("label") or ""))',
     'judges.update({(j["judge"], j.get("label") or "")} if j.get("judge") else ())'),
    ("long code fence refused", "blindline/judge.py", '"^(`{3,})', '"^(`{3})'),
    ("recount ignores missing answers", "evidence/recount.py", '"INCOMPLETE" if missing else ', ""),
    ("recount mixes judges", "evidence/recount.py", "if len(judges) > 1:", "if False:"),
    ("recount takes another pack", "evidence/recount.py", 'if j.get("pack_sha256", key["pack_sha256"]) != key["pack_sha256"]:', "if False:"),
    ("recount always succeeds", "evidence/recount.py", 'return 0 if status == "VALID" else 1', "return 0"),
    ("votes of another pack accepted", "blindline/judge.py", 'if j.get("pack_sha256", pack_sha256) != pack_sha256:', "if False:"),
    ("run skips the journal check", "blindline/judge.py", '    check_journal(journal, meta["pack_sha256"], judge, label)\n', ""),
    ("score skips the journal check", "blindline/score.py", '    check_journal(journal, meta["pack_sha256"])\n', ""),
    ("rerun repeats answered jobs", "blindline/judge.py", "todo = [j for j in jobs if j not in done]", "todo = list(jobs)"),
    ("cli judge branch dead", "blindline/cli.py", 'elif o.command == "judge":', 'elif o.command == "judge-x":'),
    ("relative card path", "blindline/judge.py", "img = os.path.abspath(png_path)", "img = png_path"),
    ("raw reply cut", "blindline/judge.py", '"raw": raw or ""', '"raw": (raw or "")[-300:]'),
    ("failed reply cut", "blindline/judge.py", "{p.returncode}: {p.stderr or ''}{p.stdout or ''}",
     "{p.returncode}: {tail.strip()[-300:]}"),
    ("codex tool call allowed", "examples/cli_judges/codex_cli.py", "    if other or broken or code != 0", "    if broken or code != 0"),
    ("codex unknown item allowed", "examples/cli_judges/codex_cli.py", 'if item.get("type") not in ALLOWED_ITEMS:',
     'if item.get("type") == "command_execution":'),
    ("codex keeps the last message only", "examples/cli_judges/codex_cli.py", 'print("\\n".join(messages))', "print(messages[-1])"),
    ("codex tools stay on", "examples/cli_judges/codex_cli.py", 'cmd += ["--disable", f]', "pass"),
    ("codex failure ignored", "examples/cli_judges/codex_cli.py", "code != 0 or not messages:", "not messages:"),
    ("codex limit message dropped", "examples/cli_judges/codex_cli.py", "errors.append(json.dumps(ev))", "pass"),
    ("codex broken character crashes", "examples/cli_judges/codex_cli.py", 'errors="surrogateescape", ', ""),
    ("codex reads by the locale", "examples/cli_judges/codex_cli.py", 'encoding="utf-8", errors', "errors"),
    ("codex broken event not kept", "examples/cli_judges/codex_cli.py", 'answer discarded\\n" + clean + "\\n")', 'answer discarded\\n")'),
    ("codex broken byte hides an event", "examples/cli_judges/codex_cli.py", "if other or broken or code", "if other or code"),
    ("codex timeout past the outer one", "examples/cli_judges/codex_cli.py", "if not 0 < o.timeout <= MAX_TIMEOUT:", "if False:"),
    ("codex warning allowed", "examples/cli_judges/codex_cli.py", '{"agent_message", "reasoning"}', '{"agent_message", "reasoning", "error"}'),
    ("codex timeout leaves children", "examples/cli_judges/codex_cli.py", "        os.killpg(p.pid, signal.SIGKILL)\n        out, err",
     "        p.kill()\n        out, err"),
    ("journal label ignored", "blindline/judge.py", 'judges.add((j.get("judge") or ("untagged", j.get("backend"), j.get("model")), j.get("label") or ""))',
     'judges.add((j.get("judge") or ("untagged", j.get("backend"), j.get("model")), label))'),
    ("recount label ignored", "evidence/recount.py", ', j.get("label") or ""))', ', ""))'),
    ("recount skips target gaps", "evidence/recount.py", "missing += 4 * k - n", 'missing += 4 * k - n if c["gate"] else 0'),
    ("score accepts target gaps", "blindline/cli.py", ' and not res["missing"] else 4', " else 4"),
    ("codex half event dropped", "examples/cli_judges/codex_cli.py", "errors.append(line)", "pass"),
    ("stopped call not recorded", "blindline/judge.py", "ans, raw, err, stopped = None, e.raw, f\"Stop: {e}\", True", "return"),
    ("stopped reply cut", "blindline/judge.py", "self.raw = raw or message", "self.raw = message"),
    ("codex card not attached", "examples/cli_judges/codex_cli.py", '"never", "-i", image]', '"never", "-i", "x"]'),
    ("missing key not a stop", "blindline/judge.py", 'raise Stop(f"set {var} in the environment")',
     'return "none"'),
    ("map voxel size ignored", "blindline/pack.py", '.get("pixel_um", um)), mm))', '.get("no_such_key", um)), mm))'),
    ("scan hides unjudged windows", "blindline/scan.py", """ranked windows were not judged.</b>""", """ranked windows were ranked.</b>"""),
    ("scan counts unjudged as covered", "blindline/scan.py", '        else:\n            r["status"], r["card"] = "not judged", None', '        else:\n            r["status"], r["card"] = "covered", None'),
    ("scan page reads an invalid pack", "blindline/scan.py", 'if res["status"] == "VALID":', "if True:"),
    ("scan covers the other face", "blindline/scan.py", 'if c["map"] == r["face"] and c["yx"][0] <= cy', 'if c["yx"][0] <= cy'),
    ("scan covers a whole card", "blindline/scan.py", 'c["yx"][1] + ww / 4 <= cx < c["yx"][1] + ww * 3 / 4', 'c["yx"][1] <= cx < c["yx"][1] + ww'),
    ("scan needs no known line", "blindline/scan.py", "    if not greens:", "    if False:"),
    ("scan takes known targets", "blindline/scan.py", 'if any(c.get("role") == "target" for c in ctl):', "if False:"),
    ("scan without shuffled controls", "blindline/scan.py", 'for t in ("phase", "block")]', "for t in ()]"),
    ("scan reads the map twice", "blindline/scan.py", "P.build(spec, pack, key, loaded=maps)", "P.build(spec, pack, key)"),
    ("scan counts an unanswered card", "blindline/scan.py", ' if sum(rows[c["name"]]["answers"]) == 4 * res["k"]}', "}"),
    ("0211 incomplete first part called a miss", "evidence/pherc0211/score.py", 'if part == "pilot" and any(', 'if False and any('),
    ("codex answer lost to the locale", "examples/cli_judges/codex_cli.py", '    sys.stdout.reconfigure(errors="backslashreplace")', "    pass"),
    ("scan ignores a map changed in place", "blindline/scan.py", "        h.update(np.ascontiguousarray(a).tobytes())", "        pass"),
    ("scan counts a dropped card as judged", "blindline/scan.py", '            if r["card"] in void:', "            if False:"),
    ("0211 one part is enough", "evidence/pherc0211/score.py", 'both parts.\\n\\nNO READING")\n            return 2', 'both parts.\\n\\nNO READING")\n            continue'),
    ("0211 missed first part ignored", "evidence/pherc0211/score.py", 'status == "VALID" and missed:', 'status == "VALID" and False:'),
    ("scan resumes on other inputs", "blindline/scan.py", 'if sc["inputs"] != inputs:', "if False:"),
    ("scan top not in the inputs", "blindline/scan.py", "known, um, top, bool(line_find)]", "known, um, bool(line_find)]"),
    ("scan ignores the other face", "blindline/scan.py", "            for f in FACES:\n                w =", "            for f in FACES[:1]:\n                w ="),
    ("scan ranker origin dropped", "blindline/scan.py", '(w["y0"] + w["y1"]) / 2 + m.origin[0]', '(w["y0"] + w["y1"]) / 2'),
    ("0211 detection bar lower", "evidence/pherc0211/score.py", "len(text) >= 9", "len(text) >= 8"),
    ("0211 detection ignores a surface", "evidence/pherc0211/score.py", "all(any(a.startswith(p) for a in text) for p in SURFACES)", "True"),
    ("0211 false-call bar higher", "evidence/pherc0211/score.py", "0.05 * blank", "0.08 * blank"),
    ("0211 undecided counts as quiet", "evidence/pherc0211/score.py", '"QUIET" if quiet else "UNDECIDED"', '"QUIET"'),
    ("0211 failed gate still read", "evidence/pherc0211/score.py", 'if ok else [(n, y, "NO READING") for n, y, _ in rows]', 'if True else []'),
    ("0211 red gate ignored", "evidence/pherc0211/score.py", 'if c["role"] == "green" else quiet)', 'if c["role"] == "green" else True)'),
    ("0211 missing answer read as no", "evidence/pherc0211/score.py", '"NO READING" if not full else ', ""),
    ("0211 votes of another pack taken", "evidence/pherc0211/score.py", 'if j["pack_sha256"] != key["pack_sha256"]:', "if False:"),
    ("scan window ignores a narrow face", "blindline/scan.py", ">= 20 else 10.0", ">= 0 else 10.0"),
    ("scan window from the first face only", "blindline/scan.py", "for a in (0, 1)) for m in maps)", "for a in (0, 1)) for m in list(maps)[:1])"),
    ("scan window from one side only", "blindline/scan.py", "for a in (0, 1)) for m in maps)", "for a in (0,)) for m in maps)"),
    ("scan line_find keeps its author's folder", "blindline/scan.py", 'r"^W = .*$"', 'r"^X = .*$"'),
    ("scan ranker gets no mask", "blindline/scan.py", '"--mask", mask, ', ""),
    ("scan line_find worst first", "blindline/scan.py", "for s, y, x in pts), reverse=True)", "for s, y, x in pts))"),
    ("scan rankers not in turn", "blindline/scan.py", '"ranker_place": i + 1', '"ranker_place": len(out) + 1'),
    ("scan asks the model in prepare-only", "blindline/scan.py", "    if prepare_only:", "    if False:"),
    ("scan exit code hides a failed pack", "blindline/cli.py", 'r["status"] == "PREPARED" or (r["status"] == "VALID"', 'r["status"] != "X" or (r["status"] == "VALID"'),
    ('flat draw 1: if share >= floor', 'evidence/flat/draw.py', 'if share >= floor', 'if share >= 0'),
    ('flat draw 2: <= NEAR_UM', 'evidence/flat/draw.py', '<= NEAR_UM', '<= 0'),
    ('flat draw 3: > MAX_SHARED), None)', 'evidence/flat/draw.py', '> MAX_SHARED), None)', '> 2), None)'),
    ('flat draw 4: if candidates(geo) != rows', 'evidence/flat/draw.py', 'if candidates(geo) != rows', 'if False'),
    ('flat draw 5: held[name] = p', 'evidence/flat/draw.py', 'held[name] = p', 'pass'),
    ('flat draw 6: taken[n] == turn', 'evidence/flat/draw.py', 'taken[n] == turn', 'True'),
    ('flat draw 7: random.Random(int(seed[:16],', 'evidence/flat/draw.py', 'random.Random(int(seed[:16], 16))', 'random.Random()'),
    ('flat score 8: MAX_UNSEEN = 0.05, 1', 'evidence/flat/score.py', 'MAX_UNSEEN = 0.05, 1', 'MAX_UNSEEN = 0.05, 2'),
    ('flat score 9: MAX_UNSEEN = 0.05, 1', 'evidence/flat/score.py', 'MAX_UNSEEN = 0.05, 1', 'MAX_UNSEEN = 0.06, 1'),
    ('flat score 10: TEXT_NEEDED = 2 ', 'evidence/flat/score.py', 'TEXT_NEEDED = 2 ', 'TEXT_NEEDED = 1 '),
    ('flat score 11: TEXT_NEEDED = 2 ', 'evidence/flat/score.py', 'TEXT_NEEDED = 2 ', 'TEXT_NEEDED = 3 '),
    ('flat score 12: return 0 if A and B else 1', 'evidence/flat/score.py', 'return 0 if A and B else 1', 'return 0 if A or B else 1'),
    ('flat score 13: if not ok or any', 'evidence/flat/score.py', 'if not ok or any', 'if any'),
    ('flat score 14: if UNSEEN not in counted', 'evidence/flat/score.py', 'if UNSEEN not in counted', 'if False'),
    ('flat score 15: if not bars:', 'evidence/flat/score.py', 'if not bars:', 'if False:'),
    ('flat score 16: "NO READING" if not full els', 'evidence/flat/score.py', '"NO READING" if not full else', '"QUIET" if not full else'),
    ('flat score 17: if len(labels) > 1', 'evidence/flat/score.py', 'if len(labels) > 1', 'if False'),
    ('flat score 18: != key["pack_sha256"]', 'evidence/flat/score.py', '!= key["pack_sha256"]', '== 1'),
    ('flat score 19: hits >= 2 else', 'evidence/flat/score.py', 'hits >= 2 else', 'hits >= 1 else'),
    ('flat score 20: < a / 2', 'evidence/flat/score.py', '< a / 2', '< a'),
    ('flat score 21: for s in counted for n', 'evidence/flat/score.py', 'for s in counted for n', 'for s in scrolls for n'),
    ('flat draw: only one window of an old surface held', 'evidence/flat/draw.py', 'else [[None, None]]):', 'else [[0, 0]]):'),
    ('flat score: cards counted as surfaces', 'evidence/flat/score.py', 'surf.setdefault((group[n]["scroll"], group[n]["surface"]), [])', 'surf.setdefault(n, [])'),
    ('flat maps: unread face allowed', 'evidence/flat/make_maps.py', 'and face != "other face":', 'and False:'),
    ('flat ink: denied chunk taken as empty', 'evidence/flat/ink.py', 'if r.status_code == 404', 'if r.status_code in (403, 404)'),
    ('0211 render: denied chunk taken as empty', 'evidence/pherc0211/render.py', 'if r.status_code==404', 'if r.status_code in(403,404)'),
    ('flat maps: map of another run kept', 'evidence/flat/make_maps.py', 'str(z["made"]) != want', 'False'),
    ('flat maps: map without a record kept', 'evidence/flat/make_maps.py', '"made" not in z or str(z["made"]) != want', '"made" in z and str(z["made"]) != want'),
    ('flat maps: winding of the wrong side', 'evidence/flat/make_maps.py', '(side["PHerc0211"][w] > .5) !=', 'False and (side["PHerc0211"][w] > .5) !='),
    ('flat key: wrong window not seen', 'evidence/flat/check_key.py', '!= files2[', '== 1 and files2['),
    ('flat specs: other margin', 'evidence/flat/make_specs.py', 'MARGIN = 128 ', 'MARGIN = 120 '),
    ('flat specs: text as blank', 'evidence/flat/make_specs.py', '"truth": "text" if kind == "text" else "blank"', '"truth": "blank"'),
]


def run_tests(dst):
    env = dict(os.environ, PYTHONPATH=dst)
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "tests"],
                          cwd=dst, env=env, capture_output=True, text=True)


def copy_repo(d):
    dst = os.path.join(d, "repo")
    shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.egg-info", ".pytest_cache"))
    return dst


def try_mutant(mutant):
    """None when the tests catch the mutant, otherwise what went wrong."""
    name, rel, old, new = mutant
    with tempfile.TemporaryDirectory(prefix="blindline-mut-") as d:
        dst = copy_repo(d)
        p = os.path.join(dst, rel)
        src = open(p).read()
        if src.count(old) != 1:
            return f"{name}: text found {src.count(old)} times"
        open(p, "w").write(src.replace(old, new))
        r = run_tests(dst)
    if r.returncode == 1 and " failed" in r.stdout:
        print(f"caught   {name}", flush=True)
        return None
    print(f"MISSED   {name}", flush=True)
    return f"{name}: tests still pass" if r.returncode == 0 else f"{name}: test run broke (exit {r.returncode})"


def main():
    # The unmutated suite must pass first. Without this, a missing pytest or numpy makes every mutant look caught.
    with tempfile.TemporaryDirectory(prefix="blindline-mut-") as d:
        r = run_tests(copy_repo(d))
        if r.returncode != 0:
            print("baseline test run failed, so no mutant can be judged:\n" + (r.stdout + r.stderr)[-1500:])
            return 2
    # Each mutant has its own copy of the repository, so a few can run side by side.
    with cf.ThreadPoolExecutor(4) as ex:
        failed = [r for r in ex.map(try_mutant, MUTANTS) if r is not None]
    print(f"{len(MUTANTS) - len(failed)} of {len(MUTANTS)} mutants caught")
    for f in failed:
        print("  -", f)
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
