# blindline

blindline checks windows of a scroll's ink map with a vision model, blind and under controls. It cuts each window
into a card. It mixes the cards with known lines of writing, the other face of those lines, and shuffled copies. It
then asks a vision model, one card at a time and in four orientations, whether a papyrologist would accept a line of
writing in the card. A window counts as called only when the same pack calls every known line and stays quiet on
every control. The bars are fixed before the votes.

It is the last step before a person looks. `blindline scan` starts from a whole map: a ranker such as
[ScrollRank](https://github.com/FrankTheRope/scrollrank) puts the windows of both faces in order, blindline checks the top
ones, and one page shows the result and how far to trust that check on the day.

![PHerc1447 w058: the judge calls the known line and stays quiet on its other face, its shuffles and a no-label window](docs/img/validation_058.png)

## Install

```sh
pip install -U pip           # editable installs need pip 21.3 or newer
pip install -e .             # Python 3.9+, numpy, pillow, tifffile, zarr
pip install -e ".[test]" && pytest
```

## Try it without a key

```sh
python examples/synthetic.py demo
blindline pack demo/spec.json --pack demo/pack --key demo/key
blindline judge demo/pack --backend command --cmd "python $PWD/examples/toy_judge.py {image}" --k 2 --journal demo/votes.jsonl
blindline score demo/pack --key demo/key/key.json --journal demo/votes.jsonl --k 2 --out demo/report
```

The toy judge is a row detector, not a model. It only lets the pipeline run end to end. The `command` backend runs
each call in an empty temporary folder, so give the script by its absolute path (`$PWD/...`).

## Scan a whole map

```sh
pip install git+https://github.com/FrankTheRope/scrollrank
blindline scan map.tif --other-face map_reversed.tif --known known.json --pixel-um 9.362 --top 12 --out scan1 \
  --backend gemini --model <model>
```

- `--other-face` is the same surface, mapped with the depth order reversed.
- `known.json` names your known-line maps with at least one green card, in the spec format of
  [docs/walkthrough.md](docs/walkthrough.md). Its maps can have another pixel size. The scan adds shuffled copies of its own best window.
- The page `scan1/scan.html` lists every judged window and every control. It also says how many ranked windows fell below
  the cut. **Those were not judged, so they are not blank.** Raise `--top` to judge more.
- `--prepare-only` ranks and builds the pack without a model. The same command again resumes a stopped scan.
- `--line-find CLONE` also ranks with line_find, from your clone of
  [pherc0306b-first-letters](https://github.com/SirProdigle/pherc0306b-first-letters). It needs `torch` and
  `opencv-python`. Its code is MIT, but its glyph weights are CC BY-NC 4.0, so blindline does not ship them.

## Build a pack by hand

1. Write a spec ([docs/walkthrough.md](docs/walkthrough.md)) that lists your maps and cards. Use known-text windows as
   gate greens. Use the other face, `phase` and `block` shuffles, and blank windows as gate reds. Make your windows
   targets: `blindline grid MAP --id m` covers a whole map, and `blindline from-scrollrank windows.json --id m --top 20`
   takes ScrollRank's top windows.
2. `blindline pack spec.json --pack P --key K`. Give the judge `P` only. Do not open `K` until every vote is saved.
3. `blindline judge P --backend gemini --model <model> --k 3 --journal votes.jsonl` with `GEMINI_API_KEY` set.
   `openai` and `anthropic` read `OPENAI_API_KEY` and `ANTHROPIC_API_KEY`. `command` runs any program, for example
   the Claude Code, Antigravity and Codex CLI adapters in `examples/cli_judges/`.
   The `openai`, `anthropic` and `gemini` backends are tested only against mock responses and have not made a live
   call yet. All the evidence below came through the three CLI adapters.
   The journal keeps the whole reply or error output of every call. Read it before you share it, because a CLI can
   print private paths or account details.
4. `blindline score P --key K/key.json --journal votes.jsonl --k 3 --out report` writes `report.md`, `cards.csv` and
   `report.json`.

Maps can be TIFF, PNG, NPY, NPZ, Zarr or OME-Zarr (`path.zarr#0`), with values from 0 to 1. A tifxyz folder can give the
no-data mask (`"tifxyz": "segment_dir"` in the spec).

**Warning:** run the known-line controls on your own setup before you trust any result. In our earlier work, the
same model name and settings, run through two accounts in the same hours, gave 200/200 and 72/200 on one known line.
We do not know why, and the gap did not come back on the public cards below. A pack whose controls fail gives no
reading.

## Evidence on public data

Full record: [docs/evidence.md](docs/evidence.md). The rule ([evidence/RULE.md](evidence/RULE.md)) was
committed before the first counted vote, and the votes before each key. We worked in a private repository and
published it afterwards with those commits unchanged. Two backends ran first: Claude `claude-opus-5-5` and Gemini
`gemini-4-neon-medium`, each through its CLI. The maps are Argus V3 rot maps of three scrolls.

We added Codex (`gpt-6.3-astra`, effort high) after those results were known and the keys were public. It ran on the
same card files through two accounts, under its own rule ([evidence/RULE-codex.md](evidence/RULE-codex.md)). The judge
sees only the card and the prompt.

| Check | Claude | Gemini | Codex, account A | Codex, account B |
|---|---|---|---|---|
| Known-text windows called (306B, 343, 1447 w058) | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| Blank and shuffled cards quiet (other face, phase, block, no-label window) | 11 of 11 | 11 of 11 | 11 of 11 | 11 of 11 |
| Answers: yes on the 6 text cards (3 known windows, 3 shifted copies) / yes on the 11 blank cards | 72 of 72 / 0 of 132 | 72 of 72 / 0 of 132 | 72 of 72 / 0 of 132 | 72 of 72 / 0 of 132 |
| Grid check, 28 windows: text windows called | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| Grid check: same-face blank or partial windows quiet (w058 only) | 4 of 4 | 4 of 4 | 3 of 4, 1 undecided | 3 of 4, 1 undecided |
| Grid check: other-face windows quiet | 14 of 14 | 14 of 14 | 14 of 14 | 14 of 14 |

What this does **not** show:

- Few known windows, all easy. There are three, and the grid windows overlap them. Repeated answers on one card are
  not independent.
- Only w058 is held out. The prompt was written after reading earlier judges' notes on the 306B and 343
  lines. 306B and 343 were also in the ink model's tuning or training. w058 is held out for both.
- No hard negatives. The only same-face blanks are two w058 windows outside the labelled text. No public window
  here is bright texture with labels that say "no ink".
- No new letters. We have found none with this tool.
- Hidden papyrus is not blank papyrus. If you mask part of a map before you cut the cards, a quiet window says nothing
  about the masked part. In our own tests a mask was enough to make a known line unreadable. Put the same mask on a
  known line and check that the judge still calls it.
- No judge failed here. These packs do not show the controls catching a bad judge on real cards.
- A grid check, not a search. The maps are small published surfaces. There is no measure here of recall over a
  whole scroll.

## What is new, and what is not

blindline judges single cards of an ink map with a vision model. Every pack holds known lines, their other faces and
shuffled copies. Each card is asked in four orientations, and the bars are fixed before the votes. As of 2026-12-22 we
found no public tool that does this. We checked this prior work, and we build on it:

- [protonjls/vesuvius-first-letters](https://github.com/protonjls/vesuvius-first-letters) `bandscreen`: three
  blind LLM reviewers grade contact sheets with null tiles, under a validity rule.
- [ScrollRank](https://github.com/FrankTheRope/scrollrank),
  [vesuvius-screening](https://github.com/ivanmikhnenkov/vesuvius-screening) and `line_find` in
  [pherc0306b-first-letters](https://github.com/SirProdigle/pherc0306b-first-letters) rank windows or lines.
- [flfn triage](https://github.com/cabbry/first-letters-field-notes), Letter Hunter and Claim Verifier
  ([vesuvius-ink-toolkit](https://github.com/davidgoldberg6060-oss/vesuvius-ink-toolkit)),
  [ink-atlas](https://github.com/armando-gaona/vesuvius-ink-atlas),
  [ink-audit](https://github.com/washwash2627-droid/vesuvius-ink-audit) and
  [vc-reading-tools](https://github.com/DasPechCodeWeg/vc-reading-tools) score a map or a claim without a vision model.
- Colin Robinson's [Lie Detector](https://github.com/colinrobinson-labs/ink-placebo-check) (placebo maps) and
  [ChaseHendrick/Scrolls](https://github.com/ChaseHendrick/Scrolls) (reverse depth, neighbour sheet) test for false
  positives.

### Beside the other tools

We ran the other public scorers on the 31 windows of our first check, each at its author's pass mark.
[docs/comparison.md](docs/comparison.md) has all twelve. These are the closest ones:

| Tool | Text found, of 10 | False alarms, of 21 | AUC | Per window |
|---|---|---|---|---|
| blindline | 10 | 0 | - | 8 model answers |
| ScrollRank | 7 | 0 | 0.924 | 0.2 s, no key |
| line_find | 6 | 0 | 0.967 | 12 s, no key |
| Letter Hunter | 10 | 21 | 0.814 | 3.5 s, no key |
| Claim Verifier | 10 | 14 | 0.643 | 0.5 s, no key |
| flfn triage | 0 | 0 | 0.571 | 0.1 s, no key |

- The test is ours and it is small: three scrolls, overlapping windows, chosen for blindline first.
- `bandscreen` is the closest tool, and we did not run it. It starts from the CT, and its author reports both award tiles
  found on two scrolls.
- The others are better at speed, price and ranking. line_find put a text window first on all three scrolls.
  blindline cannot rank, so `scan` uses these tools.
- flfn was tested outside its intended window size (20 mm squares, plain Argus V3 maps), so its zero says little.

## Data, models and credits

The repository bundles no scroll data, map or weight. The figures in `docs/img` derive from Vesuvius Challenge open
data (CC BY-NC 4.0) and are shared under that licence. The maps come from Argus V3 rot by sgoutteb, Argus V3 by
ruiconte, and Reader V3 by domenicor046, all MIT. The known lines are the published First Letters text of PHerc0306B
(Liam Warner and Nicola Bodill) and PHerc0343 (Erwin Nieuwlaar), and the public ink labels of PHerc1447 w058.

## Licence

Code: MIT (see [LICENSE](LICENSE)).
