# Testing

How the game packages (fish-rules, fish-env, fish-agents) are tested: what each kind of test
checks, where it runs, and what to do when one fails. Setup and the everyday commands are in
[setup.md](setup.md); the frozen encodings the tests hold the code to are in
[determinism.md](determinism.md).

## 1. Running the tests

| To | Run |
|---|---|
| Run every test, quickly (`dev` profile) | `uv run pytest` |
| Run them as CI does | `HYPOTHESIS_PROFILE=ci uv run pytest --cov` |
| Check a package is fully covered | `uv run coverage report --include="*/fish_rules/*" --fail-under=100` (after the line above; likewise `fish_env`, `fish_agents`) |
| Run one file, one test | `uv run pytest packages/fish-rules/tests/test_record.py -k log` |
| Run every check CI runs, in order | `scripts/check.sh` |
| Check the replay digest | `uv run python scripts/replay_digest.py --check packages/fish-agents/tests/vectors/replay_digest_v1.json` |

Coverage has a project-wide floor of 85% (`pyproject.toml`), so `--cov` on a single package's
tests fails that floor even when the package itself is fully covered. Run the whole suite with
`--cov`, then `coverage report --include` for the package. The database tests skip unless
`.env` points at a Postgres server (setup.md); `scripts/check.sh` loads `.env` itself.

## 2. Hypothesis profiles

`conftest.py` registers three profiles; `HYPOTHESIS_PROFILE` picks one (default `dev`).

| Profile | Examples | Where | Notes |
|---|---|---|---|
| `dev` | 100 | your machine | random examples; Hypothesis keeps failures in `.hypothesis/` and tries them first next run |
| `ci` | 1,000 | every pull request and push to main | derandomized: the same examples every run, so a CI failure reproduces locally with the same profile |
| `nightly` | 50,000 | scheduled, 07:17 UTC | random examples, so each night explores new ones |

Tests that play whole games take a share of the profile's examples, so the suite stays fast:

| Share | Tests | dev / ci / nightly |
|---|---|---|
| a tenth (`// 10`) | R.9 over whole games, the environment's mechanics, log-to-replay, PettingZoo conformance | 10 / 100 / 5,000 games |
| a twentieth (`// 20`) | the website state machine (up to 300 actions per run) | 10 / 50 / 2,500 runs |
| a fortieth (`// 40`) | per-seat sweeps: legal indices, views, view data, leaks, observations (every seat at every step) | 10 / 25 / 1,250 games |
| a tenth, between 100 and 1,000 | A1's symmetry tests over positions (`test_symmetry*.py` in fish-rules) and L1's (`test_deduce_scale.py`): each example plays a game to its cut | 100 / 100 / 1,000 positions |
| a twentieth, between 10 and 100 | A1's whole games under card maps | 10 / 50 / 100 games |
| a fiftieth, between 20 and 200 | A1's B1 tests (`test_symmetry_b1.py`): B1 deduces at every step to its decision | 20 / 20 / 200 decisions |
| a fiftieth, between 20 and 200 | R3's average of deals (`test_deduce_scale_theory.py`): a max-flow for every allowed entry; its K1 and two-pass tests take five times as many | 20 / 20 / 200 positions |
| a fiftieth, between 20 and 200 | B2's decisions at positions of random games (`test_b2.py`): each counts the deals; its relabelling test takes twice as many | 20 / 20 / 200 decisions |
| a fiftieth, between 20 and 200 | Layer 2's count on real positions (`test_layer2.py`): an early position takes up to half a second; its brute-force test on small made-up positions uses the full count | 20 / 20 / 200 positions |

Every other property test uses the profile's full count. Whole-game tests set
`deadline=None`, since a long game is not a slow example.

## 3. What is tested

**Rules, one at a time.** `test_engine_*.py`, `test_priority.py`, `test_cards.py` and
`test_state.py` test each rule of the Canonical Ruleset directly, with unit tests for the
cases the rule names and property tests over random states (asks conserve cards, any valid
call conserves cards, priority alternates teams, and so on).

