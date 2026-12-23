# Evidence

Everything here can be checked from the files in `evidence/`. The rule ([RULE.md](../evidence/RULE.md)) was
committed before the first counted vote. The votes of each pack were committed before its key was opened. We worked in a
private repository and published it afterwards with those commits unchanged, so the order is in the git history.
The Codex backend came later, with its own rule ([RULE-codex.md](../evidence/RULE-codex.md)). The keys were public and
the first two results were known by then.
`python evidence/check_hashes.py` recomputes every frozen hash. Dated notes on what went wrong and was fixed are in
[NOTES.md](../evidence/NOTES.md).

## PHerc0211: prize text against papyrus that cannot show letters

The rule is [RULE-0211.md](../evidence/RULE-0211.md), and [FROZEN-0211.md](../evidence/FROZEN-0211.md) lists the packs. The git
history has the order: rule, pack hashes, votes, key, scores, for the first part and then for the main part. The two parts hold
102 cards and took 1,224 answers from each judge. No answer failed, and every pack was VALID.

![Six cards of the test](img/pherc0211.png)

| Group | Cards | Claude CALLED | Claude UNDECIDED | Gemini CALLED | Gemini UNDECIDED |
|---|---|---|---|---|---|
| **Text**: the prize surface, its line-two surface, fitted winding w034 | 11 | 11 | 0 | 11 | 0 |
| **Blank**: oblique cuts | 50 | 1 | 1 | 0 | 0 |
| **Blank**: other face | 9 | 1 | 0 | 0 | 0 |
| **Blank**: shuffled | 6 | 0 | 0 | 0 | 0 |
| No bar: prize surface in the maps of four other ink models | 8 | 6 | 1 | 6 | 0 |
| No bar: windings w032, w033, w035, w036 | 4 | 2 | 1 | 1 | 2 |
| No bar: 15 voxels off w032, w034, w036 | 6 | 3 | 0 | 0 | 2 |

Both judges pass both bars: at least 9 of 11 text cards with each surface called, and at most 5% of the blank cards called.

- **Each kind of blank says something else.** The cuts cannot show a letter. But they can look unlike a flat sheet, and a judge may
  reject them for that reason. The other faces keep the texture of a flat sheet. We base no claim on the cuts alone:

