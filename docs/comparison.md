# blindline beside other public tools

We ran twelve public scorers on the windows of blindline's first grid check. The rule and the pass marks were written
down before any score of another tool was read. We used each author's own pass mark. The changes that we made
after that are at the end.

## The table

The test has 10 text windows of the grid check and 21 windows that should stay quiet. The grid check gives 14 other-face
windows and 2 windows without label pixels. The validation pack gives the backs of the 3 known lines and 2 more windows without
label pixels. The 2 partial windows of the grid check are left out, because they hold a trace of labelled ink. "Shuffled" counts copies of the three known lines with their phases or blocks shuffled. AUC says how well the score
separates text from the 21 quiet windows (0.5 is chance, 1.0 is perfect). blindline gives a verdict and no score, so it has no AUC.

| Tool | Text found, of 10 | False alarms, of 21 | Shuffled called | AUC | Time per window |
|---|---|---|---|---|---|
| blindline (Claude and Gemini gave the same counts) | 10 | 0 | 0 of 6 | - | 8 model answers: about 24 s Claude, 125 s Gemini, one at a time |
| [line_find](https://github.com/SirProdigle/pherc0306b-first-letters), cut 8.2 | 6 | 0 | 0 of 18 | 0.967 | 12 s CPU |
| [ScrollRank](https://github.com/FrankTheRope/scrollrank), cut 0.6 | 7 | 0 | 0 of 18 | 0.924 | 0.2 s CPU |
| [Scrolls `rowscore`](https://github.com/ChaseHendrick/Scrolls), no cut published | - | - | - | 0.912 | 0.15 s |
| Glyph CNN gA (same repository as line_find), cuts 9.06 / 11 | 10 / 8 | 20 / 5 | 12 / 0 of 18 | 0.900 | 38 s |
| [Letter Hunter](https://github.com/davidgoldberg6060-oss/vesuvius-ink-toolkit), cut 0.6 | 10 | 21 | 18 of 18 | 0.814 | 3.5 s |
| 306B row score (same repository as line_find), cut 4 | 6 | 2 | 0 of 18 | 0.767 | 0.5 s |
| [ink-atlas](https://github.com/armando-gaona/vesuvius-ink-atlas), cut 0.9 | 6 | 6 | 10 of 18 | 0.733 | 0.01 s |
| [vc-reading-tools](https://github.com/DasPechCodeWeg/vc-reading-tools), 4 rows or more | 9 | 12 | 18 of 18 | 0.698 | 0.3 s |
| Claim Verifier (same repository as Letter Hunter), PASS | 10 | 14 | 18 of 18 | 0.643 | 0.5 s |
| [flfn triage](https://github.com/cabbry/first-letters-field-notes), "candidate" | 0 | 0 | 5 of 18 | 0.571 | 0.1 s |
| [ink-audit](https://github.com/washwash2627-droid/vesuvius-ink-audit), no cut published | - | - | - | 0.567 | 0.4 s |
| [Lie Detector tripwire](https://github.com/colinrobinson-labs/ink-placebo-check) | 0 | 0 | 0 of 18 | 0.500 | 5.5 s |
| Baseline: mean ink of the window | - | - | - | 0.529 | 0.02 s |

## Limits

- **The test is ours.** We chose the windows for blindline before we ran the other tools on them.
- **It is small.** It has three scrolls, and the windows overlap. The 10 text windows show three written areas.
- **bandscreen was not run.** It is the closest tool to blindline, and it needs new model votes. The table says nothing about it.
- flfn triage was tested outside its intended window size. It expects a 20 mm square and plain Argus V3 maps. These windows
  are 14.9 mm high, and the maps are averaged over rotations. Its zero says little.
- The Lie Detector tripwire tests blank regions. It was not built to find text, so its zero is not a failure.
- line_find's cut is the lowest score of a known text line that its authors report. Their calibration included 306B and 343.
- The blindline counts come from its stored reports. Its shuffled count is 6 because its pack held one copy of each kind
  for each scroll.

## Where the others are better

- **Speed and price.** ScrollRank needs 0.2 s a window, no key and no money.
- **Ranking.** blindline cannot rank. line_find put a text window first on each of the three scrolls, with both faces pooled.
  `blindline scan` therefore starts from ScrollRank or line_find.
- **Two free tools together came close.** "ScrollRank or line_find" found 9 of 10 with no false alarm. We picked that pair
  after we saw the scores. On 20 mm windows it found 5 of 16.
- **Whole-band evidence.** [bandscreen](https://github.com/protonjls/vesuvius-first-letters) starts from the CT. Its author
  reports that it found both award tiles on PHerc0211 (308 tiles) and on PHerc0343 (388 tiles). We did not rerun it.

## Two kinds of blank

bandscreen and blindline both check that a judge stays quiet where there should be nothing to read. They build that check
in different ways.

- **bandscreen** maps the same papyrus 15 voxels off the surface. The map keeps the texture of a flat sheet. On its PHerc0211
  run, 17 of the 308 tiles were such nulls, and its three reviewers graded 0, 1 and 0 of them as candidates.
- **blindline** uses oblique cuts, other faces and shuffles. The cuts cannot show a letter, but they can look unlike a flat sheet.
  Other faces keep the look of a flat sheet. We measured 72 of them apart in the [flat-blank test](evidence.md#false-calls-on-flat-papyrus).

On PHerc0211 the windings are close together. From each of the windings w032 to w035 to the next one, we measured a median of
8 to 10 voxels. So a map 15 voxels off one winding can lie on or near another, and what that one holds is not known. This is a
limit of off-surface blanks on tightly wound papyrus. It works in two directions. A call on a null that holds writing counts as
a false call, so the count can be too high. But such a null is not a known blank, so fewer than 17 known blanks may have been
tested. In our test, we show six such maps apart and draw no conclusion from them.

Neither kind replaces papyrus that is known to be flat and blank. We know of no public label for it on this scroll.

## Changes after the rule was fixed

- The first tripwire run was invalid. Its cell size is fixed for 2.4 µm pixels, so we resampled the maps and ran it again.
- Our first conversion of the shuffled windows to z-scores was numerically unstable. We replaced it and ran the three tools
  that use z-scores again. Only shuffled windows were affected.
- ink-atlas uses a window that is taller than these maps, so we clipped it to 14.9 mm.
- We picked the pair "ScrollRank or line_find" after we saw the scores.
- We measured the CPU times on a busy shared computer.