**Rule traceability.** A test cites the rule it checks in its name or docstring (`R.4.3`,
`test_r8_3_…`). `scripts/check_rule_citations.py` fails unless every rule of the current
ruleset is cited by a test or listed in its `OWED` table with the task that will test it.
It reads the packages' tests and the web client's (`client/src/**/*.test.ts(x)`); every rule
is cited now, and none is owed. A citation of a range such as "R.8.3-R.8.7" cites every rule in it, so name only the
rules a test checks. It runs as a pre-commit hook.

**Whole games under environment mechanics.** `fish_rules.playout.random_game` plays whole
games with a window after every event and every seat answering it. `test_whole_games.py`
checks R.9 and the consistency invariants at every step, that event numbers run 0, 1, 2, …,
that every game ends, and that `legal_actions` is exactly what the engine accepts.
`test_engine_environment.py` checks the rules the engine owes the environment (R.2.4, R.8.6,
R.8.9).

**Whole games under website mechanics.** `fish_rules.playout.random_website_game` plays
random games the way a corpus record records them (presses, timers, received and sent times);
the corpus tests in fish-rules and fish-server write, read and export its games.
`test_website_machine.py` is a Hypothesis state
machine. It interleaves Call presses on any turn, windows closed whoever has answered,
assignment and choice timeouts, legal seat actions and arbitrary seat actions, in any order
the rules allow. After every step it checks consistency and R.9, that a seat action is
accepted exactly when its index is legal, that the legal indices are the encoded legal
actions, and that no seat's view moves when what is hidden from it does. When a run fails,
Hypothesis shrinks it to the shortest sequence of steps that still fails and prints it as
code.

**The server's table.** `fish_server.table` runs the engine under website mechanics with the
clock passed in, so `test_table.py` drives it on a fake clock: a press opens a 1-second window
with the presser's declaration, actions sent in a window are discarded, the assignment and the
choice time out at exactly 30 and 15 seconds on the server clock however late the table is
checked, and stale, illegal and malformed inputs are rejected and logged (R.8.3, R.8.5, R.8.7).
A person who does not act within 60 seconds of a new turn, or reconnect within 30 seconds, is
handed to a bot, and the turn timer stops for windows, assignments and choices and keeps
running while its player is away (R.8.4). Random games with random inputs from every seat,
connections and disconnections at random times, legal or not, with random seats held by bots
from the deal, must each be a corpus record that reads back.

**The game server.** `test_game.py` drives one game in progress on a fake clock: every
connected person is sent every change, rejections are answered with the state, people are
pinged every 5 seconds and the round trip recorded (R.8.7), handovers release their person,
and whole random games end with rows that are exactly the table's log. `test_hub.py` checks
the plumbing between connections, games and the database writer, and `test_ws.py` plays a
game over real WebSockets with six players and a real database, a window closing on the real
clock. `test_wire_leaks.py` holds every update to what its seat may know (T3.7,
[leaks.md](leaks.md)), and a browser test checks, inside each of six pages playing a game,
that every update is drawn before the next message is read. `test_end_to_end.py` has six people press Call in the same instant over real sockets
and checks that R.8.1's priority order, not who arrived first, decides the call (R.8.3,
R.8.7).

