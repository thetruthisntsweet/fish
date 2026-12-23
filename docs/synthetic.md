# The synthetic set

Bot-only games for pretraining B3, the H1c placebo, sanity checks and RQ3 (T5.4). No person is
in any of them. They are played under environment mechanics, so they are not corpus records
([corpus.md](corpus.md) §6) and have a format of their own. `fish_research.synthetic` writes and
reads it.

## 1. The record (`fish-synthetic-v1`)

One game is the game record of [determinism.md](determinism.md) §8 with two more fields:

| Field | Meaning |
|---|---|
| `synthetic` | `"fish-synthetic-v1"` |
| `seats` | six entries, seat 0 first: `agent` (`b0-v1`, `b1-v1` or `b2-v1`), `memory` (`full`, `last-k` or `none`) and `k` (for `last-k`), as a bot's seat in the corpus |
| `ruleset`, `action_encoding`, `seed`, `outcome`, `winner`, `actions` | the game record; `outcome` is `finished`, or `unfinished` for a game stopped at 1,000 asks (R.8.2), which has no winner |

B0 looks at nothing but its legal actions, so its memory is always `none`. Each bot then has
one name.

**What is left out, and why.** Nothing is stored that the rest of the record decides:

- **Which bots beat which, beliefs, hands and features** all follow from replaying the game.
- **Times.** A bot in the environment has none. The placebo's B0 games are given people's
  response times from the frozen export, after withdrawal closes (D144). They will go in a
  separate file that names these games, so the games never change.
- **Whether a game is for training or validation**, which follows from its seed.

A change of shape or meaning needs a new name.

## 2. What is checked

`read_record` checks every field, refuses keys it does not know, replays the game through the
rules engine, and refuses a game that is not over or has a timeout in it.

That shows the game is legal, not that these bots played it. Every agent draws only from its
game's seed, so the seed and the seats decide every action. `remake` plays the game again from
those alone and refuses the record unless every action is the same. Changing a bot without
giving it a new name would show up here.

## 3. Files

A file is gzipped JSON Lines, one game a line, as compact JSON with sorted keys, so equal games
are equal bytes. `write_games` writes one under a temporary name and renames it when it is
complete, so a stopped run never leaves a file that looks whole. `read_games` names the first
line that does not read.

A file is identified by the SHA-256 of its **uncompressed** bytes (`content_digest`), which is
the same on every machine. Compressed bytes depend on the compressor's version.

Sizes from eight games of six of the same bot, on a 2-core Linux machine:

| Bots | KB a game | Bytes a game, gzipped | Milliseconds to read and replay |
|---|---|---|---|
| B0 | 10 | 299 | 3 |
| B1, full memory | 31 | 642 | 9 |
| B2, full memory | 28 | 579 | 9 |
| B1, last-8 (many unfinished) | 150 | 1,886 | 46 |

## 4. Checks

`test_synthetic.py`: a mixed table's game reads back, and is the
game its six agents play when seated by hand; one record's bytes are frozen; every field
is refused when malformed; a legal game attributed to the wrong bots is read but not remade; the
same games give the same file; a stopped run leaves none.
