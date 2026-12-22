#!/usr/bin/env python3
"""Judge one card with the Codex CLI (``codex exec``), the image attached to the message. The tools the CLI has a
switch for are off. Use it through blindline's command backend:

  blindline judge PACK --backend command --k 3 --journal votes.jsonl \\
      --cmd "python $PWD/examples/cli_judges/codex_cli.py --model gpt-6.3-astra --effort high {image} {prompt_file}"

The CLI uses its own login. Each card is one fresh session in an empty folder, with no user config and nothing saved.
A reply counts only when the session holds messages and reasoning and nothing else: a tool call voids it. The script
prints every message of the session, also when it fails, then one line with the model and effort it asked for, the model the CLI
reports (null when it reports none) and the token counts.
"""
import argparse
import json
import os
import shlex
import signal
import subprocess
import sys
import tempfile

SCHEMA = {"type": "object", "additionalProperties": False,
          "properties": {"line": {"type": "boolean"}, "confidence": {"type": "number"}, "note": {"type": "string"}},
          "required": ["line", "confidence", "note"]}
OFF = ["shell_tool", "unified_exec", "view_image", "apps", "plugins", "browser_use", "browser_use_external",
       "in_app_browser", "computer_use", "image_generation", "multi_agent", "goals", "tool_suggest", "sleep_tool",
       "memories"]
ALLOWED_ITEMS = {"agent_message", "reasoning"}
TIMEOUT = 540  # below blindline's own limit, so that a stuck session is killed here and not left behind
MAX_TIMEOUT = 570


def command(codex, model, effort, image, prompt, folder, schema):
    cmd = shlex.split(codex) + [
        "exec", "-m", model, "-c", f'model_reasoning_effort="{effort}"', "-c", 'approval_policy="never"',
        "-c", 'web_search="disabled"', "-C", folder, "--skip-git-repo-check", "--ephemeral", "--ignore-user-config",
        "--ignore-rules", "-s", "read-only", "--output-schema", schema, "--json", "--color", "never", "-i", image]
    for f in OFF:
        cmd += ["--disable", f]
    return cmd + ["--", prompt]


def read_events(stdout):
    """(messages, other item types, errors, model or None, usage) of the events of one ``codex exec --json`` run."""
    messages, other, errors, model, usage = [], [], [], None, None
    for line in stdout.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            if line.strip():
                errors.append(line)  # half an event of a stopped session: kept for the record
            continue
        if not isinstance(ev, dict):
            continue
        kind, item = str(ev.get("type")), ev.get("item") or {}
        model, usage = ev.get("model") or model, ev.get("usage") or usage
        if kind in ("error", "turn.failed"):
            errors.append(json.dumps(ev))
        elif kind.startswith("item."):
            if item.get("type") not in ALLOWED_ITEMS:
                other.append(str(item.get("type")))
            elif item.get("type") == "agent_message" and kind == "item.completed":
                messages.append(item.get("text", ""))
    return messages, other, errors, model, usage


def readable(text):
    """(text with every broken byte replaced, whether there was one). A broken byte can hide the type of an event."""
    fixed = text.encode("utf-8", "surrogateescape").decode("utf-8", "replace")
    return fixed, fixed != text


def run(cmd, timeout):
    """(exit code or None on a timeout, stdout, stderr). The whole process group dies with the call."""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True,
                         encoding="utf-8", errors="surrogateescape", start_new_session=True)
    try:
        out, err = p.communicate(timeout=timeout)
        return p.returncode, out, err
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        out, err = p.communicate()
        return None, out, err
    except BaseException:
        os.killpg(p.pid, signal.SIGKILL)
        raise


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--model", required=True)
    a.add_argument("--effort", default="high")
    a.add_argument("--codex", default="codex",
                   help="the CLI command; may be a launcher prefix, for example 'env CODEX_HOME=/other codex'")
    a.add_argument("--timeout", type=float, default=TIMEOUT, help=f"seconds for one card, at most {MAX_TIMEOUT}")
    a.add_argument("image")
    a.add_argument("prompt_file")
    o = a.parse_args()
    if not 0 < o.timeout <= MAX_TIMEOUT:      # blindline gives up at 600 s and would leave the session running
        a.error(f"--timeout must be above 0 and at most {MAX_TIMEOUT}")
    prompt = open(o.prompt_file).read().strip()
    with tempfile.TemporaryDirectory(prefix="blindline-codex-") as d:
        folder, schema = os.path.join(d, "empty"), os.path.join(d, "schema.json")
        os.mkdir(folder)
        with open(schema, "w") as f:
            json.dump(SCHEMA, f)
        code, out, err = run(command(o.codex, o.model, o.effort, os.path.abspath(o.image), prompt, folder, schema),
                             o.timeout)
    clean, broken = readable(out)
    messages, other, errors, model, usage = read_events(clean)
    sys.stdout.reconfigure(errors="backslashreplace")   # a letter that the locale lacks must not lose the answer
    print("\n".join(messages))
    if other or broken or code != 0 or not messages:
        sys.stderr.write("\n".join([readable(err)[0]] + errors) + "\n")
        if broken:
            sys.stderr.write("the session holds bytes that are not text, so an event may be hidden; answer discarded\n" + clean + "\n")
        if other:
            sys.stderr.write(f"the session holds more than messages: {sorted(set(other))}; answer discarded\n")
        elif code is None:
            sys.stderr.write(f"no end of the session in {o.timeout} s; answer discarded\n")
        return 1
    print(json.dumps({"model_asked": o.model, "effort_asked": o.effort, "model_reported": model, "usage": usage}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