**What each seat sees.** `test_view_leaks.py` changes everything hidden from a seat (the
other hands with sizes kept, the seed, other seats' window answers and votes) at every step of
random games, and requires the seat's view to stay the same. It also requires public
information to be the same for every seat, and no view to hold an earlier event or a log-only
record. `test_view.py`, `test_view_data.py` and `test_observation.py` check the view and the
observation field by field. `test_env_observation.py` checks the environment observes
through the same projection.

**The environment.** `test_conformance.py` runs PettingZoo's `api_test` and `seed_test`,
checks the environment applies exactly the reference mechanics, and checks R.9 at every
agent step. The other `fish-env` tests cover the AEC cycle, rewards and seeding.

**Agents.** The `fish-agents` tests check that B0 plays only legal actions, chooses
uniformly, passes in a window except 1 time in 100, and replays its frozen games, and that
`play_game` gives every agent only its own view.

**Determinism.** These hold the code to frozen behaviour (§5):

- *Frozen vectors.* `packages/fish-rules/tests/vectors/` pins the random-number generator,
  the deal, call priority, the seed tie-break, the cohort draw, action indices, views and
  observations; the generator, deal, priority, tie-break and cohort vectors are also
  recomputed by an independent JavaScript implementation (`scripts/verify_rng_vectors.mjs`).
- *Golden replays.* Eight complete games in `packages/fish-rules/tests/golden/` must replay
  to the same state hash after every action.
- *Log-to-replay.* A game is its record. `test_record.py` and the website state machine
  write each game's record to JSON text, read it back and replay it, and require the same
  records and the same state after every action as playing it did.
- *Replay digest.* `scripts/replay_digest.py` hashes the replays of 300 fixed games (100 each
  under playout, B0 and website mechanics) state by state into one digest, frozen in
  `packages/fish-agents/tests/vectors/replay_digest_v1.json` (determinism.md §12).
- *Hash seeds.* The game packages' tests and the replay digest run under `PYTHONHASHSEED` 0
  and 4242, and the two digests must be identical, so nothing depends on set or dict order.

**Layer 1.** `test_deduce_history.py` checks each kind of public fact and each refused history,
and that the true deal satisfies every constraint. `test_deduce_solve.py` checks exactness:
the truth is always named, forcing a card to each seat agrees with the solver, and deals
putting a card with another named seat replay through the engine with every record and the
seat's every view unchanged. `test_deduce_uses.py` checks the tracker, `knowledge` and
`certain_misses` against deducing directly. All run for every seat, the public view and
random memories (`docs/deduction.md`).

**Symmetry.** The `test_symmetry*.py` files in fish-rules and fish-agents check that every
card map relabels the engine, views, Layer 1, B1 and the golden games exactly, that the 18
seat maps do so at every step no draw decides and around every draw with its outcome
injected, that the draws' laws hold and no other seat map passes, and where B1 is not
symmetric. Each was checked against planted asymmetries ([symmetry.md](symmetry.md)).

**Baselines.** `test_baselines.py` checks every rules-only count exactly against brute force
on small decks, and `test_baselines_gf.py` against a second derivation from generating
functions; `test_baselines_statistical.py` checks the deal and B0's asks against them
([baselines.md](baselines.md)).

**The information budget.** `test_budget.py` checks the bits of the deal left after every event against
chances worked out by hand and a brute force from the rules alone ([budget.md](budget.md) §6).

**L1.** `test_deduce_scale.py` checks that L1's table keeps Layer 1's zeros, meets the sums
and has the product form, which together fix it; `test_deduce_scale_theory.py` checks K1 and
R3 on Layer 1's tables; `test_l1score.py` checks that the floor it scores against is RQ1's,
card for card ([l1.md](l1.md)).

**DY1.** `test_dy1.py` checks the lock on constructed positions and real B1 games, Claim A's
lemma against Layer 1, that proof lengths are the fewest events, that calls forced by R.6.2 are not
taken for proofs, and the chain on games of the chain itself ([dy1.md](dy1.md)). Outside the suite,
`scripts/lock_chain.py` compares the chain's formula with the same chain in PRISM (LG5,
[languages/prism](../languages/prism/README.md)).

**B2.** `test_layer2.py` checks the count against closed forms, brute force, Layer 1 and the
rules engine itself, `test_b2.py` the policy built on it, and `test_b2score.py` and
`test_eval_b2.py` the scripts that measure it ([b2.md](b2.md) §6).

**The synthetic set.** `test_synthetic.py` checks its record and files, and that the bots named
in a record play it again action for action; `test_mix.py` checks which bots each seed
seats, and `test_synthetic_set.py` the script that makes the set ([synthetic.md](synthetic.md)).

