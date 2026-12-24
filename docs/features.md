# What B3 may see

The exact inputs of every B3 model, and what none of them may touch (MMA13, D162). `fish_research.features` is
the one place these inputs are built (§7).

In short:

- **An input must be something the player could have known at that moment.** That is their own hand,
  what the table was shown so far, and anything worked out from those two alone.
- **The hand-blind head gets what the table was shown, and nothing from the hand.**
- **Nothing later than the moment counts, even indirectly.** How long the game will be, who wins, and
  how it is padded in a batch are all the future.
- **Nothing says who the players are,** or that a game belongs to any particular set.

## 1. The moment

| Prediction | Made | Sees events | Sees waits ([timing.md](timing.md)) |
|---|---|---|---|
| a seat's belief (RQ1, H2d) | just after event n | 0 to n | those of events 0 to n |
| an ask or an after-call choice | before event n | 0 to n − 1 | those of events 0 to n − 1 |
| a call's assignment | after the caller and set are shown, before event n | 0 to n − 1, the caller, the set | those of events 0 to n − 1, and the wait before this call |

A press that lost its window is not an action any model scores: nobody saw it, so it revealed nothing.

## 2. Allowed inputs

**What the table was shown** (`public`), all of it from the numbered events and the rules:

| Input | Notes |
|---|---|
| every event so far: asks and answers, calls with the set, the assignment and the true holders, choices | an assignment that timed out is shown as missing |
| hand sizes, scored sets and who scored them, whose turn it is, run-out | all follow from the events |
| cards whose place is public | by Layer 1 from the public view |
| Layer 1 and Layer 2 from the public view | the possible holders and exact chances for an outsider |
| public waits, and whether a timer ended the event | B3 and the placebo only |
| how many events there have been | never how many there will be |

**What the seat adds** (`own`): its hand now, and Layer 1 and Layer 2 from its own view. Its earlier
hands follow from its hand now and the events.

**Seats and cards may be renumbered**, so that the seat predicting is always seat 0. Renumbering beyond
that, to make extra training data, is MMA11's question.

**Anything computed only from allowed inputs is allowed.** So B3 may be handed B2's exact chances. That
makes it harder for B3 to fall behind B2 by miscounting, and leaves the gain meaning what it did: what
play adds to the rules.

## 3. Each model

| Model | `public` | `own` | Waits |
|---|---|---|---|
| B3, belief head | yes | the observer's | yes |
| B3, policy head | yes | the acting seat's | earlier ones |
| B3-no-time, both heads | yes | as B3 | none |
| hand-blind head (H2a, D160) | yes | no: the hand only rules out illegal asks, after scoring | earlier ones |
| placebo B3 (H1c) | yes | as B3 | drawn at random (below) |
| B2 | yes | the observer's | none |

- **The hand-blind head is a separate model.** Layer 1 and Layer 2 reach it from the public view only.
  The list of legal asks is never an input, since it gives most of the hand away. Its training targets,
  helper targets included, are the asks made and things the table was shown.
- **Leakage swaps the hand, so everything built from the hand must be rebuilt.** The policy head is
  scored on the true hand and on other hands that fit what the table was shown. For each, the hand,
  its Layer 1 and Layer 2, and its legal asks are all computed again. Reusing any of them from the true
  hand would mix two hands in one input.
- **Pretraining games have no waits**, since bots' times are not behaviour. They are marked missing,
  as a bot's wait is in the corpus. So B3 and B3-no-time can share the same pretrained weights and part
  only at fine-tuning, which makes H1d's comparison closer.
- **The placebo's waits are drawn from the training split of the frozen export.** D144 says "the frozen
  export". Drawing from all of it would let the test sets shape a model, which D141 forbids.

## 4. Never an input

Every field of a record, by where it sits. Scoring and bookkeeping may read them. A model may not.

