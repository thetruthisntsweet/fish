# The synthetic set

Bot-only games for pretraining B3, the H1c placebo, sanity checks and RQ3 (T5.4). No person is
in any of them. They are played under environment mechanics, so they are not corpus records
([corpus.md](corpus.md) §6) and have a format of their own. `fish_research.synthetic` writes and
reads it. The set was made on 23 December 2026: 225,000 games (§5).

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
- **Whether a game is for training or validation**, which follows from its seed (§2).

A change of shape or meaning needs a new name.

## 2. The mix (`fish-mix-v1`, D159)

`fish_research.mix` says which bots play which game. The set has seven parts, each with a range
of a billion seeds to itself. Its games are the first seeds of its range, so a game's seed says
which part it is in and who sat where.

| Part | Seats | First seed | Games |
|---|---|---|---|
| `mixed-train` | drawn | 10,000,000,000 | 100,000 |
| `mixed-validation` | drawn | 11,000,000,000 | 5,000 |
| `placebo-train` | six B0s | 12,000,000,000 | 100,000 |
| `placebo-validation` | six B0s | 13,000,000,000 | 5,000 |
| `placebo-test` | six B0s | 14,000,000,000 | 5,000 |
| `b1-self` | six full-memory B1s | 15,000,000,000 | 5,000 |
| `b2-self` | six full-memory B2s | 16,000,000,000 | 5,000 |

**A drawn seat** is B0 one time in ten. Otherwise it is B1 or B2 with full, last-24 or last-8
memory, the six equally likely. Every seat is drawn on its own, so partners differ too. The draw
has its own generator, seeded by SHA-256 of `fish-mix-v1` and the game's seed, and shares nothing
with the deal or the bots' choices.

**Seeds.** Every script, test and evaluation before this used seeds below 8,000,000, so no
deal is shared with them or between parts. Website games draw their seeds from all 2⁶⁴, so
sharing a deal with one is possible but negligibly likely.

**Growing it.** A part grows by raising its number of games. The games already made do not
change. Any other change needs a new name.

**Why this mix.** Candidates were played on 23 December, 40 games each for the first four rows
and 200 for the rest, with other seeds:

| Table | Finished | Mean asks | Asks made locked | Wrong calls |
|---|---|---|---|---|
| six B1s, full memory | 40 of 40 | 131 | 0% | |
| six B2s, full memory | 40 of 40 | 101 | 1% | |
| six B1s, last-24 | 40 of 40 | 171 | 1% | |
| six B1s, last-8 | 21 of 40 | 631 | 37% | |
| drawn, no B0 | 196 of 200 | 152 | 3.6% | 1% |
| drawn, 5% B0 | 196 of 200 | 141 | 1.4% | 11% |
| **drawn, 10% B0** | 197 of 200 | 124 | 1.4% | 17% |
| drawn, 20% B0 | 199 of 200 | 102 | 1.0% | 34% |

- **Drawn seats, not tables of one bot.** Six forgetful bots stall in the lock
  ([dy1.md](dy1.md)), where no ask can hit, and would fill training with stuck games. At a mixed
  table the same bots nearly always finish.
- **Some B0.** B1 and B2 choose only calls they can prove, so without B0 almost no call is wrong,
  and people do make wrong calls. One seat in ten leaves just over half the games with no B0.
  The share has not been matched to how often people are wrong.
- **100,000 games** is a guess at more than B3 needs. T5.5 trains on parts of it and reports where
  more games stop helping.

## 3. What is checked

`read_record` checks every field, refuses keys it does not know, replays the game through the
rules engine, and refuses a game that is not over or has a timeout in it.

That shows the game is legal, not that these bots played it. Every agent draws only from its
game's seed, so the seed and the seats decide every action. `remake` plays the game again from
those alone and refuses the record unless every action is the same. Changing a bot without
giving it a new name would show up here.

## 4. Files

A file is gzipped JSON Lines, one game a line, as compact JSON with sorted keys, so equal games
are equal bytes. `write_games` writes one under a temporary name and renames it when it is
complete, so a stopped run never leaves a file that looks whole. `read_games` names the first
line that does not read.

A file is identified by the SHA-256 of its **uncompressed** bytes (`content_digest`), which is
the same on every machine. Compressed bytes depend on the compressor's version.

**The set on disk.** `scripts/make_synthetic.py` makes every part in files of 250 games
(`mixed-train-00000.jsonl.gz`), in seed order:

```
uv run python scripts/make_synthetic.py --out ~/fish-synthetic
```

