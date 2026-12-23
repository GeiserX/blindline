# Evidence rule: false calls on flat papyrus

Frozen before the first vote on any card of this test. After the freeze, nothing in this file changes. A change needs a
new dated file and new cards, and its results are labelled as a second attempt.

## Question

How often does a judge call a window of flat papyrus where no text is known? In the [PHerc0211 test](RULE-0211.md) most
blank cards were oblique cuts. Only 9 were flat, and Claude called 1 of them. Nine cards are too few for a rate.

## What a blank is here

Every blank card is the **other face** of a surface: the ink model reads the same layers in reverse depth order. "Other face" means that no
text is known there. It is not proven blank. Ink can show through from the reading face, and a back can hold writing. So we
write "called", never "wrong".

## Scrolls

| Scroll | Published text | Did the ink model train on it? | Surfaces | Least papyrus in a card |
|---|---|---|---|---|
| PHerc0211 | First Letters prize, November 2026 | **No.** It is in none of the published training lists | fitted windings w047 to w094, one card each | 55% |
| PHerc1667 | about 22 columns, preprint of June 2026 | Yes | 2.399 µm volumes, at most 3 cards each | 70% |
| PHerc0139 | the title, *On Gods*, book 8 | Yes | 9.362 µm volumes, one card each | 70% |

- **Ink model:** Argus V3 rot (MIT), as in [RULE.md](RULE.md). We read the training lists of this model and of its parents, Argus V3 and Reader V3.
- **Were other faces used in training?** We found no sign of it. The card of Argus V3 says "The depth order is never flipped during
  training". For Reader V3 we have only the public code, because its exact version is not recorded.
- **Why 55% on PHerc0211:** its windings are about 9.4 mm high and a card is 14.93 mm high, so no card reaches 70%. The three
  prize-text cards from winding w034 were about 55% full, and both judges called them. The result gives the fill of these cards.
- **Three cards per surface on PHerc1667:** with two, only 23 cards fit. We had planned this step before we measured the room.
- **Left out:** PHerc0211 w058, because its other face was judged before. PHerc0139 w042 and w046, because they show the same papyrus as
  w041 and w045. PHercParis4, because its data page reserves publication until 25 June 2027. PHerc1447 and PHerc0841, because we found
  no published reading. PHerc0172, because the ink model trained on it and it has no public ink labels.
- **Data:** "Vesuvius Challenge - CT Scans of Herculaneum Papyri", Angelotti et al., from <https://scrollprize.org/data>.
- **Licences:** the scans and surface volumes are CC BY-NC 4.0 (Vesuvius Challenge open data). The meshes of w047 to w094 are CC BY 4.0, by Armando
  Gaona de Stefani (`armando-gaona/pherc0211-first-letters-free-compute`, commit `7b63279`). For
  PHerc1667 we do not use the scans under the EduceLab licence.

## Which cards

1. `flat/draw.py candidates` lists every window on a lattice of 1/8 card that has enough papyrus. On PHerc0211 it keeps the fullest height at each
   column. It reads geometry only. The list is pushed.
2. The seed is the SHA-256 of that list, so nobody chooses it. `flat/draw.py draw` shuffles the surfaces and takes a random window from
   each in turn: 24 cards per scroll, 72 in all.
3. A card may share at most 5% of its area with another card, a known-text window or an old card. Shared means within 50 µm in 3D.
4. The drawn cards are pushed before any map is made. No card is replaced after that.

- Candidate list: `flat/candidates.json`, 12,278 windows, SHA-256 `a1be03d5898526608cb94ec0f1e2d80baedbeef6caea2c889d2ea83067fb697c`.
- Cards: `flat/cards.json`, SHA-256 `c447b14e5ea3125770bcacbf3ad91302b21d2c8582f280531a95b25645af4166`.
- Known-text windows: `flat/text_windows.json`, SHA-256 `d9a25b5dc6d2d7bdd0f680636f2646a8fba80a502592583f3ec2391917204ab7`.

| Scroll | Cards | Surfaces | Papyrus in a card: least, middle, most |
|---|---|---|---|
| PHerc0211 | 24 | 24 | 55%, 61%, 66% |
| PHerc1667 | 24 | 13 | 72%, 86%, 100% |
| PHerc0139 | 24 | 24 | 71%, 95%, 100% |

## Which face is the other face

- **PHerc1667 and PHerc0139:** the ink model runs in both depth orders on surfaces with public ink labels. The order that agrees better with
  the labels is the reading face. If the two AUC values differ by less than 0.15, the scroll is left out. The table below has the result. On every other surface of the
  two scrolls the normals point to the same side as on the labelled ones.
- **PHerc0211:** there are no labels on w047 to w094, so geometry decides. The normals must point to the same side of the scroll as on
  winding w034, whose reading face is known. We make no map of the reading face of w047 to w094.
  Result: the normals point away from the scroll centre on w034 and on all 48 windings, at 93% or more of the points of each. As a control,
  we read the prize surface along its normal. That map matches the published one (r = 0.954). The opposite order does not (r = 0.018).

| Scroll | Labelled surfaces | AUC, layers forward (along the normal) | AUC, layers in reverse |
|---|---|---|---|
| PHerc1667 | 6 | 0.952 | 0.536 |
| PHerc0139 | 5 | 0.975 | 0.506 |

The smallest gap on one surface is 0.215 (w029 of PHerc1667). So the other face is the reverse order on all three scrolls.

The PHerc1667 volumes are 2.4 µm deep per layer. We pool them to about 9.6 µm in depth before the ink model reads them, as its code asks.

