#!/usr/bin/env python3
"""Judge one card with the Claude Code CLI (``claude``), the image attached to the message, with every tool off.
Use it through blindline's command backend:

  blindline judge PACK --backend command --k 3 --journal votes.jsonl \\
      --cmd "python $PWD/examples/cli_judges/claude_cli.py --model claude-opus-5-5 {image} {prompt_file}"

The CLI uses its own login (a subscription or ANTHROPIC_API_KEY). It prints the model's final text; blindline reads the
JSON answer from it.
"""
import argparse
import base64
import json
import shlex
import subprocess
import sys


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--model", required=True)
    a.add_argument("--claude", default="claude",
                   help="the CLI command; may be a launcher prefix, for example 'env CLAUDE_CONFIG_DIR=/other claude'")
    a.add_argument("image")
    a.add_argument("prompt_file")
    o = a.parse_args()
    msg = {"type": "user", "message": {"role": "user", "content": [
        {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                     "data": base64.b64encode(open(o.image, "rb").read()).decode()}},
        {"type": "text", "text": open(o.prompt_file).read().strip()}]}}
    cmd = shlex.split(o.claude) + ["-p", "--model", o.model, "--input-format", "stream-json", "--output-format", "stream-json",
           "--verbose", "--tools", "", "--strict-mcp-config", "--no-session-persistence", "--setting-sources", ""]
    p = subprocess.run(cmd, input=json.dumps(msg) + "\n", capture_output=True, text=True, timeout=600)
    result, tools = None, 0
    for line in p.stdout.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if ev.get("type") == "assistant":
            tools += sum(1 for c in ev.get("message", {}).get("content", []) if c.get("type") == "tool_use")
        if ev.get("type") == "result":
            result = ev
    if p.returncode != 0 or result is None or result.get("is_error"):
        sys.stderr.write((p.stderr or "")[-1500:] + json.dumps(result or {})[-800:])
        return 1
    if tools:
        sys.stderr.write(f"the model called {tools} tool(s); answer discarded\n")
        return 1
    print(result.get("result", ""))
    print(json.dumps({"model_used": sorted((result.get("modelUsage") or {}).keys())}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
