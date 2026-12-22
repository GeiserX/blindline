# Evidence rule: two public judge backends on public scroll data

Frozen before the first counted vote. After the freeze, nothing in this file changes. A change needs a new dated file
and new cards, and its results are labelled as a second attempt.

## Question

Does the blindline judge, run through two public model backends, call known lines of writing and stay quiet on
blank and shuffled cards cut from public ink maps of three scrolls? And on a whole-map grid, which windows does it
call?

## Data

The ink maps were made by **Argus V3 rot** (MIT, https://huggingface.co/sgoutteb/argus-v3-rot), a self-distilled
fine-tune of Argus V3 (MIT, https://huggingface.co/ruiconte/argus-v3), itself a fine-tune of Reader V3 (MIT,
https://huggingface.co/domenicor046/reader-v3). The surfaces and CT come from the Vesuvius Challenge open data
(CC BY-NC 4.0). All three scans are 8.64 µm.

| Scroll, segment | Reading face of the map | Known text from | Was the ink model trained, tuned or tested on it? |
|---|---|---|---|
| PHerc0306B, the published First Letters surface | `fwd` | the published letter positions | **Seen in tuning.** Argus V3 rot was self-distilled on unlabelled renders that include 306B. Easier case, not held out. |
| PHerc0343, the published First Letters surface | `rev` | the published letter positions | **Trained.** Reader V3, the base model, was trained with PHerc0343 labels. Easier case, not held out. |
| PHerc1447 w058 | `rev` | the public ink labels of w058 | **Held out.** None of the three models was trained or tuned on PHerc1447. |
| PHerc0841 w00 | | | **Not used.** Its labelled crop is about 1,380 px wide, narrower than one card (5,616 px). |

## Instrument

- Prompt: `blindline/prompt.txt`, SHA-256 `b2aed9faaf38b5ef933aa7e2c0a21142923f72cd0f7228bd34945ff56717e715`.
- Card: a 1,728 × 5,616 px window (14.93 × 48.52 mm), reduced by area means to 288 × 936 px, grey levels rank-matched
  to the levels of card `T306` (validation pack) or `G306` (search pack). Random turn and mirror, then 4 states.
- Backend **C**: Claude `claude-opus-5-5` through the Claude Code CLI, the image attached to the message, every tool
  off (`examples/cli_judges/claude_cli.py`). An answer after any tool call is discarded.
- Backend **G**: Gemini `gemini-4-neon-medium` through the Antigravity CLI (`examples/cli_judges/antigravity_cli.py`).
  This CLI cannot attach an image, so the card is copied alone into an empty folder as `card.png`. One fixed line
  before the prompt tells the model to open it. An answer counts only if the model made exactly one tool call, and
  that call read `card.png`.
- Each CLI runs under its own account, through its own launcher.

## Packs and cards

Both specs are written by `evidence/make_specs.py` from fixed windows, with no image looked at.

**Smoke** (outside the results): `T306` and `K306` (below), state `s0`, one answer each per backend. It shows that the
image reaches the model and that the answer parses.

**Validation pack** (17 cards). For each scroll S, with its known-text window W:

| Card | Role | What |
|---|---|---|
| `TS` | green, gate | W on the reading face |
| `TSq` | green, reported | W moved right by a quarter window (1,404 px) |
| `KS` | red, gate | W on the other face |
| `PS` | red, gate | `TS` with its phases shuffled |
| `BS` | red, gate | `TS` with its 36 px blocks shuffled |

PHerc1447 w058 also has `N058` (a window with no label pixels, reading face) and `N058o` (the same window, other
face), both red, gate. W is (−28, 1978) on 306B, (267, 380) on 343 and (2592, −702) on w058. The blank window is
(432, 3510) on w058. These windows were fixed in our earlier work before this pack existed.

**Search pack** (32 cards). Each of the 6 maps (3 scrolls × 2 faces) is cut into a full grid of windows, half a
window apart, with the last row and column moved to the map edge: 28 targets. Truth, written before any vote
(`search.truth.json`):

- On a w058 reading face: **text** if at least 1% of the window's pixels are label pixels, **blank** if none,
  otherwise **partial**.
- On a 306B or 343 reading face: **text** if the window shares at least half its area with W.
- On every other face: **blank (other face)**.

The search pack also holds 4 gate cards: `G306`, `G343` (W on the reading face) and `R306`, `R343` (W on the other
face).

## Bars

K is 3 in the validation pack and 2 in the search pack. A state is a **hit** when its yes count is at least
ceil(0.8 K): 3 of 3, or 2 of 2. A card is **quiet** when no state is a hit and its total yes is at most
floor(0.1 × 4K): 1 of 12, or 0 of 8.

- **A backend passes** when its validation pack is **VALID**: every gate green is a hit in at least 3 of 4 states,
  and every gate red is quiet.
- A backend that fails is reported as failed, in the main table. Its prompt is not changed and its pack is not rerun.
- **If both backends fail, the work stops and goes to the lead before anything else runs.**
- The search pack runs only on a backend that passed. Its targets get CALLED (a hit in at least 2 states), QUIET or
  UNDECIDED, and only if its own gates hold.
- Reported, not bars: the yes rate on text cards and on blank cards, per backend, and on the search pack the number
  of text windows called and of blank windows called.

## Order and budget

1. This rule, the specs, the tools and the pack hashes are committed and pushed before the first counted vote.
2. Votes are judged and pushed. Only then is the key opened and the score run.
3. Budget, with fills, at most 1,100 answers: smoke 4; validation 17 × 4 × 3 = 204 per backend; search
   32 × 4 × 2 = 256 per backend. That is 924 if both backends pass.

## What this does not show

- Few known lines, from three scrolls; two of them are easier cases for this ink model (see the table above).
- It finds no new letters. A CALLED window is a place to look, not a reading.
- Our earlier lab numbers came from another model and backend. They stay in a separate table and are not pooled
  with these.

## Frozen values

| Item | SHA-256 |
|---|---|
| `blindline/prompt.txt` | `b2aed9faaf38b5ef933aa7e2c0a21142923f72cd0f7228bd34945ff56717e715` |
| `specs/smoke.spec.json` | `1cf3f5172574f1c07afb848951b84f400674dfd149f8d2e790627db96734c422` |
| `specs/validation.spec.json` | `b4ca56bd0fedaf10e6f8d1f1537e054bde6a71bcb92b20b4458c9ebe3844d5d1` |
| `specs/search.spec.json` | `d0820dab01fc16dd24c59dc77557a49b46fb63d55fb4579c7699441b7f9c25b6` |
| `specs/search.truth.json` | `e8094ada8538f5cea6e9ae1290d58c491a9dfa19d83f49b4f7adc080bcddc7fc` |
| smoke pack | `f422ad81346df873f2c080ac83df51cba5295359da3a2a33c97e65d49f30895b` |
| validation pack | `a22bf218ad48c4bda523246f023e524d3e4572bca1bdc614806074675abf016a` |
| search pack | `d30dfbc4ce537d212f2dedf6d81c7340b0ff94d228241d76c257ebb22a84760f` |

The pack manifests (`packs/*.pack.json`) list the SHA-256 of every card file. The keys stay unread until the votes of
their pack are pushed.