**Response time.** `test_corpus.py` checks that the public waits a model may use are exactly what a
player at the table could time, and that nothing hidden changes them; `test_timing.py` checks what
H1d and H2d measure on small worlds counted in full ([timing.md](timing.md)).

**What B3 sees.** `test_features.py` checks B3's inputs against the engine, and that nothing hidden
and nothing later in the game changes them ([features.md](features.md)).

**Whole sets.** `test_wholeset.py` checks the chance a model gives to all six cards of a set, and
proves on real positions that right card chances never do worse than B2 ([wholeset.md](wholeset.md)).

**Beliefs that fit together.** `test_coherence.py` checks that scaling a belief to the hand sizes lowers
its loss by the amount proved, and measures what a table of card chances breaks
([coherence.md](coherence.md)).

**The placebo.** `test_randomplay.py` checks the perfect model of random play against the engine and
against real B0s, and `test_walk.py` the sampler that carries it to long games, against exact answers
([placebo.md](placebo.md)). Outside the suite, `scripts/random_asker.py` compares
the random-asking reference with the same story told in ProbLog (LG23,
[languages/problog](../languages/problog/README.md)).

**Leakage.** `test_leakage.py` states what the leakage score measures as properties of small exact
decisions and checks the scores of known ways of asking at real positions; `test_choice.py`
checks the choice gain ([leakage.md](leakage.md) §9). `test_alternatives.py` checks
the alternative hands the score is averaged over and the correction for having finitely many
([leakage.md](leakage.md) §10).

**N1.** `test_n1.py` checks the bound's closed forms, Pinsker and the accuracy gap on random
distributions, and the identity between L1's gain over the floor and its KL on real games
([framing.md](framing.md) §4–§5).

**CC1.** `test_cc1.py` checks the state bounds against brute force on small cases, that each
of Fish's three bounds is reached, and that real positions stay within them ([cc1.md](cc1.md)).

**A4.** `test_ring.py` solves Layer 1's facts again without its maximum flow, by B2's method with
true and false for the numbers, and compares the two on small made-up facts, against every deal
tried one by one, and on real positions. `scripts/check_layer1.py` compares them at every event of
whole bot games, for every seat's view and the public view. The same file checks the polynomial
count, total and every card's count with every seat, against the closed forms at the deal, every
deal tried one by one, and B2's count on real positions; `scripts/time_ring.py` does the last over
whole games, with the November prototype beside them, and times all three ([ring.md](ring.md)).

**CC2.** `test_size.py` checks the counts of deals and hands, and the bounds on positions, public
histories and information sets, by listing small games whole with a second engine, and checks the deal
the lower bound rests on in the real one. `scripts/branching.py` measures the choices bots have in play ([size.md](size.md)).

**F2.** `test_length.py` checks the predicted length of a game against sums known exactly, a small game
added up by hand, and games drawn wait by wait as the website's bots draw them. `scripts/length.py`
makes the prediction and compares it with the pilot ([length.md](length.md)).

**EL1.** `test_common.py` checks when the public view is common knowledge: the groups the deals fall
into against every pair of deals compared, and the theorem that says when they split on every small
position of three and four seats. It also replays two legal games whose deals split, trying every deal that
could have shown the same game. `scripts/common.py` counts such positions in bot games
([common.md](common.md)).

**LG1.** `test_r_check.py` holds the confirmatory tests' variance and degrees of freedom to the answers of
dfadjust, an R package by one of the method's authors, one clustering at a time. It holds the whole two-way test,
each way it can stop included, to a second program in R written from the page and not from the Python, and the
p-values, Holm's correction and every verdict to a third
([r-check.md](r-check.md), [languages/r](../languages/r/README.md)).

**LG2.** `test_rules_page.py` holds Layer 1's seats and Layer 2's counts to the answers of a page of rules in Clingo at
47 positions of bot games ([rules-page.md](rules-page.md), [languages/asp](../languages/asp/README.md)).

