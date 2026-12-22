"""Send each card of a pack to a vision model, one fresh call per card, state and pass.

Backends (the key is read from the environment, never from a file or the command line):

- ``openai``    OPENAI_API_KEY, the Responses API
- ``anthropic`` ANTHROPIC_API_KEY, the Messages API
- ``gemini``    GEMINI_API_KEY (or GOOGLE_API_KEY), generateContent
- ``command``   any program: a template with ``{image}`` (the card's path), ``{prompt_file}`` and ``{prompt}``; its
                standard output must be the JSON answer and nothing else (see ``parse_answer``). Use it for a local
                model or an agent CLI.

Every answer goes to a journal (JSON lines), with the whole raw reply. A rerun skips the jobs that already have an
answer, so a stopped run can be filled. A journal belongs to one pack and one judge: a run refuses a journal with another's votes. The judge gets the card's pixels and the fixed prompt only: no name, no role, no map.
"""
from __future__ import annotations

import base64
import concurrent.futures as cf
import hashlib
import json
import os
import random
import re
import shlex
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request

from .pack import PROMPT, verify

SCHEMA = {"type": "object", "additionalProperties": False,
          "properties": {"line": {"type": "boolean"}, "confidence": {"type": "number"}, "note": {"type": "string"}},
          "required": ["line", "confidence", "note"]}
TIMEOUT = 600


class Stop(Exception):
    """A failure that should stop the run: a login or quota error. ``raw`` is the whole output of the call."""

    def __init__(self, message: str, raw: str = ""):
        super().__init__(message)
        self.raw = raw or message


STOP_RE = re.compile(r"\b(401|403|unauthori[sz]ed|invalid api key|permission denied|quota|usage limit|rate limit|429)\b",
                     re.I)


FENCE_RE = re.compile(r"^(`{3,})(?:json)?[ \t]*\n(.*?)\n?\1`*[ \t]*(?:\n|$)", re.S)


def parse_answer(text: str):
    """The answer when the reply is one JSON object with a boolean ``line`` and nothing else; None otherwise.

    A code fence around the object is allowed. After it, only JSON objects without ``line`` may follow (an adapter's
    note on the model it used). Any other text voids the reply: a refusal may quote an example answer.
    """
    if not isinstance(text, str):
        return None
    text = FENCE_RE.sub(lambda m: m.group(2) + "\n", text.strip(), count=1)
    dec, objs, i = json.JSONDecoder(), [], 0
    while i < len(text):
        if text[i].isspace():
            i += 1
            continue
        try:
            obj, i = dec.raw_decode(text, i)
        except ValueError:
            return None
        objs.append(obj)
    if not objs or not all(isinstance(o, dict) for o in objs) or any("line" in o for o in objs[1:]):
        return None
    return objs[0] if isinstance(objs[0].get("line"), bool) else None


def _post(url: str, body: dict, headers: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"content-type": "application/json",
                                                                              **headers})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        msg = e.read().decode(errors="replace")[:500]
        if e.code in (401, 403, 429):
            raise Stop(f"HTTP {e.code}: {msg}")
        raise RuntimeError(f"HTTP {e.code}: {msg}")


def _need(var: str, *alts: str) -> str:
    for v in (var,) + alts:
        if os.environ.get(v):
            return os.environ[v]
    raise Stop(f"set {var} in the environment")


class Backend:
    name = "base"

    def __init__(self, model: str | None = None, cmd: str | None = None):
        self.model, self.cmd = model, cmd

    def ask(self, png_path: str, prompt: str) -> tuple:
        """Returns (answer dict or None, raw text)."""
        raise NotImplementedError


