# Frozen PHerc0211 packs

Each pack's hash was pushed before its first vote. [RULE-0211.md](RULE-0211.md) names the cards. The first part was built and
judged while the maps of the later cuts were still being made, so the two packs were frozen one after the other. The first
part uses only the first four usable cuts by number.

| Part | Spec file SHA-256 | Pack hash |
|---|---|---|
| `0211-pilot`, 13 cards | `70040f037b60aef373f65934e7377125d6fefef2db08975f038e366f5f88ca3c` | `bbef5f4a2704036c714f0cd560614d630e000417546ba3165ab67d9b8edd34ad` |
| `0211-main`, 89 cards | `eeb87b75642537a4508abf771bc691b3e0e6b4649d16d53b7e98c6e7bf7ce9fd` | `e4b0fe3d08c8e46a7a860e6dae00cb7d45cb701b26fd3c06078e36e2ffc8342b` |

Both parts together hold 11 text cards and 65 blank cards: 50 oblique cuts, 9 other faces and 6 shuffles. So the false-call
bar allows at most 3 CALLED blank cards.

## Before the first vote on the main part

- **50 of 72 cuts are used.** The other 22 are in [0211.dropped-cuts.json](specs/0211.dropped-cuts.json), each with its reason.
  Twenty-one have no hole-free window, or no room for a second one on the same winding. One has a sheet crossing of 0.748 mm,
  over the limit of 0.7 mm. The cuts used have crossings of 0.35 to 0.65 mm. No map and no card was looked at for this.
- **The five cards of the line-two surface needed a new setting.** blindline drops a card when less than 30% of its area is
  mapped. These cards have 29%, so the first build of this pack dropped them. The rule names them and says that most of each
  card is black, so we added `min_share` to the spec for these five cards and built the pack again. The first build was never
  judged. The rule did not change.
- By then the result of the first part was public: both judges VALID, both prize cards CALLED, no blank card called.