1. **Playing.** Files are made side by side, one to a process. A file already there is kept, so a
   stopped run goes on when the same command is run again, losing only the files under way. Two
   runs cannot use one folder at once.
2. **Checking.** Every file is then read back from disk. Every game is replayed, and must have the
   seed that belongs in its place and the bots the mix gives it. One game in 100 is played again by
   its bots and compared.
3. **The manifest.** `manifest.json` lists every file with its games, finishes, asks and content
   digest, and the versions of the record, mix, ruleset and action encoding. It says nothing about
   the machine or the run, so **its SHA-256 names the whole set**, and the same command gives the
   same one anywhere. No manifest is written if any file fails.

`times.jsonl` keeps how long each file took to play. It is the only file that differs from run to
run, besides the compressed bytes.

`fish_research.synthetic_set.load(directory, part, games)` reads a part back in seed order. It
refuses a file whose digest is not the manifest's, and a manifest made for other versions.

Sizes from eight games of six of the same bot, on a 2-core Linux machine:

| Bots | KB a game | Bytes a game, gzipped | Milliseconds to read and replay |
|---|---|---|---|
| B0 | 10 | 299 | 3 |
| B1, full memory | 31 | 642 | 9 |
| B2, full memory | 28 | 579 | 9 |
| B1, last-8 (many unfinished) | 150 | 1,886 | 46 |

## 5. The set

Made on 23 December 2026 on an M5 MacBook Pro with 10 processes. Every game was replayed and
checked, and one in 100 was played again by its bots, with no failure. Its manifest is
[synthetic-manifest.json](synthetic-manifest.json), with SHA-256

`c6980ef0e34271127402e7467bf44e639494886d177dd4bdc7e4fa6cd601626c`.

| Part | Games | Unfinished | Asks | Mean asks | MB on disk | Core-seconds a game |
|---|---|---|---|---|---|---|
| `mixed-train` | 100,000 | 637 | 12,023,372 | 120.2 | 59.7 | 1.078 |
| `mixed-validation` | 5,000 | 35 | 605,237 | 121.0 | 3.0 | 1.110 |
| `placebo-train` | 100,000 | 0 | 3,669,826 | 36.7 | 25.4 | 0.007 |
| `placebo-validation` | 5,000 | 0 | 182,251 | 36.5 | 1.3 | 0.007 |
| `placebo-test` | 5,000 | 0 | 185,150 | 37.0 | 1.3 | 0.007 |
| `b1-self` | 5,000 | 0 | 646,181 | 129.2 | 3.2 | 0.895 |
| `b2-self` | 5,000 | 0 | 514,862 | 103.0 | 2.4 | 1.056 |

- **Cost.** 34.4 core-hours of play, so about 3.4 hours on 10 cores and about nine mixed games a
  second, and 96 MB. Growing `mixed-train` costs 0.3 core-hours and 0.6 MB for every 1,000 games.
- **The same on another machine.** Nine files, at least one from each part, were made again on a
  2-core Linux machine and had the same digests.
- **Using it.** `require_set(directory)` refuses a folder that does not hold this set. The games
  are not in the repository; the command in §4 makes them.

**For T5.5 to settle:**

- **Unfinished games.** 0.6% of the mixed games stop at 1,000 asks, but they hold 5% of the asks.
  RQ1's primary set has no such games. Train on them whole, cut short or not at all.
- **The placebo learns from less.** `placebo-train` has as many games as `mixed-train` but 31% of
  the asks. If the placebo B3 shows no gain, that must not be because it saw fewer decisions, so
  compare the two at equal asks as well as equal games.

## 6. Checks

`test_synthetic.py`: a mixed table's game reads back, and is the
game its six agents play when seated by hand; one record's bytes are frozen; every field
is refused when malformed; a legal game attributed to the wrong bots is read but not remade; the
same games give the same file; a stopped run leaves none.

`test_mix.py`: the table of parts; every seed is in one part or none; each bot is drawn in each
seat as often as D159 says, and seats are drawn separately; the first 1,000 draws of both mixed
parts are frozen; a game with the wrong bots is refused.

`test_synthetic_set.py`: every game of the mix is in exactly one file; the same files and manifest
come from one process or three and after a stop; a shard with games missing, extra, repeated, out
of order, from the wrong bots or relabelled is refused; a damaged file fails the run and leaves no
manifest; a file that is not the manifest's is not loaded; the manifest in this repository is the
one named in §5 and lists the whole mix; the set's first placebo file is made again with the same
digest, so a change to B0, the engine or the mix would show; another set is refused.
