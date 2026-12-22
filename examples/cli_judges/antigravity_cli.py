#!/usr/bin/env python3
"""Judge one card with the Antigravity CLI (Gemini models). This CLI cannot attach an image to a message, so the card is
copied alone into an empty folder as ``card.png``, and one fixed line before the prompt tells the model to open it. The
answer counts only if the model's single tool call was reading that file; any other tool call voids it.

  blindline judge PACK --backend command --k 3 --journal votes.jsonl \\
      --cmd "python $PWD/examples/cli_judges/antigravity_cli.py --model gemini-4-neon-medium {image} {prompt_file}"
"""
import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile

LEAD = ("The image for this task is the file card.png in the current folder. Open that file with your file reader, "
        "and read no other file. Then follow these instructions, ignoring their words about an attached image "
        "and about tools:\n\n")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--model", required=True)
    a.add_argument("--agy", default=os.environ.get("ANTIGRAVITY_BIN", "antigravity"),
                   help="the CLI command; may be a launcher prefix, for example 'env HOME=/other antigravity'")
    a.add_argument("image")
    a.add_argument("prompt_file")
    o = a.parse_args()
    prompt = LEAD + open(o.prompt_file).read().strip()
    with tempfile.TemporaryDirectory(prefix="bl-agy-") as d:
        shutil.copyfile(o.image, os.path.join(d, "card.png"))
        cmd = shlex.split(o.agy) + ["--model", o.model, "--output-format", "stream-json", "--print-timeout", "540s",
               "--disable-slash-commands", f"-p={prompt}"]
        p = subprocess.run(cmd, cwd=d, capture_output=True, text=True, timeout=600, stdin=subprocess.DEVNULL)
        result, calls, used = None, [], None
        for line in p.stdout.splitlines():
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            su = ev.get("step_update") or {}
            if su.get("step_type") == "tool" and su.get("state") == "DONE":
                calls.append((su.get("tool_name"), (su.get("tool_info") or {}).get("parameters", {}).get("Path", "")))
            if ev.get("event") == "init":
                used = (ev.get("init") or {}).get("model")
            if ev.get("event") == "result":
                result = ev.get("result") or {}
        if p.returncode != 0 or not result or result.get("status") != "SUCCESS":
            sys.stderr.write((p.stderr or "")[-1500:] + json.dumps(result or {})[-800:])
            return 1
        ok = len(calls) == 1 and calls[0][0] in ("read_file", "view_file") and \
            os.path.basename(calls[0][1]) == "card.png"
        if not ok:
            sys.stderr.write(f"tool calls {calls}: answer discarded (must be exactly one read of card.png)\n")
            return 1
        print(result.get("response", ""))
        print(json.dumps({"model_used": [used]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
