# Evidence rule, added backend: Codex, on two accounts

Written on 2026-12-22, before the first counted vote of this backend. After that vote, nothing in this file changes.
[RULE.md](RULE.md) stays as it was. This file adds one backend to it.

## What was already known

- **The keys were public.** The keys, votes and scores of both packs were in this public repository before any vote
  of this backend. Nobody could keep them unread. The judge sees only the card and the prompt: each call is a fresh
  session in an empty folder, with the card attached.
- **The results of the first two backends were known.** Claude and Gemini had passed both packs. We added this backend
  after that, so it was not part of the plan in RULE.md.
- **We expected that the two accounts could differ.** In our earlier lab work, the same model name and settings, run
  through two accounts in the same hours, gave 200/200 and 72/200 on one known line. We do not know why.

## Question

Does the same model name, run with the same settings through two accounts, give the same result on the public cards?
If it does not, do the controls of the pack catch it?

## Arms

| | Arm A | Arm B |
|---|---|---|
| Account | account A of our earlier lab work | account B of our earlier lab work |
| Model asked for | `gpt-6.3-astra` | `gpt-6.3-astra` |
| Reasoning effort | high | high |
| Client | Codex CLI 0.177.4, `examples/cli_judges/codex_cli.py` | the same |

Both arms use the same machine, prompt, card files and command. The card is attached to the message. The
adapter turns off 15 tool features of the CLI and web search. An answer after any tool call is discarded. The CLI does
not report which model answered, so the record holds the model asked for.

## Packs, K and bars

These are the packs of RULE.md, with the same card files. The hashes are checked before the first vote.

| Pack | Cards | K | Answers per arm | Pack hash |
|---|---|---|---|---|
| validation | 17 | 3 | 204 | `a22bf218ad48c4bda523246f023e524d3e4572bca1bdc614806074675abf016a` |
| search (grid check) | 32 | 2 | 256 | `d30dfbc4ce537d212f2dedf6d81c7340b0ff94d228241d76c257ebb22a84760f` |

The prompt is `blindline/prompt.txt`, SHA-256 `b2aed9faaf38b5ef933aa7e2c0a21142923f72cd0f7228bd34945ff56717e715`.
The bars are the bars of RULE.md. That is 920 counted answers in all, plus one smoke answer per arm. The smoke answer
comes from the smoke pack and is outside the results. Before each arm, one call and then eight calls at once on a
made-up noise image show that the account answers. They are not votes.

## Order

1. This file and the adapter are committed and pushed.
2. Arm A judges both packs, then arm B judges both packs.
3. The votes of both arms are committed and pushed. Only then is anything scored.

## After a failure

- **Both packs are judged in both arms, whatever the first pack shows.** RULE.md runs the search pack only on a backend
  that passed. Here nothing is scored until all votes are in, so that condition cannot apply.
- An arm passes when its validation pack is VALID. An arm that fails is reported as failed, in the same tables as the
  others. If an arm fails its validation pack, its grid check counts for nothing, even if the gates of that pack hold.
- One arm that fails does not change the result of the other arm. The two arms are never pooled.
- The prompt, cards, K and bars do not change after a vote, and no counted answer is asked again. Only a call that
  gave no answer is repeated.
- An arm stops early if its account runs low. A pack with missing answers is INCOMPLETE and gives no reading.

## Record

The journals hold the whole raw reply of every call. Private paths and account details are removed before the commit,
and [NOTES.md](NOTES.md) says how many replies that changed.
