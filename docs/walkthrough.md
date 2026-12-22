# Walkthrough

This walkthrough takes one segment from an ink map to a scored report.

## 1. What you need

- **An ink map** of the segment: one 2D image per face, bright = ink, values 0 to 1. TIFF, PNG, NPY, NPZ, Zarr and
  OME-Zarr all work. In an NPZ, `map` holds the values, `valid` the mapped pixels, and `region` = [y0, y1, x0, x1]
  places a crop on its canvas.
- **Known text** for the controls: a segment where writing is known, rendered with the same ink model. Public
  choices are the published First Letters surfaces (PHerc0306B, PHerc0343) and the labelled PHerc1447 segments.
- **A judge**: an API key in the environment, or a CLI that can see an image (see `examples/cli_judges/`).

## 2. The card

Each card shows a 14.93 × 48.52 mm window (1,728 × 5,616 px at 8.64 µm). For other scans, set `pixel_um`. The
window stays the same size in millimetres. The window is reduced by area means to 288 × 936 px. Its grey levels are then
replaced rank for rank by the levels of one reference card (`levels_from`), so no card stands out by brightness.
No-data pixels are black. Each card gets a random turn and mirror, then four states: as stored, turned by 180°,
mirrored, and flipped. Each state is a separate question.

## 3. The spec

```json
{
  "pixel_um": 8.64,
  "levels_from": "LINE",
  "maps": {
    "known":  {"path": "known_line_face.npz"},
    "knownB": {"path": "known_line_other_face.npz"},
    "mine":   {"path": "my_segment.tif", "tifxyz": "my_segment_tifxyz/"}
  },
  "cards": [
    {"name": "LINE",  "role": "green", "map": "known",  "yx": [100, 2000]},
    {"name": "OTHER", "role": "red",   "map": "knownB", "yx": [100, 2000]},
    {"name": "PHASE", "role": "red",   "map": "known",  "yx": [100, 2000], "transform": "phase"},
    {"name": "BLOCK", "role": "red",   "map": "known",  "yx": [100, 2000], "transform": "block"}
  ]
}
```

Add your targets. To cover a whole map:

```sh
blindline grid my_segment.tif --id mine > targets.json
```

Or to take the top windows of a ScrollRank run:

```sh
scrollrank score my_segment.tif --pixel-size-um 8.64 --out sr
blindline from-scrollrank sr/windows.json --id mine --top 20 > targets.json
```

Append the cards of `targets.json` to the spec's `cards`.

The controls do these jobs:

| Control | What a yes on it means |
|---|---|
| green: a known line | (a no means the judge cannot see writing at this scale today) |
| red: the other face of the line | the judge answers from layout or brightness, not from ink on this face |
| red: phase shuffle | the judge answers from texture statistics alone |
| red: block shuffle (36 px blocks) | the judge answers from letter-sized marks without rows |
| red: a blank window | the judge calls ordinary papyrus texture |

A card with less than 30% of its area mapped is dropped as void, and `key.json` lists it under `void`. To judge a low
strip on purpose, set `"min_share"` on that card.

## 4. Build, judge, score

```sh
blindline pack spec.json --pack P --key K
blindline judge P --backend anthropic --model <model> --k 3 --journal votes.jsonl
blindline score P --key K/key.json --journal votes.jsonl --k 3 --out report
```

`judge` asks K times per card and state, in a random order, one fresh call each. It writes every answer to the
journal, and a rerun fills only what is missing. Use one journal per pack and per judge: a journal with the votes of
another pack, backend, model or command is refused. The reply must be the JSON answer and nothing else. A login or
quota error stops the run. `blindline verify P` checks every card file against `P/pack.json`.

- `gemini`, `openai` and `anthropic` read `GEMINI_API_KEY`, `OPENAI_API_KEY` and `ANTHROPIC_API_KEY`.
- `command` runs any program, in an empty temporary folder. Give your script by its absolute path.
- The journal keeps the whole reply or error output of every call. Read it before you share it, because a CLI can print
  private paths or account details.

## 5. The bars

With K answers per state:

- A state is a **hit** at ceil(0.8 K) yes (3 of 3, 4 of 5).
- A card is **quiet** with no hit and at most floor(0.1 × 4K) yes in all.
- The pack is **VALID** when every gate green is a hit in at least 3 of 4 states and every gate red is quiet.
- A target is **CALLED** with hits in at least 2 states, **QUIET** when quiet, and **UNDECIDED** otherwise. A pack that
  is not VALID gives **NO READING**.

A CALLED window is a place for a person to look. It is not a reading and does not prove ink.

## 6. Keep it blind

- Do not open the key or the cards before the votes are saved. Do not change the prompt, cards or bars after a vote
  exists. If you change them, build new cards and label the result as a second attempt.
- Card files have random names and one fixed size, so nothing but the pixels reaches the judge.
- Run the controls on your own model, account and day. The README warning says why.
