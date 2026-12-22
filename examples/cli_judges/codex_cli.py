#!/usr/bin/env python3
"""Judge one card with the Codex CLI (``codex exec``), the image attached to the message. The tools the CLI has a
switch for are off. Use it through blindline's command backend:

  blindline judge PACK --backend command --k 3 --journal votes.jsonl \\
      --cmd "python $PWD/examples/cli_judges/codex_cli.py --model gpt-6.3-astra --effort high {image} {prompt_file}"

The CLI uses its own login. Each card is one fresh session in an empty folder, with no user config and nothing saved.
A reply counts only when the session holds messages and reasoning and nothing else: a tool call voids it. The script
prints every message of the session, then one line with the model and effort it asked for, the model the CLI
reports (null when it reports none) and the token counts.
"""
import argparse
import json
import os
import shlex
import subprocess
import sys
import tempfile

SCHEMA = {"type": "object", "additionalProperties": False,
          "properties": {"line": {"type": "boolean"}, "confidence": {"type": "number"}, "note": {"type": "string"}},
          "required": ["line", "confidence", "note"]}
OFF = ["shell_tool", "unified_exec", "view_image", "apps", "plugins", "browser_use", "browser_use_external",
       "in_app_browser", "computer_use", "image_generation", "multi_agent", "goals", "tool_suggest", "sleep_tool",
       "memories"]
# An "error" item is a warning of the CLI itself, not an action of the model.
QUIET_ITEMS = {"agent_message", "reasoning", "error"}
TIMEOUT = 540  # below blindline's own limit, so that a stuck session is killed here and not left behind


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
            continue
        if not isinstance(ev, dict):
            continue
        kind, item = str(ev.get("type")), ev.get("item") or {}
        model, usage = ev.get("model") or model, ev.get("usage") or usage
        if kind in ("error", "turn.failed"):
            errors.append(json.dumps(ev))
        elif kind.startswith("item."):
            if item.get("type") not in QUIET_ITEMS:
                other.append(str(item.get("type")))
            elif item.get("type") == "agent_message" and kind == "item.completed":
                messages.append(item.get("text", ""))
    return messages, other, errors, model, usage


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--model", required=True)
    a.add_argument("--effort", default="high")
    a.add_argument("--codex", default="codex",
                   help="the CLI command; may be a launcher prefix, for example 'env CODEX_HOME=/other codex'")
    a.add_argument("image")
    a.add_argument("prompt_file")
    o = a.parse_args()
    prompt = open(o.prompt_file).read().strip()
    with tempfile.TemporaryDirectory(prefix="blindline-codex-") as d:
        folder, schema = os.path.join(d, "empty"), os.path.join(d, "schema.json")
        os.mkdir(folder)
        with open(schema, "w") as f:
            json.dump(SCHEMA, f)
        try:
            p = subprocess.run(command(o.codex, o.model, o.effort, os.path.abspath(o.image), prompt, folder, schema),
                               capture_output=True, text=True, timeout=TIMEOUT, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            sys.stderr.write(f"no reply in {TIMEOUT} s\n")
            return 1
    messages, other, errors, model, usage = read_events(p.stdout)
    if other:
        sys.stderr.write("\n".join(messages) + "\n")
        sys.stderr.write(f"the session holds more than messages: {sorted(set(other))}; answer discarded\n")
        return 1
    if p.returncode != 0 or not messages:
        sys.stderr.write((p.stderr or "")[-1500:] + "\n".join(errors)[-800:])
        return 1
    print("\n".join(messages))
    print(json.dumps({"model_asked": o.model, "effort_asked": o.effort, "model_reported": model, "usage": usage}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