**LG9.** The order of events at a table is checked outside the test suite, since it needs Java: a model in TLA+, tried
in every order, and `scripts/server_runs.py`, whose random games on the real server the model has to allow
([server-model.md](server-model.md), [languages/tla](../languages/tla/README.md)).

**LG14.** The real server under a crowd is checked outside the test suite too, since it needs Elixir.
`scripts/crowd.py` sends in hundreds of players who vanish, fall silent and come back, or kills the server, stops it or
takes its database away. Then it holds what is stored, and what each player was shown, to the server's own terms
([crowd.md](crowd.md)).

**LG11.** The engine is held to the rules as a second reader wrote them in Haskell, from the pages alone, also outside
the test suite. `scripts/second_reader.py` plays golden, random and stored games in both, and compares every position
and everything each seat may do ([second-reader.md](second-reader.md), [languages/haskell](../languages/haskell/README.md)).

**LG22.** `test_stages.py` plays games that take every arrow of the map of stages in [rules.md](rules.md), and stops if
the engine takes another, or if the picture or its table differs from what the games did. `scripts/stages.py count` does
the same with thousands of games, and `draw` writes the picture, which needs Graphviz.

**GT2.** `test_mini.py` plays Fish for any number of seats and cards beside the real engine, through whole
random games and through the last set at 4–4, and compares the sizes of the miniatures with every game listed
whole ([miniature.md](miniature.md)). `test_teams.py` checks the exact solver for two teams against Kuhn poker, games
whose joint plans can all be listed, and values worked out by hand. `test_misses.py` checks what best play
needs in them: certain misses, asks chosen without looking at the hand, and leakage.

**LG10.** The smallest games in which the public view is not common knowledge come from Alloy, checked outside the test
suite: `scripts/smallest_split.py` asks it 58 questions with known answers, plays the games it finds in Python, and
has both judge the same made-up positions ([common.md](common.md) §8, [languages/alloy](../languages/alloy/README.md)).

**LG25.** The fewest asks after which full-size Fish can split come from a planner and a search, also outside the test
suite: `scripts/shortest_split.py` plays everything they find in the real engine, and `rules` holds the planner's moves to
the engine's ([common.md](common.md) §9, [languages/pddl](../languages/pddl/README.md)).

**LG4.** The two groups of [symmetry.md](symmetry.md) and the number of truly different deals are checked by GAP, also
outside the test suite: `scripts/groups.py` compares 57 answers with the library and with a count of its own
([symmetry.md](symmetry.md) §8, [languages/gap](../languages/gap/README.md)).

**LG3.** L1's scaling is also one line of APL, outside the test suite: `scripts/l1_apl.py` compares its tables with the
Python's on 2,003 positions ([l1.md](l1.md) §9, [languages/apl](../languages/apl/README.md)).

**LG7.** EL1's ring theorem is proved in Lean, outside the test suite: `scripts/ring_lean.py` has the proof checked, and
its definitions run beside the Python ([common.md](common.md) §10, [languages/lean](../languages/lean/README.md)).

**LG8.** Layer 1's method is proved in Dafny, also outside the test suite: `scripts/proved_layer1.py` has the proof
checked and compares the proved program with `solve` ([deduction.md](deduction.md),
[languages/dafny](../languages/dafny/README.md)).

**LG21.** Z3 judges every ask of some bot games beside Layer 1, also outside the test suite: `scripts/reasons.py check`
does that, and `find` tests that no reason is longer than it has to be ([reasons.md](reasons.md),
[languages/smt](../languages/smt/README.md)).

**LG18.** The datasheet's counts are made a second time in SQL, also outside the test suite: `scripts/corpus_sql.py compare`
holds them to the Python's, and `plants` tries ten mistakes ([corpus-sql.md](corpus-sql.md),
[languages/sql](../languages/sql/README.md)).