class OpenAI(Backend):
    name = "openai"

    def request(self, b64: str, prompt: str) -> dict:
        return {"model": self.model, "input": [{"role": "user", "content": [
            {"type": "input_text", "text": prompt},
            {"type": "input_image", "image_url": f"data:image/png;base64,{b64}"}]}],
            "text": {"format": {"type": "json_schema", "name": "answer", "schema": SCHEMA, "strict": True}}}

    def ask(self, png_path, prompt):
        key = _need("OPENAI_API_KEY")
        b64 = base64.b64encode(open(png_path, "rb").read()).decode()
        r = _post(os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1") + "/responses",
                  self.request(b64, prompt), {"authorization": f"Bearer {key}"})
        text = r.get("output_text") or "".join(c.get("text", "") for o in r.get("output", []) if isinstance(o, dict)
                                               for c in o.get("content", []) or [] if isinstance(c, dict))
        return parse_answer(text), text


class Anthropic(Backend):
    name = "anthropic"

    def request(self, b64: str, prompt: str) -> dict:
        return {"model": self.model, "max_tokens": 400, "messages": [{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": b64}},
            {"type": "text", "text": prompt}]}]}

    def ask(self, png_path, prompt):
        key = _need("ANTHROPIC_API_KEY")
        b64 = base64.b64encode(open(png_path, "rb").read()).decode()
        r = _post(os.environ.get("ANTHROPIC_BASE_URL", "https://api.anthropic.com") + "/v1/messages",
                  self.request(b64, prompt), {"x-api-key": key, "anthropic-version": "2023-06-01"})
        text = "".join(c.get("text", "") for c in r.get("content", []) if isinstance(c, dict))
        return parse_answer(text), text