| Field | Why not |
|---|---|
| `seed` | it is the deal, and every hidden draw: priority orders, tie-breaks, bots' waits |
| `outcome`, `winner`, the number of actions or events | the future |
| the raw `actions` list | it holds hidden actions: lost presses, who opened a window, each vote |
| `ruleset`, `action_encoding`, `corpus`, `synthetic` | the same for every game used, or they tell people from bots |
| `game`: `id`, `month`, `completion`, `matchmaking`, `cohort_table`, `server_commit`, `protocol_version`, `bot_delays` | the future, or which set or period the game is from |
| `seats`: `person`, `cohort`, `note`, `consent` | who the player is; the note answer also comes after the game |
| `seats`: `agent`, `memory`, `k` | which bot it is: a synthetic game would give its players away |
| `times` | only through `public_waits` |
| `causes` | who really pressed, and which timer; `public_waits` passes on what was shown |
| `log`: `rtt`, `rejected`, `connection`, `bot_delay`, `handover` | never shown to the table, but for bots' seats |
| other hands, before they are revealed | the answer |

Three less obvious ones:

- **How a call came about** (`CallEvent.source`). Synthetic games have calls made straight from a turn
  and corpus games do not, so it tells people from bots. Run-out is given instead.
- **Which seats bots hold.** The table is shown this, but it is constant in the sets B3 trains on:
  always six bots, then none. A bot's missing waits show it where it matters, in RQ1's handover
  sensitivity set.
- **A player's own hidden actions**, such as their earlier votes. They know them, but no other hand in
  the leakage average could have them, so they would break the comparison.

**One game at a time.** Nothing carries over between games: no memory, no player average, no pseudonym.
B3 can still learn a player's pace within a game ([timing.md](timing.md) §7).

## 5. Outside the inputs

These can leak just as well:

- **Fitted constants** (scaling a wait, bins, vocabularies) come from training data only.
- **Batches.** Padding and masks must not depend on events after the moment. Statistics shared across
  a batch are not used at scoring.
- **Targets.** The true holders are the belief head's target, never an input.

## 6. Same cards for every model

B2, B3, B3-no-time and the placebo are scored on the same list: for each seat, every card in play that
it does not hold and whose place is not public. A model that gives no answer on a card is a fault to
fix, not a card to drop.

Beliefs are scored just after every event, and not at the deal ([analysis-config.md](analysis-config.md)
§5).

## 7. How it is enforced

`fish_research.features` first reduces a game to a `Table`: the numbered events, whose turn followed
each, and the public waits. `inputs` then takes a table, how many of its events have been seen, and at
most one hand. It is never given a game, a state or a record, so a hidden field cannot reach a model by
accident. Hands come out of a game separately, as targets and as each seat's own hand. Every B3 model
must take its inputs from here (T5.5).

| For | Call |
|---|---|
| a belief just after event n | `inputs(table, n + 1, seat, hand)` |
| predicting event n's ask or choice | `inputs(table, n, seat, hand)` |
| predicting event n's assignment | `inputs(table, n, caller, hand, assigning=True)` |
| leakage | the same with each other hand |
| the hand-blind head | the same with `None` for the hand; `legal_asks` masks its output |
| B3-no-time | `without_waits(table)` first |
| the current-wait gain, and hiding waits in training | `hide_waits(table, events)` first |
| the placebo | `with_waits(table, drawn)` first |

`test_features.py` checks, on random games:

- **The inputs are right:** hand sizes, scores, the turn, Layers 1 and 2, the legal asks and the scored
  cards equal the engine's own.
- **Nothing later matters:** stopping the game at the moment, or continuing it with another game's
  events, changes nothing. An assignment, its result and its time can be changed without moving the
  inputs that predict it.
- **Nothing hidden matters:** the game is played again from another deal in which the seat sees the
  same, and the inputs are identical. The players, their notes, the game's set, date and connection
  data are changed, and presses that lost are removed, with no effect.
- **A swapped hand is whole:** the inputs for another hand equal those of a game where it was real.
- **This page is complete:** a field added to a record fails the test until §4 covers it.