**LG19.** Pandoc can fill a text's numbers in from their results files. `scripts/fill_numbers.py trial` does that for
miniature.md's tables and compares, and `plants` tries thirteen mistakes ([numbers.md](numbers.md),
[languages/lua](../languages/lua/README.md)).

**LG16.** The model of reasoning strangers is written twice, in WebPPL and on tables in Python, outside the test suite:
`scripts/strangers.py check` compares them, and holds what everyone has seen to the engine and to Layers 1 and 2
([strangers.md](strangers.md), [languages/webppl](../languages/webppl/README.md)).

**LG20.** The two drawings are written by `scripts/drawings.py`, which holds them to the engine and to the solver's values
first and refuses to draw what does not fit ([languages/tikz](../languages/tikz/README.md)).

**LG12.** The best replies for the two largest miniatures come from Rust, checked outside the test suite:
`scripts/fast_teams.py` compares them with Python's on every game solved before and on random ones, and proves each
new value in Python alone ([languages/rust](../languages/rust/README.md)).

**LG6.** Every value is proved again as an exact fraction in Julia, also outside the test suite.
`scripts/exact_teams.py` checks the program on values worked out by hand, random games and poor lotteries, and stops
if its bounds are not Python's ([languages/julia](../languages/julia/README.md)).

**Who and what is counted.** `test_partition.py`, `test_splits.py` and `test_manifest.py` check the
game sets, the locked test sets and the record of which games a model used ([corpus.md](corpus.md)
§6). `test_left_out.py` checks that each stored game is counted once, at the step where it leaves,
and agrees with the export; `test_evenings_file.py` checks the private file of which games share an
evening (D192); `test_selection.py` checks how far selection can move a result, and
that random play is measured on the cards RQ1 scores ([selection.md](selection.md)).

**The confirmatory procedure.** `test_confirmatory_*.py` check the tests, intervals and Holm's
correction against direct computations; `test_ss1_*.py`, `test_ss1x_*.py` and `test_ss2.py` check the
simulations that validated them ([ss1.md](ss1.md), [ss1x.md](ss1x.md)).

**Installing.** `scripts/check_install.py` builds the three published packages, checks them
with `twine check`, installs the wheels into an empty environment outside the repository
(everything else from PyPI, as for a user), checks each package imports from there at its
declared version, and runs every Python block of the READMEs (the root one and the three PyPI
pages) and every script in `examples/`. A README example that stops working fails CI.
`test_packaging.py` checks the metadata itself: one version, the licence, links and bounds,
and that the changelog and citation name that version. `scripts/check_release.py` checks a
release tag against the same files before anything is published (`test_check_release.py`).

**Scale.** `scripts/bench_b0.py` plays 1,000 B0 games and 20 B1 games in CI and records games
per second and microseconds per legal mask, per Layer 1 deduction and per B1 decision as an
artifact. `scripts/soak_b0.py` plays 100,000 B0 games every night and checks every R.9
invariant at every state, `scripts/soak_deduce.py` checks Layer 1 at every event of 3,000,
and `scripts/eval_b1.py` plays B1's evaluation games with the same R.9 checks. All have tests
that run them small.

## 4. Where tests run