## Known text

Each scroll has 3 windows of known text on the reading face, and the same 3 windows on the other face.

- PHerc1667 and PHerc0139: the windows with the highest share of public ink labels, one per surface. On PHerc0139 the title surface is one of them.
- PHerc0211: the centre windows of the prize surface, w034 and w032. They show one written area, not three.

**A scroll's blanks count for a judge only if it calls at least 2 of the 3 text windows of that scroll.** If not, we report
the blanks and do not count them. The text windows of PHerc1667 and PHerc0139 can come from training surfaces, so they are easy.
They show that the judge works on that scroll, not that it finds faint text.

## Instrument

Prompt, card, states and calls are those of [RULE-0211.md](RULE-0211.md): 4 states, K = 3, CALLED when at least 2 states have 3 of 3 yes. The
judges are `claude-opus-5-6` and `gemini-4-neon-medium`. The gate cards are `G306`, `R306`, `G343` and `R343`. If a gate fails, there is no reading
and no second run. No prompt changes after a result.

Each judge uses one account for the whole test, the same as in the PHerc0211 test. We chose it before any vote. If its quota window
closes, the run goes on later on the same account. No answer is repeated for that reason.

| Pack | Cards | Answers per judge |
|---|---|---|
| `flat`: 4 gates, 9 text windows, their 9 other faces, 72 blanks | 94 | 1,128 |
| `flat-second`: 4 gates, 3 text windows, 24 blanks | 31 | 372 |

## Bars, for each judge

- **Bar A:** at most 5% of all counted blanks are CALLED. That is 3 of 72.
- **Bar B:** at most 1 of the 24 blanks on PHerc0211 is CALLED, so the seen scrolls cannot hide a miss on the unseen one.
- A judge passes only with both. If PHerc0211 does not count, there is no pass.
- UNDECIDED is neither a call nor quiet. We print it beside the calls.

| True rate of calls | Chance to pass bar A | Chance to pass bar B |
|---|---|---|
| 2% | 94% | 92% |
| 5% | 51% | 66% |
| 10% | 6% | 29% |

**A pass does not show a rate under 5%.** With 3 of 72, the exact 95% interval is 0.9% to 11.7%. With 0 of 24, it is 0% to 14.2%. The
numbers treat the cards as independent, which they are not quite.

## What we print

- PHerc0211 first, then each seen scroll, the seen scrolls together, and all. Each row has the exact 95% interval.
- The same with all cards of one surface as one group.
- All 72 cards, also when a scroll does not count.
- The other faces of the text windows, in their own row without a bar.
- The 9 old flat cards (Claude 1 of 9, Gemini 0 of 9), in their own row. They are never added to the new ones.

## Second row: the same windows, another ink model

Claude's old call on a flat card was on a map of the Studio ink model. So we also judge the same 24 windows of PHerc0211 on maps of
that model, in the pack `flat-second`, after the votes of the first pack are pushed.

- It has no bar, and it is never added to the 72 or to the old 9.
- It counts only if the judge calls at least 2 of its 3 text windows on Studio maps. If not, we report it and do not count it.
- The README shows it beside the main result, good or bad, with the calls, the undecided cards and the exact interval.

## What we write after a miss

- **Bar A:** "[Judge] called [x] of [n] other faces of flat papyrus ([r]%, exact 95% interval [a] to [b]). Our bar was 5%, so it failed. On
  maps like these, a CALLED window from this judge is not worth a person's time without another check."
- **Bar B only:** "[Judge] met the bar over all [n] cards, but called [x] of 24 on PHerc0211, the only scroll here that the ink model had not
  seen. We count this as a failure. Expect more calls on a new scroll than the total suggests."
- **Known text missed:** "[Judge] did not call the known text of [scroll], so its quiet blanks there prove nothing."
- **A gate fails:** "[Judge] failed its own controls. This test gives no reading for it."

With every result: "Two thirds of these cards come from scrolls that the ink model was trained on, and the rest from one unseen
scroll. The rate on another new scroll can be higher."

## Order

1. This rule, the scripts in `flat/`, the candidate list and the drawn cards are pushed.
2. The specs and the pack hashes are pushed.
3. The votes of `flat` are pushed. Only then does its key open. The same holds for `flat-second`.
4. We publish the result whatever it is.

For the cards from w047 to w094 we publish positions, counts, yes and no votes, and the SHA-256 of the full vote file. We keep back their
images and the judges' notes, because the contents of these windings are outside this test.

## What we knew before

- Claude called 1 of 9 flat other faces in the PHerc0211 test, on a map of the Studio model. Gemini called none.
- Both judges called the prize text of PHerc0211 on a map of Argus V3, the parent of the model used here.
- Public tests of Argus V3 found almost no agreement between other-face maps and ink labels on PHerc0841 (AUC 0.512). So we expect few calls.
- We have made no map of any of the 72 windows for this test, and we have looked at none. The direction check ran the model in both orders on one window of
  each labelled surface. It printed only the AUC values. Cards on those surfaces can overlap these windows.

## Scripts, in order

`snap_windings.py` (fits w032 to w094 to the public surface prediction), `geometry.py` (papyrus mask and positions), `labels.py` and
`text_windows.py` (known-text windows), `direction.py`, `side.py` and `control.py` (which face), `draw.py`, `make_maps.py`, `make_specs.py`,
`score.py`. The model code comes from `ScrollPrize/villa`, commit `adbc99a`. `ink.py` replaces only its file reading and its input normalisation. As a check, the
plain Argus V3 model run this way gives r = 1.000 with its published map of the prize surface.
