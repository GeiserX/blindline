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
- **2026-12-22, what the hashes are.** Three kinds of hash appear, and `python evidence/check_hashes.py [PACKS_DIR]`
  recomputes and checks all of them:
  - The prompt and spec hashes in RULE.md are SHA-256 of the file bytes (`shasum -a 256`).
  - A **pack hash** (RULE.md, `pack_sha256` in pack.json and in the key) is the SHA-256 of the pack's file list as
    compact JSON with sorted keys. It is not the hash of the pack.json file, which also holds other fields. For the
    validation pack the file list gives `a22bf218…`, and the pack.json file gives `6b5959cd…`.
  - The **`spec_sha256` in a key** is the SHA-256 of the spec as compact JSON with sorted keys. For the validation
    spec it is `08344633…`, and the file bytes give `b4ca56bd…`. Both come from the same spec.
  The check fails when one byte of a spec is changed (tried on 2026-12-22).
- **2026-12-22, prompt history.** The prompt text was written in our earlier work by 2026-11-10, after we read earlier
  judges' notes on tiles of the known **306B** and **343** lines. Its development set was 343 and its test set was
  306B. The only later change (2026-12-12) replaced the one sentence that names a tool. Our records show w058 cards
  judged first from 2026-11-16, after the wording was fixed. So **no 306B or 343 card is held out for the prompt**,
  and **w058 is held out for both the prompt and the ink model**.
- **2026-12-22, harder negatives skipped.** We looked for bright, texture-heavy windows on the same face with no
  ink labels. The public labels we hold (PHerc1447 w058) cover only about 10% of the canvas (rows 2868 to 4367,
  columns 671 to 4432). No card-sized window lies at least half inside the labelled area without ink labels. A window
  outside the labelled area is unlabelled, and unlabelled does not mean no ink. So there are no trustworthy hard
  negatives of this kind in the data we hold, and no extra pack was built.
- **2026-12-22, after all votes and scores: two checks were too loose.** Both are now strict.
  - A reply counted when an answer object stood anywhere in it, so an example quoted in a refusal would have counted.
    Now the reply must be the answer and nothing else.
  - A journal could mix the votes of two judges or two packs. Now `judge` and `score` refuse that. The evidence votes
    used one journal per pack and backend.

  The journals keep only the last 300 characters of each reply. Of the 920 counted answers, 304 replies fit in full,
  and each is the answer and nothing else. The other 616 end with their answer, but the record cannot rule out text
  before it. No vote, key, card, bar or score changed.
- **2026-12-22, the added Codex backend.** The rule is [RULE-codex.md](RULE-codex.md). It was pushed before the first
  counted vote, and the votes were pushed before any score.
  - Before the votes, one test call checked the flags of the CLI, and nine probe calls per account checked that it
    answers. All used a made-up noise image, and none is a vote.
  - Account A judged from 11:18 to 11:38 UTC, and account B from 11:38 to 11:57 UTC. All 920 counted calls gave an
    answer on the first attempt. None had a tool call or an error, and no reply needed anything removed.
  - The smoke card was the same for both accounts, and both answered `line: true`.
  - Both arms ran the same command, so their journals carry the same `judge` value. The `label` field and the file name
    tell the accounts apart.
  - From this backend on, a journal keeps the whole raw reply (`raw`). The older journals have `raw_tail`, the last 300
    characters.
- **2026-12-22, after the Codex votes and scores: stricter checks, from a review.** No vote, card, bar or score changed.
  - The adapter now voids a session with an `error` item, which is a warning of the CLI. At the time of the votes it
    let such an item pass and did not record it. A tool call was always voided.
  - The adapter now keeps the messages and the full error output of a failed or stuck session, and the journal also
    records a call that stops the run. No Codex call failed or stopped.
  - A journal now holds one label only, so the votes of two accounts cannot mix under different labels. The four
    counted journals already had one label each.
  - `recount.py` and the exit code of `score` now need every answer, also those of the targets.
