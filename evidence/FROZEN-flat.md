# Frozen packs of the flat-blank test

Each pack's hash was pushed before its first vote. [RULE-flat.md](RULE-flat.md) names the cards.

| Pack | Spec file SHA-256 | Pack hash |
|---|---|---|
| `flat`, 94 cards | `bfc0bd9453de36fe57d77ba3cdcedfa0acab4fc9ff154aa4bf0de3fbdd105e25` | `a109a6f1d368088948af93b737a69393add85fd9be2ebe206f11d03a112e1be8` |
| `flat-second`, 31 cards | `eb9fa2a0aa38e9068abcfb728f32d9fe301264bb84abda70c405796ae1aeaec8` | `63d77e533c514403675498b798317134bd6ccfb717fce3afbe8605cb29e8b538` |

- No card was dropped, and nobody looked at a map or a card before the votes.
- The first map was made by a slower version of `make_maps.py`. We made it again with the final version, and the two are identical.

## Votes

The vote files hold every yes and no, the confidence and the model that answered. They were pushed before any key was opened, without the judges'
notes. To leave out only the notes on w047 to w094 would have shown which cards those are. SHA-256 of the full files:

| Votes | Full file |
|---|---|
| `flat-C` (Claude) | `559c6b74075f2e2fa5ec7efb3fc3c2be5e82e33a536c8d00f03afd882b454669` |
| `flat-G` (Gemini) | `f3ed72e8fe60c9417ab5ccd807588ea2a7ae2afc40070ed7e5db51b02eccb4e5` |
| `flat-second-C` (Claude) | `ee4fdf62e1b0302ac2795bb44ec06e9ec3cc03503773cdb6be9196dee2f69643` |
| `flat-second-G` (Gemini) | `c2f57ea97cb5f3de0d89193f6942423f82e29349edbab635aa224fedbf0875f6` |