class Gemini(Backend):
    name = "gemini"

    def request(self, b64: str, prompt: str) -> dict:
        return {"contents": [{"role": "user", "parts": [{"inline_data": {"mime_type": "image/png", "data": b64}},
                                                        {"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json"}}

    def ask(self, png_path, prompt):
        key = _need("GEMINI_API_KEY", "GOOGLE_API_KEY")
        b64 = base64.b64encode(open(png_path, "rb").read()).decode()
        base = os.environ.get("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta")
        r = _post(f"{base}/models/{self.model}:generateContent", self.request(b64, prompt), {"x-goog-api-key": key})
        text = "".join(p.get("text", "") for c in r.get("candidates", []) for p in c.get("content", {}).get("parts", [])
                       if isinstance(p, dict))
        return parse_answer(text), text


class Command(Backend):
    name = "command"

    def ask(self, png_path, prompt):
        with tempfile.TemporaryDirectory(prefix="blindline-") as d:
            pf = os.path.join(d, "prompt.txt")
            with open(pf, "w") as f:
                f.write(prompt)
            img = os.path.abspath(png_path)
            argv = [a.format(image=img, prompt_file=pf, prompt=prompt) for a in shlex.split(self.cmd)]
            try:
                p = subprocess.run(argv, capture_output=True, text=True, timeout=TIMEOUT, stdin=subprocess.DEVNULL,
                                   cwd=d)
            except subprocess.TimeoutExpired:
                return None, "timeout"
            text = p.stdout
            if p.returncode != 0:
                tail = (p.stderr or "")[-400:] + (p.stdout or "")[-400:]
                if STOP_RE.search(tail):
                    raise Stop(f"exit {p.returncode}: {tail.strip()[-300:]}", f"{p.stderr or ''}{p.stdout or ''}")
                return None, f"exit {p.returncode}: {p.stderr or ''}{p.stdout or ''}"
            return parse_answer(text), text


BACKENDS = {"openai": OpenAI, "anthropic": Anthropic, "gemini": Gemini, "command": Command}


def make_backend(name: str, model: str | None, cmd: str | None) -> Backend:
    if name not in BACKENDS:
        raise ValueError(f"unknown backend {name}; use one of {sorted(BACKENDS)}")
    if name == "command" and not cmd:
        raise ValueError("the command backend needs --cmd")
    if name != "command" and not model:
        raise ValueError(f"the {name} backend needs --model")
    return BACKENDS[name](model=model, cmd=cmd)


def judge_id(backend: Backend) -> str:
    """A short hash of the backend, model and command: votes of two judges must never share a journal."""
    return hashlib.sha256(json.dumps([backend.name, backend.model, backend.cmd]).encode()).hexdigest()[:12]


def check_journal(journal: str, pack_sha256: str, judge: str | None = None, label: str = "") -> None:
    """Refuse a journal with votes of another pack, of more than one judge, or under more than one label.

    One command can run under two accounts. blindline cannot see the account, so give each account its own ``--label``.

    A line without ``judge`` was written before the field existed, and its backend and model stand in for it. Such a
    journal can still be scored, but not resumed: nothing in it shows which command gave the votes.
    """
    judges = {(judge, label)} if judge else set()
    if os.path.exists(journal):
        for line in open(journal):
            if not line.strip():
                continue
            j = json.loads(line)
            if j.get("pack_sha256", pack_sha256) != pack_sha256:
                raise ValueError(f"{journal} holds votes of another pack; use a new journal")
            judges.add((j.get("judge") or ("untagged", j.get("backend"), j.get("model")), j.get("label") or ""))
    if len(judges) > 1:
        raise ValueError(f"{journal} holds votes of another judge (backend, model, command or label), "
                         "or of an unknown one; use a new journal")


def answered(journal: str) -> set:
    done = set()
    if os.path.exists(journal):
        for line in open(journal):
            line = line.strip()
            if not line:
                continue
            j = json.loads(line)
            if isinstance(j.get("answer"), dict) and isinstance(j["answer"].get("line"), bool):
                done.add((j["state"], j["card"], int(j["pass"])))
    return done


def jobs_of(meta: dict, k: int, seed: int = 0) -> list:
    ids = sorted({rel.split("/")[1][:-4] for rel in meta["files"]})
    jobs = [(s, cid, p) for p in range(1, k + 1) for s in meta["states"] for cid in ids]
    random.Random(seed).shuffle(jobs)
    return jobs


def run(pack_dir: str, journal: str, backend: Backend, k: int, workers: int = 4, label: str = "",
        limit: int | None = None, log=print) -> dict:
    meta = verify(pack_dir)
    prompt = open(PROMPT).read().strip()
    jobs = jobs_of(meta, k, seed=int(meta["pack_sha256"][:8], 16))
    judge = judge_id(backend)
    check_journal(journal, meta["pack_sha256"], judge, label)
    done = answered(journal)
    todo = [j for j in jobs if j not in done]
    if limit is not None:
        todo = todo[:limit]
    log(f"blindline judge: {len(jobs)} jobs, {len(jobs) - len([j for j in jobs if j not in done])} answered, "
        f"{len(todo)} to run on {backend.name}")
    lock, stop = threading.Lock(), threading.Event()
    stats = {"ok": 0, "failed": 0, "stopped": None}

    def write(rec):
        with lock, open(journal, "a") as f:
            f.write(json.dumps(rec) + "\n")

    def one(job):
        if stop.is_set():
            return
        s, cid, p = job
        png = os.path.join(pack_dir, s, f"{cid}.png")
        for attempt in (1, 2):
            t0, stopped = time.time(), False
            try:
                ans, raw = backend.ask(png, prompt)
                err = None if ans is not None else "no answer with a boolean 'line'"
            except Stop as e:
                stats["stopped"] = str(e)
                stop.set()
                ans, raw, err, stopped = None, e.raw, f"Stop: {e}", True
            except Exception as e:  # network or parse failure: logged, retried once
                ans, raw, err = None, "", f"{type(e).__name__}: {e}"
            write({"state": s, "card": cid, "pass": p, "attempt": attempt, "answer": ans, "error": err,
                   "backend": backend.name, "model": backend.model, "label": label,
                   "pack_sha256": meta["pack_sha256"], "judge": judge,
                   "seconds": round(time.time() - t0, 1), "raw": raw or ""})
            if stopped:
                return
            if ans is not None:
                with lock:
                    stats["ok"] += 1
                return
        with lock:
            stats["failed"] += 1

    with cf.ThreadPoolExecutor(max(1, workers)) as ex:
        list(ex.map(one, todo))
    left = len([j for j in jobs if j not in answered(journal)])
    stats.update(missing=left, total=len(jobs))
    return stats