| Kind of blank | Cards | Claude called, exact 95% interval | Gemini called, exact 95% interval |
|---|---|---|---|
| Other face (flat) | 9 | 1: 11%, 0.3% to 48.2% | 0: 0% to 33.6% |
| Oblique cut | 50 | 1: 2%, 0.1% to 10.6% | 0: 0% to 7.1% |
| Shuffled | 6 | 0 | 0 |

  Nine flat blanks are too few for an error rate, so we made a [test with 72 more](#false-calls-on-flat-papyrus). On the original nine cards alone, Claude would not meet the 5% bar. The rule set that bar for all
  blanks together, so the result is a pass with this limit.
- **No blank card from the reading face of the prize surface.** A card is 1,595 × 5,183 px and the prize surface is 1,740 × 6,020 px. So every
  card on it shows most of the prize text, and it has no window without letters. Its other
  face gave three of the nine other-face cards.
- **False calls over all blanks.** Claude called 2 of 65 blank cards (3%, exact 95% interval 0.4% to 10.7%). Gemini called 0 of 65 (0% to 5.5%).
  The intervals treat the cards as independent. They are not quite: some cuts share a winding, so the true intervals are wider.
- **The two wrong cards.** `cut64` is a cut with two bright bands of blobs (12 yes of 12). `w032rev` is the other face of w032,
  with grid-like marks at one end (11 of 12). Gemini gave them 0 and 1 yes. A window that both judges call is safer than a
  window that one judge calls, but we did not set that rule before the votes.
- **Detection was the easy half.** The 11 text cards are views of one written area, and the ink is strong in this map.
- **The judge depends on the ink map.** The prize text was called in the maps of Argus V3, Reader v3 and Reader v4. It was not
  called in the ink9um map.
- **No new writing, and one miss.** The rule lists the contents of w032, w033, w035 and w036 as unknown. After the votes we
  compared the winner's map with our map of each winding at the same 3D points
  ([same_text.py](../evidence/pherc0211/same_text.py)). The prize surface runs between the fitted windings, and four of them show its text:

| Winding | Part of the prize surface | r, reading face | r, other face | Largest r of 24 shifted copies | Claude | Gemini |
|---|---|---|---|---|---|---|
| w034 | left | 0.77 | -0.08 | -0.05 | CALLED | CALLED |
| w032 | right | 0.82 | -0.07 | 0.11 | CALLED | CALLED |
| w035 | left | 0.68 | -0.09 | 0.10 | CALLED | UNDECIDED |
| w033 | left / right | 0.74 / 0.58 | -0.02 / -0.11 | 0.04 / 0.08 | UNDECIDED | UNDECIDED |
| w036 | too few shared points | | | | QUIET | QUIET |

  So the calls on w032 and w035 are the prize text again. On w033 both judges left a map with prize text undecided. These cards
  carry no bar, and we made this table after we knew the votes.

### `blindline scan` on the same scroll

We ranked both faces of windings w032 to w036 (`evidence/pherc0211/scan_ranks.py`), then judged every scan with Claude.
The ranking was done before the main votes, and the judging after they were pushed.

| Ranker | Windows ranked | Places of the prize windows on w034 | First place |
|---|---|---|---|
| ScrollRank | 56 | 2, 3, 4, 5, 6 and 16 | w033, which shows the same text |
| line_find | 30 | 1 | the prize line |

A winding is smaller than one card, so each scan had two cards, one for each face, and nothing fell below the cut. All five
packs were VALID, and each scan took about 55 seconds with 8 parallel calls. This shows that the steps work together. It does not test the choice of
windows on a large map.

| Winding | Reading face | Other face |
|---|---|---|
| w032 | CALLED (part of the prize text) | **CALLED, wrong** (the same card as `w032rev`) |
| w033 | UNDECIDED (part of the prize text) | QUIET |
| w034 | CALLED (the prize text) | QUIET |
| w035 | CALLED (part of the prize text) | QUIET |
| w036 | QUIET | QUIET |

![The page that the scan writes for winding w034](img/scan_w034.png)

## False calls on flat papyrus

The rule is [RULE-flat.md](../evidence/RULE-flat.md), and [FROZEN-flat.md](../evidence/FROZEN-flat.md) lists the packs and the vote hashes. The rule, the scripts and
the drawn cards were public before any map of the cards existed. The pack hashes were public before the votes, and the votes before the keys.

Every blank is the **other face** of a surface: the ink model reads the layers in reverse order. No text is known there. It is not proven blank, so
we write "called", not "wrong". A seeded draw chose 72 windows, 24 on each scroll.

![Known text, the other faces of the same windows, a quiet blank, and the one blank that Claude called](img/flat.png)

In the figure, "truth blank" means "other face, no text known".

| Blanks | Claude CALLED | Claude UNDECIDED | Gemini CALLED | Gemini UNDECIDED |
|---|---|---|---|---|
| PHerc0211: in no training list of the ink model | 0 of 24 (0% to 14.2%) | 1 | 0 of 24 (0% to 14.2%) | 0 |
| PHerc0139: the ink model trained on it | 0 of 24 (0% to 14.2%) | 0 | 0 of 24 (0% to 14.2%) | 0 |
| PHerc1667: the ink model trained on it | 1 of 24 (0.1% to 21.1%) | 0 | 0 of 24 (0% to 14.2%) | 0 |
| The two trained scrolls together | 1 of 48 (0.1% to 11.1%) | 0 | 0 of 48 (0% to 7.4%) | 0 |
| **All 72** | **1 of 72 (0.04% to 7.5%)** | 1 | **0 of 72 (0% to 5.0%)** | 0 |
| PHerc1667, cards of one surface as one group | 1 of 13 (0.2% to 36.0%) | 0 | 0 of 13 (0% to 24.7%) | 0 |
| The two trained scrolls, the same way | 1 of 37 (0.1% to 14.2%) | 0 | 0 of 37 (0% to 9.5%) | 0 |
| All 72, the same way | 1 of 61 (0.04% to 8.8%) | 1 | 0 of 61 (0% to 5.9%) | 0 |
| Other faces of the 9 known-text windows, no bar | 0 of 9 | 0 | 0 of 9 | 0 |
| Second row, no bar: the 24 PHerc0211 windows on Studio maps | 0 of 24 (0% to 14.2%) | 1 | 0 of 24 (0% to 14.2%) | 0 |
| The 9 older flat cards, never added | 1 of 9 | 0 | 0 of 9 | 0 |

The brackets hold exact 95% intervals. They assume that the cards are independent. The cards are not fully independent: 24 cards of PHerc1667 come from
13 surfaces, and neighbouring windings lie close together. So the real uncertainty can be larger. The rows with surfaces as groups show how much the counts
change, but they do not make the intervals per card exact. PHerc0211 and PHerc0139 have one card per surface, so grouping changes nothing there.

- **Both judges pass both bars:** at most 3 of 72, and at most 1 of 24 on PHerc0211. Every gate held. Both judges called 3 of 3 known-text windows on each
  scroll, and 3 of 3 again on the Studio maps, so all blanks count.
- **What a pass does not show.** It does not show a rate under 5%. The interval of Claude reaches 7.5%, and on PHerc0211 alone 0 of 24 allows up to 14.2%.
- Two thirds of these cards come from scrolls that the ink model was trained on, and the rest from one unseen scroll. The rate on another new scroll can be
  higher.
- **The one call.** `1667_13` lies on w029 of PHerc1667. Claude said yes in 12 of 12 answers, and Gemini in 0 of 12. The map shows blobs in two rough bands. In the
  direction check, the other face of w029 agreed with the labels of the reading face more than on any other surface (AUC 0.626). So ink from the reading face can show through here. The labels
  cover only 5% of this card, so we cannot confirm it.
- **Direction of the windings.** [side.json](../evidence/flat/side.json) has the share of each surface whose normals point away from the scroll centre. It is 92% or
  more on all 48 windings of PHerc0211 and 98% on w034. The rule says 93%, because that number came from another tool, which uses another line for the scroll axis.
- **Does each key name the right window?** The seed and the hash of every card image were public before the votes. We rebuilt both packs from them. All 94 and
  all 31 cards show the window that the key names ([check_key.py](../evidence/flat/check_key.py)). To repeat this you need the maps, which we do not publish.
- **The undecided cards.** On PHerc0211, Claude left `0211_19` undecided on the Argus map (2 yes of 12) and `0211_01` on the Studio map (2 of 12).
- **Known text was the easy half.** We chose five of the nine windows for their high share of ink labels. The ink model trained on
  two of the three scrolls.
- **What we keep back.** For the cards on w047 to w094 we publish positions, votes and counts, but no image and no note. The contents of these windings are
  outside this test. The notes on all other cards are in `evidence/votes/*.notes.jsonl`.

## Setup of the first check

- **Maps.** Argus V3 rot (MIT), run on the published surfaces of PHerc0306B and PHerc0343 and on PHerc1447 w058, all
  8.64 µm scans of the Vesuvius Challenge open data. Both faces of each.
- **Backends.** Claude `claude-opus-5-5` through the Claude Code CLI, with the image attached to the message and every
  tool off. Gemini `gemini-4-neon-medium` through the Antigravity CLI. That CLI cannot attach images, so the model
  opens the card with one file read, and any other tool use voids the answer. Same prompt for every backend (SHA-256
  `b2aed9fa…`).
- **Added backend.** Codex `gpt-6.3-astra` at effort high through the Codex CLI, with the image attached and 15 tool
  features plus web search off. It ran through two accounts, as two separate arms. The CLI does not report which model
  answered, so this is the model we asked for.
- **Packs.** A validation pack of 17 cards (K = 3) and a grid check of 32 cards (K = 2), each in 4 states.

## What each known window had already seen

| Known window | Ink model (Argus V3 rot and its parents) | Prompt |
|---|---|---|
| PHerc0306B line | seen unlabelled in Argus V3 rot's self-distillation | written after reading earlier judges' notes on this line (its test set) |
| PHerc0343 line | in Reader V3's training labels | written after reading earlier judges' notes on this line (its development set) |
| PHerc1447 w058 | held out | held out: its wording was fixed before any w058 card was judged |

So 306B and 343 are easy cases for both the ink model and the prompt. Only w058 is held out.

## Validation pack

Three known-text windows have four controls each. w058 also has a window with no label pixels, on both faces.

![306B](img/validation_306.png)
![343](img/validation_343.png)
![w058](img/validation_058.png)

The figures show the counts of Claude and Gemini. All four columns of this table are the same.

| Card | What | Claude, yes per state (of 3) | Gemini, yes per state (of 3) | Codex A, yes per state (of 3) | Codex B, yes per state (of 3) |
|---|---|---|---|---|---|
| T306, T343, T058 | known-text window, reading face (gate) | 3, 3, 3, 3 each | 3, 3, 3, 3 each | 3, 3, 3, 3 each | 3, 3, 3, 3 each |
| T306q, T343q, T058q | moved a quarter window right (about 75% shared with its pair, reported only) | 3, 3, 3, 3 each | 3, 3, 3, 3 each | 3, 3, 3, 3 each | 3, 3, 3, 3 each |
| K306, K343, K058 | the same window, other face (gate) | 0, 0, 0, 0 each | 0, 0, 0, 0 each | 0, 0, 0, 0 each | 0, 0, 0, 0 each |
| P306, P343, P058 | phases shuffled (gate) | 0, 0, 0, 0 each | 0, 0, 0, 0 each | 0, 0, 0, 0 each | 0, 0, 0, 0 each |
| B306, B343, B058 | 36 px blocks shuffled (gate) | 0, 0, 0, 0 each | 0, 0, 0, 0 each | 0, 0, 0, 0 each | 0, 0, 0, 0 each |
| N058, N058o | w058 window with no label pixels, both faces (gate) | 0, 0, 0, 0 each | 0, 0, 0, 0 each | 0, 0, 0, 0 each | 0, 0, 0, 0 each |

Every backend called 3 of 3 known windows and kept 11 of 11 blank or shuffled cards quiet, and so did both Codex
accounts. In answers that is 72 of 72 yes on text cards and 0 of 132 on the rest, per column. Repeated answers on one
card are not independent, so we give no interval.

## Grid check

Each of the six maps is cut into a full grid of windows, half a window apart. That gives 28 targets. The pack adds 2
known lines and 2 other faces as gates. The truth of each window was written before any vote (`evidence/specs/search.truth.json`).
The pack was VALID in all four columns.

| Windows | Count | Claude CALLED | Gemini CALLED | Codex A CALLED | Codex B CALLED |
|---|---|---|---|---|---|
| text (on the known window, or with at least 1% label pixels) | 10 | 10 | 10 | 10 | 10 |
| same face, no label pixels (w058 only) | 2 | 0 | 0 | 0 | 0 |
| same face, partial (under 1% label pixels, w058) | 2 | 0 | 0 | 0 (1 UNDECIDED) | 0 (1 UNDECIDED) |
| other face | 14 | 0 | 0 | 0 | 0 |

No blank or partial window was called. The partial window `s058r_0100` was UNDECIDED on both Codex accounts, with 3 yes
of 8 on each (0, 1, 1, 1 and 1, 1, 0, 1 per state). Claude and Gemini kept it quiet. Codex gave stray "no" answers on
text windows too: 3 through account A and 2 through account B. All of those windows were still CALLED. Claude gave 2 stray "no" answers on text windows (1 of 2 in
one state each). Both windows were still CALLED.

![w058 grid](img/grid_058.png)
![w058 other face](img/grid_058o.png)

This is a grid check on small published surfaces, whose windows overlap the validation windows. It is not a search
of a scroll and gives no search recall.

## Beside ScrollRank

ScrollRank (MIT) ranks windows by how much they look like writing. We ran it with its default settings (about 15 mm
square windows) on the same six maps (`evidence/scrollrank_check.py`, rows in `evidence/scrollrank/`).

| Scroll | Windows, both faces | Text windows | Best rank of a text window | Other-face windows ranked above every text window |
|---|---|---|---|---|
| 306B | 20 | 9 | 2 | 1 (its top window, score 0.372 against 0.310) |
| 343 | 8 | 4 | 1 | 0 |
| 1447 w058 | 86 | 23 | 1 | 0 |

Within each reading face, ScrollRank put a text window first on all three maps. Pooled over both faces of 306B, its
top window was on the other face. The blindline grid covers that whole face, and every backend judged all its windows
quiet (`s306o_0000`, `s306o_0001`, and the gate R306). The
validation gate K306 on that face was quiet too. The two tools do different jobs: ScrollRank orders many windows cheaply, and blindline
checks the top of that order under controls. blindline ships no ranker of its own and reads ScrollRank's
`windows.json` (`blindline from-scrollrank`).

## Earlier work (separate, not pooled)

Before this repository, we ran the same card and prompt in our own lab. That work used a different backend, `gpt-6.3-astra` at
effort high through the Codex CLI. Its maps came from two other ink models (TRACE × v8c), on the 306B and 343 known
windows only.

| | Account A | Account B |
|---|---|---|
| 343 line, 10 runs × 20 answers | 200 of 200 | 72 of 200 |
| 306B line | 200 of 200 | 150 of 200 |
| Other faces and shuffles of both lines | 0 of 640 | 0 of 640 |
| Second part, account A only: 306B, 306B shifted, 343 | 600 of 600 | |
| Second part: other faces | 0 of 400 | |

Both accounts ran the same model name and settings, in the same hours, on the same card files. We do not know why
they differ. The lesson for users: run the known-line controls on your own setup before you trust any result.

On the public cards above, the same two accounts gave the same verdict on every card. Those cards come from another ink
model, so this does not explain the gap. It also leaves open whether the controls of these packs would catch it.

## Votes used

| Pack | Claude | Gemini | Codex A | Codex B |
|---|---|---|---|---|
| smoke (outside results) | 2 | 2 | 1 | 1 |
| validation, 17 cards × 4 states × 3 | 204 | 204 | 204 | 204 |
| grid check, 32 cards × 4 states × 2 | 256 | 256 | 256 | 256 |
| **total answers** | **462** | **462** | **461** | **461** |

The PHerc0211 test used 1,224 answers of each of its two judges, and the five scans 480 answers of Claude.
The flat-blank test used 1,500 answers of each judge: 1,128 in the main pack and 372 in the second row. Three Gemini attempts gave no answer and were repeated.

Every Codex call gave an answer on its first attempt. The Codex journals hold the whole raw reply of each call. The
Claude and Gemini journals kept only the last 300 characters.

Gemini also made 2 attempts that gave no answer, both retried: one CLI error, and one answer discarded because the
model ran a shell command beside its read of the card. Before any counted vote, two launches failed on tool bugs. They wrote no answers and
are described in NOTES.md.

## Recount it yourself

```sh
python evidence/check_hashes.py                      # every frozen hash
python evidence/recount.py evidence/keys/validation.key.json evidence/votes/validation-C.jsonl 3
python evidence/recount.py evidence/keys/search.key.json evidence/votes/search-G.jsonl 2
python evidence/recount.py evidence/keys/validation.key.json evidence/votes/validation-codexA.jsonl 3
python evidence/recount.py evidence/keys/search.key.json evidence/votes/search-codexB.jsonl 2
python evidence/pherc0211/score.py C                 # the PHerc0211 test; G for Gemini
python evidence/flat/score.py evidence/keys/flat.key.json evidence/specs/flat.groups.json evidence/votes/flat-C.jsonl
```

The recount needs the votes and the key, and the flat test also needs its groups file. All of them are in the repository. The card files are derived scroll images (CC BY-NC 4.0) and are not in
the repository. Rebuilding them needs the maps, which are not bundled either. A rebuilt pack would also get new
random card names.