| Where | What |
|---|---|
| Pre-commit (every commit) | Ruff, Pyright, package boundaries, rule citations, generated types, client lint |
| CI: *Python tests, group 1* to *4* | every test at the `ci` profile with Postgres, in four groups side by side (`scripts/ci_groups.py`) |
| CI: *Python tests + coverage + migrations* | fails unless all four groups passed; their coverage together, with 100% of fish_rules, fish_env and fish_agents; the pre-deploy command on a real database |
| CI: *The website in a browser* | the built client served by the real server with Postgres, driven in Chromium at phone width (`pytest -m browser`): the consent screen, signing in and withdrawing, six people playing a whole game, and a dropped connection coming back or too late |
| CI: *Determinism* | RNG vectors in JavaScript; golden replays; fish-rules, fish-env and fish-agents tests under two hash seeds; the replay digest under both, checked and compared |
| CI: *Install from the built packages* | fish-rules, fish-env and fish-agents built, installed into an empty environment with their dependencies from PyPI, and every README code block and example run there (`scripts/check_install.py`) |
| CI: *Performance smoke* | 1,000 B0 games and 20 B1 games, timings kept as an artifact |
| Release (version tags) | the tag is on main and matches the versions, changelog and citation; the install check; then PyPI and the GitHub release ([runbook](runbooks/release.md)) |
| Nightly: *Hypothesis* | fish-rules at the `nightly` profile; fish-env and fish-agents in a second job; the website's table and games (people leaving, B1 taking over) in a third |
| Nightly: *Soak* | 100,000 B0 games with every R.9 check |
| Nightly: *Soak, Layer 1* | Layer 1 at every event of 3,000 B0 games, checked against the truth and by replaying other deals |
| Nightly: *Evaluation and soak, B1* | B1 at four memory settings against B0, against full-memory B1 and against itself, 200 seeds each; every R.9 check, and every call B1 proved right ([agents.md](agents.md)) |
| Nightly: *Statistical smoke tests* | `pytest -m statistical`: 3,000 B0 games, the first caller's seat and the winning team uniform by chi-square ([symmetry.md](symmetry.md)); 20,000 deals and 12,000 B0 games against the rules-only numbers ([baselines.md](baselines.md)); the evening's share found in simulated groups with a great many evenings ([shared-tables.md](shared-tables.md) §7) |

## 5. When a test fails

- **A property test in CI.** The `ci` profile is derandomized, so
  `HYPOTHESIS_PROFILE=ci uv run pytest <the test>` fails the same way locally. The log also
  prints `@reproduce_failure(...)`; paste it above the test to replay exactly that example.
- **A nightly property test.** Nightly examples are random; copy the
  `@reproduce_failure(...)` line from the log. Once fixed, add the example with `@example`
  so CI keeps checking it.
- **The Layer 1 soak.** It prints the first failing seed; rerun that game with
  `uv run python scripts/soak_deduce.py --first-seed SEED --games 1`. A holder missing means
  a fact was read too strongly; "another deal changes" means one was missed or read too
  weakly.
- **The soak.** It prints the first failing seed; rerun that game with
  `uv run python scripts/soak_b0.py --first-seed SEED --games 1`.
- **B1's evaluation.** It prints the first failing game: its matchup, B1's memory, its team
  and seed. Rerun that seed with `uv run python scripts/eval_b1.py --first-seed SEED --games
  1 --memories MEMORY`. "proved set ..., wrongly" means B1 called a set Layer 1 did not in
  fact prove, so Layer 1 or `certain_calls` is wrong.
- **A frozen vector, golden replay or the replay digest.** The code now behaves differently
  from what was frozen. If that was not intended, it is a bug. If it was (a rule changed),
  it needs a new ruleset version or a new encoding name, the files regenerated with their
  script's `--regenerate` (the digest: delete the file and write it again with `--out`), and
  a decision log entry. The scripts refuse to overwrite frozen files otherwise. The digest's
  check names which kind of game changed.
- **The two hash seeds disagree.** Something iterates a set or a dict of strings in an order
  that matters. Sort it.
- **Rule citations.** A new rule needs a test that cites it or an `OWED` entry; a rule that
  is now tested must leave `OWED`.

## 6. Adding a test

- Cite the rule the test checks, in its name (`test_r4_3_…`) or docstring.
- A test that plays whole games takes a share of the profile's examples (§2), using
  `GAMES = max(10, int(settings().max_examples) // N)`, with `deadline=None`.
- Keep fish_rules, fish_env and fish_agents at 100% branch coverage: every branch is
  tested, and none is excluded from coverage.
- Draw randomness from Hypothesis or from a seeded `SplitMix64`, never from `random` or the
  clock, so every failure reproduces.
- Freeze new behaviour other code will rely on as vectors written once by a script that
  refuses to overwrite them (`scripts/make_*_vectors.py`), and describe it in
  determinism.md.
