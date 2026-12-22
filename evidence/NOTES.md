# Dated notes on the evidence run

- **2026-12-22, before any counted vote.** The first launch of the validation votes did nothing. `blindline judge
  --cmd ...` exited 0 without a call, because the command-line parser stored the subcommand under the same name as the
  `--cmd` option. No answer was written and no vote was counted. Fixed in `blindline/cli.py` (the subcommand is now
  `command`), with two command-line tests and a mutant that kills the judge branch. Cards, packs, prompt, K and bars are
  unchanged.
- **Smoke, 2026-12-22.** Outside the results: on the smoke pack (`f422ad81…`), state `s0`, both backends answered
  `line: true` on `T306` and `line: false` on `K306`. The Claude CLI also reports a small helper model
  (`claude-haiku-5-5`) in its usage. The judge answer comes from `claude-opus-5-5`.
- **2026-12-22, second launch, before any model call.** All 160 attempts (80 per backend) failed inside the command
  backend: it runs each call in a temporary folder, and the card path was relative. No model was called and no answer
  was written. The journals of this launch are kept aside, not counted. Fixed in `blindline/judge.py` (the card path
  is made absolute), with a test on a relative pack path and a mutant. Cards, packs, prompt, K and bars are unchanged.