- **2026-12-22, the PHerc0211 test.** The rule is [RULE-0211.md](RULE-0211.md). No vote, card, bar or score changed after it
  was made.
  - The 30% floor for mapped area dropped five cards that the rule names. We added `min_share` before any vote on them.
    [FROZEN-0211.md](FROZEN-0211.md) has the details.
  - The rule calls the contents of w032, w033 and w035 unknown. They show parts of the prize text. We measured that after the
    scores with `pherc0211/same_text.py`. The cards carried no bar, so no result changes.
  - The strip on w034 that `scan_ranks.py` counts as prize area was fixed before the ranking. It leaves out the parts on the
    other windings, so the count of prize windows near the top is too low.
  - `scan` first ranked nothing on these windings, because ScrollRank's default window is 20 mm and they are 13 mm high.
    `scan` now uses 10 mm on a narrow surface. We chose this before we saw a ranking of them.
  - The card `w032rev`, wrongly CALLED in the test, was wrongly CALLED again in the scan.
- **2026-12-22, after the PHerc0211 scores: faults found in a review.** No vote, card, bar or score changed.
  - Our other-face maps of w032 to w036 used the offsets 8 to -7, not the exact reverse 7 to -8. So they are reversed and also
    one voxel off. The other faces of the prize surfaces were exact. `make_maps.py` now uses the exact reverse.
  - `render.py` looked for the data chunks of every third point only, and along one diagonal, so it left out a few chunks. We ran
    all 51 finished cuts again with every chunk. Each widest crossing is the same to 0.001 mm, and no pixel was black for this
    reason. A few pixels can still have lacked some of their 16 depth layers. While we fitted the five source windings to the
    surface, 2% to 5% of the chunks were left out, so some points can sit a little off. The script is fixed, and the cards stay as judged.
  - `score.py` could pass a judge on one part alone, or after a first part that missed known text. It now refuses both.
  - `scan` checked a Zarr map by its path only, and counted a card without enough surface as judged. Both are fixed.
  - The Codex adapter now discards a session that holds a broken byte, because the byte can hide a tool call.
- **2026-12-22, correction of a licence.** [RULE-0211.md](RULE-0211.md) says that the fitted windings w047 to w094 are MIT. That is wrong: in
  `armando-gaona/pherc0211-first-letters-free-compute` only the code is MIT, and the meshes are CC BY 4.0, by Armando Gaona de Stefani.
  The rule is frozen, so we correct it here and in the README. No vote, card or score changes.
- **2026-12-22, after the scores of the flat-blank test: faults found in a review.** No vote, card, bar or verdict changed.
  - `draw.py` held only one window of each old PHerc0211 surface, not the whole surface. We fixed it and drew again: the 72 cards are the same. The
    largest overlap of a card with any old surface is 0.07%, and the rule allows 5%.
  - `score.py` grouped cards by surface only over all 72. The rule asks for this on each scroll too, and it now prints those rows.
  - `make_maps.py`, `control.py` and `snap_windings.py` need `render.py` from `pherc0211/`. We had run them with a copy beside them. They now find it.
  - A failed listing of the open data could pass as an empty one. It now stops the run.
- **2026-12-23, flat-blank test: faults found in a second review.** No vote, card, bar or verdict changed.
  - The scripts took a denied data chunk (HTTP 403) for an empty one. They now try again and then stop. The bucket answers 404 for a chunk that is not stored.
    We looked again at every hole in the maps of the main pack, except the two of the prize surface. No hole lies over stored data, so we found no lost chunk.
    On PHerc0211 a chunk lost at only some depths would not leave a hole. We did not repeat this check for the maps of the older PHerc0211 test.
  - `make_maps.py` kept any map that was already in its folder. Each map now records its model, weights, surface, window, face and source, and a map with
    another record or none stops the run. In the published run one map was already there. We made that map again, and the two are identical.
  - The check of the winding direction on PHerc0211 was not in the repository. `side.py` now does it, `side.json` has the result, and `make_maps.py` reads it.
    Our script gives 92% or more on each winding. The frozen rule says 93%, from another tool. The direction is the same on all of them.
  - Nothing in the repository showed that a key names the right window for each card. `check_key.py` now does, and `check_hashes.py` pins both keys.
