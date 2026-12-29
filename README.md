# blindline

blindline checks windows of a scroll's ink map with a vision model, blind and under controls. It cuts each window
into a card. It mixes the cards with known lines of writing, the other face of those lines, and shuffled copies. It
then asks a vision model, one card at a time and in four orientations, whether a papyrologist would accept a line of
writing in the card. A window counts as called only when the same pack calls every known line and stays quiet on
every control. The bars are fixed before the votes.

It is the last step before a person looks. `blindline scan` starts from a whole map. A ranker such as
[ScrollRank](https://github.com/FrankTheRope/scrollrank) puts the windows of both faces in order, and blindline checks the top
ones. One page shows the result and how far to trust that check on the day.

![PHerc1447 w058: the judge calls the known line and stays quiet on its other face, its shuffles and a no-label window](docs/img/validation_058.png)

## Install

```sh
pip install -U pip && pip install -e .     # Python 3.9+; needs pip 21.3 or newer
pip install -e ".[test]" && pytest
```

## Try it without a key

```sh
python examples/synthetic.py demo      # the toy judge below is a row detector, not a model
blindline pack demo/spec.json --pack demo/pack --key demo/key
blindline judge demo/pack --backend command --cmd "python $PWD/examples/toy_judge.py {image}" --k 2 --journal demo/votes.jsonl
blindline score demo/pack --key demo/key/key.json --journal demo/votes.jsonl --k 2 --out demo/report
```

## Scan a whole map

```sh
pip install git+https://github.com/FrankTheRope/scrollrank
blindline scan map.tif --other-face map_reversed.tif --known known.json --pixel-um 9.362 --top 12 --out scan1 \
  --backend gemini --model <model>
```

- `--other-face` is the same surface, mapped with the depth order reversed.
- `known.json` names your known-line maps with at least one green card, in the spec format of [docs/walkthrough.md](docs/walkthrough.md). Its maps can have another pixel size. The scan adds shuffled copies of its own best window.
- The page `scan1/scan.html` lists every judged window and every control. It also says how many ranked windows fell below the cut. **Those were not judged, so they are not blank.** To judge more, raise `--top` and give a new `--out` folder.
- **A card can show less than the ranked window.** A card is 14.93 mm high. When both faces are at least 20 mm on their short side, ScrollRank scores 20 mm squares, so a judged ScrollRank window loses about 2.5 mm at its top and bottom. On smaller maps the squares are 10 mm and fit in the card. At either size, a window marked `covered` can lose up to half of its height. A quiet card says nothing about the part that it does not show.
- The same command again resumes a stopped scan. `--prepare-only` asks no model.
- `--line-find CLONE` also ranks with line_find, from your clone of [pherc0306b-first-letters](https://github.com/SirProdigle/pherc0306b-first-letters). It needs `torch` and `opencv-python`. Its code is MIT, but its glyph weights are CC BY-NC 4.0, so blindline does not ship them.

## Build a pack by hand

```sh
blindline pack spec.json --pack P --key K      # known lines, reds and your targets; keep K closed until every vote is saved
blindline judge P --backend gemini --model <model> --k 3 --journal votes.jsonl
blindline score P --key K/key.json --journal votes.jsonl --k 3 --out report
```

[docs/walkthrough.md](docs/walkthrough.md) explains the spec, the controls, the map formats and the backends. `gemini`, `openai`
and `anthropic` need an API key. They are tested only against mock responses and have not made a live call yet. All the evidence
below came through `command` and the CLI adapters in `examples/cli_judges/` (Claude Code, Antigravity, Codex).

**Warning:** run the known-line controls on your own setup before you trust any result. In our earlier work, the
same model name and settings, run through two accounts in the same hours, gave 200/200 and 72/200 on one known line.
We do not know why, and it did not happen on the public cards below. A pack whose controls fail gives no reading.

## Evidence on public data

Full record: [docs/evidence.md](docs/evidence.md). Every rule was committed before the first counted vote, and the votes before each key. `python evidence/check_hashes.py` recomputes the frozen hashes, and CI recounts the votes.

### PHerc0211: does it find prize text, and does it reject papyrus that cannot show letters?

The First Letters prize for PHerc0211 was awarded on 2026-11-15. We made our own maps from the public scan with the winner's
ink model. We pushed the rule ([RULE-0211.md](evidence/RULE-0211.md)) before the first vote. There are three kinds of blank.
Oblique cuts cross the sheets at an angle, so no letter can show. Other faces keep the look of a flat sheet. Shuffles do not.

![Six cards of the test with the votes of both judges, among them the two blank cards that Claude called](docs/img/pherc0211.png)

| Judge | Prize text called (bar: 9 of 11) | Other faces called | Oblique cuts called | Shuffles called | All blanks (bar: 5%) |
|---|---|---|---|---|---|
| Claude `claude-opus-5-6` | 11 of 11 | **1 of 9** | **1 of 50**, 1 more undecided | 0 of 6 | 2 of 65, passed |
| Gemini `gemini-4-neon-medium` | 11 of 11 | 0 of 9 | 0 of 50 | 0 of 6 | 0 of 65, passed |

- 2 of 65 is not the error rate on flat papyrus, because most of these blanks are cuts. The next test measures flat papyrus alone.
- The 11 text cards show one written area with strong ink. Fainter text can be missed: winding w033 shows part of it (measured after the votes), and both judges left it undecided.
- The judge sees the map, not the scroll. On the map that the ink9um model makes of the same prize text, neither judge called it.
- `blindline scan` ranked five windings around the prize. ScrollRank put the windows on prize winding w034 at places 2 to 6 and 16 of 56. line_find put the prize line first of 30. Claude called w034, and also the same wrong other face as above.

### False calls on flat papyrus with no known text

A seeded draw chose 72 windows on three scrolls with published text, under a rule that was public before any map
([RULE-flat.md](evidence/RULE-flat.md)). Every card shows the **other face** of a surface. No text is known there, but it is not proven blank.

| Other faces of flat papyrus | Claude called | Gemini called |
|---|---|---|
| PHerc0211, in no training list of the ink model | 0 of 24, 1 more undecided | 0 of 24 |
| PHerc1667 and PHerc0139, used to train the ink model | 1 of 48 | 0 of 48 |
| **All 72** (bar: at most 3), exact 95% interval | **1, passed** (0.04% to 7.5%) | **0, passed** (0% to 5.0%) |
| Second row, no bar: the same 24 PHerc0211 windows on maps of the Studio ink model | 0 of 24 (0% to 14.2%), 1 more undecided | 0 of 24 (0% to 14.2%) |
| The 9 older flat cards above, not added to the 72 | 1 of 9 | 0 of 9 |

- Both judges called all 9 windows of known text in the same pack, 3 on each scroll, and none of their 9 other faces.
- **A pass does not show a rate under 5%.** On PHerc0211 alone, 0 of 24 allows a rate of up to 14.2%.
- Two thirds of these cards come from scrolls that the ink model was trained on, and the rest from one unseen scroll. The rate on another new scroll can be higher.

### First check: three scrolls with known lines

Maps: Argus V3 rot on PHerc0306B, PHerc0343 and PHerc1447 w058. Four judges ran on the same cards under
[RULE.md](evidence/RULE.md) and [RULE-codex.md](evidence/RULE-codex.md): Claude `claude-opus-5-5`, Gemini
`gemini-4-neon-medium`, and Codex `gpt-6.3-astra` on two accounts. Codex came later, when the keys were already public.

- Each judge called 3 of 3 known windows and kept 11 of 11 blank or shuffled cards quiet.
- In a grid of 28 windows, each judge called 10 of 10 text windows and none of the other 18. One of the 18, with a trace of labelled ink, was undecided on both Codex accounts.

What the evidence does **not** show:
- Few known texts, all easy: six scrolls, one to three windows of text on most. Repeated answers and overlapping cards are not independent.
- 306B and 343 are not held out. The prompt was written after reading earlier judges' notes on them, and the ink model had seen them. w058 and PHerc0211 are held out for both.
- No papyrus that is proven blank, such as a clean margin with a "no ink" label.
- No new letters, and no recall over a whole scroll. All maps are small.
- Hidden papyrus is not blank papyrus. A quiet window says nothing about a part that you masked, and in our tests a mask was enough to hide a known line. Put the same mask on a known line and check that the judge still calls it.
- No judge failed its controls here, so these packs do not show the controls catching a bad judge.

## What is new, and what is not

blindline judges single cards of an ink map with a vision model. Every pack holds known lines, their other faces and
shuffled copies. Each card is asked in four orientations, and the bars are fixed before the votes. As of 2026-12-22 we
found no public tool that does this. We checked this prior work, and we build on it:

- Blind LLM review: [bandscreen](https://github.com/protonjls/vesuvius-first-letters), three reviewers on contact sheets with null tiles.
- Rankers: [ScrollRank](https://github.com/FrankTheRope/scrollrank), [line_find](https://github.com/SirProdigle/pherc0306b-first-letters), [vesuvius-screening](https://github.com/ivanmikhnenkov/vesuvius-screening).
- Scores for a map or a claim: [flfn triage](https://github.com/cabbry/first-letters-field-notes), [Letter Hunter and Claim Verifier](https://github.com/davidgoldberg6060-oss/vesuvius-ink-toolkit), [ink-atlas](https://github.com/armando-gaona/vesuvius-ink-atlas), [ink-audit](https://github.com/washwash2627-droid/vesuvius-ink-audit), [vc-reading-tools](https://github.com/DasPechCodeWeg/vc-reading-tools).
- False-positive tests: [Lie Detector](https://github.com/colinrobinson-labs/ink-placebo-check) (placebo maps), [Scrolls](https://github.com/ChaseHendrick/Scrolls) (reverse depth, neighbour sheet).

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

- The test is ours and small: three scrolls, overlapping windows, chosen for blindline first.
- `bandscreen` is the closest tool, and we did not run it. Its author reports the award tiles found on two scrolls. Its blanks are maps 15 voxels off the surface. On PHerc0211 we measured a median of 8 to 10 voxels to the next winding, so we used [other blanks](docs/comparison.md#two-kinds-of-blank).
- The others are faster, cheaper and can rank. line_find put a text window first on all three scrolls. `scan` uses them.

## Useful tools & discounts

- **[Vast.ai](https://cloud.vast.ai/?ref_id=452772)** — on-demand GPUs by the hour for running vision-model evaluation batches over scroll ink-map windows.
- **[Hostinger VPS](https://www.hostinger.com/vps-hosting?REFERRALCODE=ZETQINFOOMAB)** — **up to 20% off** your first 12+ month plan (new customers), a Linux VPS for running batch scripts and storing evaluation packs.
- **[CashPilot](https://github.com/GeiserX/CashPilot)** — another project by the same author: a self-hosted dashboard that puts idle homelab hardware to work.
- More tools and discounts across GeiserX projects: **[geiserx.github.io/referrals](https://geiserx.github.io/referrals/)**.

<sub>Some links above may be affiliate links — if you use them, the author may earn a small commission at no extra cost to you, which helps keep this project maintained. Direct support: [GitHub Sponsors](https://github.com/sponsors/geiserx) · [Buy Me a Coffee](https://www.buymeacoffee.com/geiser).</sub>

## Data, credits and licence

The repository bundles no scroll data, map or weight. The figures in `docs/img` derive from Vesuvius Challenge open
data (CC BY-NC 4.0) and are shared under that licence. The maps come from Argus V3 rot by sgoutteb, Argus V3 by ruiconte, and Reader V3 by domenicor046, all MIT. The PHerc0211 maps of the first test come from the Studio model by priyankaranke (weights CC BY-NC 4.0). They show his prize surface, and windings fitted by protonjls (MIT) and by Armando Gaona de Stefani (w047 to w094, CC BY 4.0). The known text of PHerc0306B is by Liam Warner and Nicola Bodill, and that of PHerc0343 by Erwin Nieuwlaar. The other known text is the title of PHerc0139 and the public ink labels.

The code is MIT (see [LICENSE](LICENSE)).
