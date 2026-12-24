# Changelog

Changes to the published packages, fish-rules, fish-env and fish-agents, which are released
together at one version. Versions follow [semantic versioning](https://semver.org); while the
version is 0.x, a minor release may change the interface. The rules have their own version
and changelog ([docs/rules.md](docs/rules.md), R.10), and every frozen encoding has its own
name: a change to one is never silent, and is always listed here.

## Unreleased

### fish-rules

- Canonical Ruleset v1.2 (`RULESET_VERSION = "1.2"`): R.8.8 states how website bots' delays
  are drawn after the pilot, from people's response times for the same kind of decision, by a
  delay table each game records. Play is unchanged everywhere, and in the environment
  entirely: the golden games and the replay digest differ only in the version they carry.

- The corpus record is now `fish-corpus-v2` (`fish_rules.corpus`): each person's seat carries
  `consent`, the flags it copied from that person's acceptance of the consent screen when the
  game started (the text's `version`, and `us_resident_adult`, `agrees` and
  `no_outside_communication`, all true), and a bot's seat has none; `SeatInfo.consent` reads
  it as a `SeatConsent`. `fish-corpus-v1` is retired: no game was ever recorded in it.
- Its `game` also carries `bot_delays`, the version of the bots' delay table the game was
  played with (`GameInfo.bot_delays`), so a game's bot waits follow from its seed and it.

- Relabelling cards and seats (`fish_rules.symmetry`, [docs/symmetry.md](docs/symmetry.md),
  D152): `CardMap` (any shuffle of the sets and of the cards within each) and `SeatMap` (one
  of the 18 `SEAT_MAPS` that keep teams together and call priority's order), each with
  `identity`, `compose`, `inverse`, and `map`, which relabels cards, seats, teams, actions,
  records, states, views and Layer 1's constraints and deductions; `map_index` relabels action
  numbers. Card maps are exact symmetries of the rules for a fixed seed, and the 18 seat maps
  over random seeds. No rule changes.

- The corpus's game sets (`fish_rules.partition`, [docs/corpus.md](docs/corpus.md) §6, D145):
  `fish-partition-v1`, which gives every corpus game its set (`train`, `validation`, `test`,
  `cohort-test` or `mixed`) from its deal seed and its people. `split_of(seed)` and
  `game_set(game)`.

- The waits everyone at the table could time (`fish_rules.corpus.public_waits`,
  [docs/timing.md](docs/timing.md), D161): a `PublicWait` for each numbered event, leaving out
  times only the server saw and any a bot may have set.

- L1, Layer 1's possible holders scaled to the hand sizes (`fish_rules.deduce.scale`,
  [docs/l1.md](docs/l1.md), D154): `scale(holders, sizes)` and `belief(view, deduction)` give
  a `Belief`, each card's probability of being with each seat, with Layer 1's zeros, every
  seat's probabilities summing to its hand size, and the number of passes the scaling took;
  `ScalingError` for holders and sizes no table fits. No rule changes.

### fish-agents

- The website bots' waits (`fish_agents.delays`, [docs/agents.md](docs/agents.md)): delay
  tables by version, `uniform-1.5-4s-v1` and percentile tables of people's response times by
  kind of decision (`KINDS`, `KIND_OF_PHASE`), shipped as files in
  `fish_agents/delay_tables/`; `DelayTable.draw(rng, kind)`, `load`, `versions`, `check` and
  `from_report`, which builds a table from the pilot report.

- B1 (`b1-v1`, `fish_agents.b1`, [docs/agents.md](docs/agents.md)), the exact-inference
  baseline: `b1(setting)` plays with full, last-k or no memory, calls a set only when Layer 1
  proves the call right, and otherwise asks the likeliest ask with each card's possible holders
  weighted equally. `would_call(view, deduction, rng)` is its decision to press Call on the
  website (R.8.8). Its building blocks (`certain_calls`, `hit_chance`, `certain_asks`,
  `assignment`, `known_on_team`) and `decide` are public. With little memory six B1s often
  stop at 1,000 asks without a result (D85).

- Layer 2, exact counts of the deals that fit what a seat has seen (`fish_agents.layer2`,
  [docs/b2.md](docs/b2.md), D133, D158): `layer2(view, events)` and `count(constraints)` give a
  `Count` with each card's exact chance of being with each seat; `count_deals`; `assignments`,
  the counts for a whole set; `Deals`, the fitting deals numbered, with `nth` and a uniform
  `draw`; and `hands_now`.

- B2 (`b2-v1`, `fish_agents.b2`, [docs/b2.md](docs/b2.md), D158), the exact-probability
  baseline: `b2(setting)` calls only what it can prove, as B1 does, and otherwise makes the ask
  likeliest to succeed. `best_options`, `distribution` (its exact chance of each action),
  `likeliest_assignments` and `decide` are public. With little memory six B2s rarely finish.

## 0.2.0 (2026-10-27)

Exact deduction of where every card can be, and agent memory. No frozen encoding changed:
games recorded with 0.1.0 replay identically.

### fish-rules

- Layer 1 (`fish_rules.deduce`, [docs/deduction.md](docs/deduction.md)): exactly which seats
  may hold each card, for any seat (or the public view) from its view and the events it
  remembers, with full, last-k or no memory. `deduce`, `solve` and `example_deal`
  (`fish_rules.deduce.solve`); the constraints behind them (`fish_rules.deduce.history`);
  `Tracker` for agents (`fish_rules.deduce.tracker`); and `knowledge` and `certain_misses`
  over recorded games (`fish_rules.deduce.games`).
- The four control actions with no fields (`OpenWindow`, `CloseWindow`, `AssignTimeout`,
  `ChoiceTimeout`) refuse attribute assignment with `FrozenInstanceError` on every Python
  3.14 release; before 3.14.7 they raised `TypeError`.

### fish-env

- `memory_env(remembered)` and `MemoryWrapper` (`fish_env.memory`,
  [docs/memory.md](docs/memory.md)): each agent's `infos` entry holds, under `"memory"`, the
  observations it had just after the events it remembers (all, the latest k, or none). The
  observation and action spaces are unchanged.

### fish-agents

- Agent memory (`fish_agents.memory`, [docs/memory.md](docs/memory.md)): `MemorySetting`
  (full, last-k or none, written as the corpus writes it; k counts events), `Memory` for one
  seat, with Layer 1's deduction from what it remembers, and `Remembering`, which gives an
  agent with `act(view, memory, rng)` a memory for each seat it plays.
- `Observer` (`fish_agents.base`): `play_game` shows an agent that has `observe(view)` its
  seat's view after every action, whoever acted. B0's games are unchanged.
- The packages require each other at 0.2.

## 0.1.0 (2026-10-25)

The first public release.

### fish-rules

- The rules engine for Canonical Ruleset v1.1 (`RULESET_VERSION = "1.1"`): asks, two-step
  calls with declaration windows and seeded call priority, the after-call choice and vote,
  running out, and the end of the game, with the website's timer outcomes as engine actions.
- Immutable states and `apply(state, action)`; a game is its seed and its actions, and
  `replay` reproduces every state and record.
- `fish_rules.view.project`: what each seat may see, the only way information reaches a player.
- Frozen encodings, each pinned by test vectors: the random numbers
  (`splitmix64-sha256-v1`), actions as data (`fish-actions-v1`), the state hash
  (`fish-state-v1`), action indices (`fish-action-index-v1`, 913 actions), views as data
  (`fish-view-v1`), observations (`fish-obs-v1`, 648 bits), and the held-out cohort draw
  (`fish-cohort-v1`).
- Game records (`fish_rules.record`) and the corpus record format (`fish-corpus-v1`,
  `fish_rules.corpus`), read back and replayed exactly.
- Reference drivers for random games under environment and website mechanics
  (`fish_rules.playout`).

### fish-env

- `fish_env.env()` and `FishEnv`: a PettingZoo AEC environment with six agents, per-seat
  observations with legal action masks, declaration windows after every event, deterministic
  seeding, and game records. Passes PettingZoo's `api_test` and `seed_test`.

### fish-agents

- The `Agent` interface (`act(view, rng) -> int`) and `PolicyStreams`, so seeded agents
  replay exactly.
- B0 (`b0-v1`), the random legal baseline.
- `play_game(agents, game_seed)`, with the `env` extra.
