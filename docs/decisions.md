# Decision log

Every significant choice made while setting up the project (T2.1), with the alternatives and
the reason, so that later readers — reviewers, the paper, future you — can see why things
are the way they are. Newest decisions are added at the end; a decision that is reversed
gets a new entry pointing back to the old one, rather than being edited away.

Format: **D-number · date · decision.** Then the alternatives considered and why.

---

**D1 · 2026-10-12 · The engine is written in Python 3.14.**
Alternatives: TypeScript (one language with the client), Rust (speed). Python is what
researchers who would use the benchmark already use (Plan §3). 3.14 was the newest version
supported by both PyTorch and PettingZoo. Rust remains the route for any hot path that
profiling shows is too slow (T2.1 §13).

**D2 · 2026-10-12 · One repository, a uv workspace of five packages with enforced boundaries.**
`fish-rules` (standard library only), `fish-env`, `fish-agents`, `fish-server`,
`fish-research`, plus the client. Alternatives: one package; separate repositories.
One repository keeps an engine change and the server or client change that depends on it in
one commit; import-linter in CI stops the boundaries eroding, so there is never a second
implementation of the rules (Plan §3).

**D3 · 2026-10-12 · A project-owned random-number scheme, `splitmix64-sha256-v1`, frozen.**
Alternatives: Python's `random`; NumPy's `Generator`. Neither promises identical shuffles
across versions, and a recorded game is only a seed plus an event log, so replays must match
forever. SplitMix64 per named stream, seeded from SHA-256 of (seed, name, index); 223 frozen
test vectors, independently recomputed by a JavaScript implementation in CI. Specified in
`docs/determinism.md`.

**D4 · 2026-10-12 · The multi-agent interface will be PettingZoo's AEC API.** (Built in T2.3.)
Alternatives: Gymnasium wrappers, RLlib, OpenSpiel. AEC steps one agent at a time, which
fits asks, sequential window polling and votes, and is widely known.

**D5 · 2026-10-12 · Message types are defined once, in Python, and generated for the client.**
Pydantic models → JSON Schema (`schemas/`) → TypeScript (`client/src/generated/`), with a
drift check in the hooks and CI. Alternatives: hand-written TypeScript types; Protocol
Buffers. Per-field titles are dropped from the schemas because they made the generator emit
colliding type names.

**D6 · 2026-10-12 · Client: React + TypeScript + Vite, with ESLint (type-checked rules),
Prettier and Vitest.** The current Vite template ships oxlint instead; it was swapped for
ESLint as T2.1 §3 specifies, for its type-aware rules. Node 24 LTS (or 22.22.2+) because the
test DOM library requires it.

**D7 · 2026-10-12 · PostgreSQL 17 everywhere: Docker locally, the same image in CI, pinned on
Render.** SQLAlchemy Core with Alembic migrations, numbered revisions (`0001`, `0002`, …),
a constraint naming convention set before any table exists, and Ruff run automatically on
every generated migration. Alternatives: SQLite (no concurrent writers), MongoDB.

**D8 · 2026-10-12 · Pre-commit hooks run each tool from the repository's own lock files.**
Alternative: pre-commit's usual downloaded copies of Ruff, Prettier and others, which can
silently differ from the versions CI uses.

**D9 · 2026-10-12 · CI on GitHub Actions: five parallel jobs plus a nightly run.**
Hooks; Python tests with a real PostgreSQL and the pre-deploy command; determinism (vectors,
two hash seeds); client; server image. Actions pinned to versions checked at setup;
`astral-sh/setup-uv` pinned to `v10.3.0` because it publishes no short `v10` tag.

**D10 · 2026-10-13 · Hosting on Render: Virginia region, $7/month server, $6/month database.**
Alternatives compared on current pricing pages: Fly.io (managed PostgreSQL from $38/month),
Railway (usage-based, harder to predict). Render met every T2.1 §10 requirement: no maximum
WebSocket duration, managed PostgreSQL with point-in-time recovery on the free Hobby
workspace, custom domains, a US East region. The free server plan was rejected because it
sleeps and drops WebSockets. Staging deploys from `main` only after CI passes; production
is added before launch.

**D11 · 2026-10-13 · Starlette's test client uses `httpx2`.** The current Starlette deprecates
`httpx` for its test client, and the project treats warnings as errors.

**D12 · 2026-10-13 · The server image: two stages, non-root user, migrations included.**
Only Python, the installed packages and the migrations reach the runtime image; uv pinned to
0.11.32; the user has a login shell and `~/.ssh` because Render's Shell page needs both.

**D13 · 2026-10-14 · The staging database accepts no connections from outside Render.**
`ipAllowList: []`. Alternative: allow your own IP for convenience. The data will be
participants' gameplay; admin work goes through the server's Shell instead. Disk 1 GB,
which can grow later but never shrink.

**D14 · 2026-10-14 · Backups are Render's point-in-time recovery, rehearsed.**
A restore creates a new database at a chosen moment (3-day window on Hobby). Drill on
2026-10-14: marker written, deleted, restored to the moment before deletion, found.
Restore took 7 minutes. PASS. Repeat before launch (T3.6). `docs/runbooks/restore-drill.md`.

**D15 · 2026-10-14 · Least privilege for the running server (T2.1 §11).**
The server logs in as `fish_server`, a member of `fish_app`, which may read and insert on
every table migrations create (default privileges) and nothing else. The owner (`fish`)
runs migrations and admin tools. Tables that must never change get triggers that refuse
UPDATE, DELETE and TRUNCATE even from the owner. `python -m fish_server.deploy` runs as
Render's pre-deploy command and refuses to deploy if the login has too many rights.
Render's generated password means no person ever sees it.
Depends on: Render's database owner having the CREATEROLE attribute.
Verified on staging: 2026-10-14, `PASS: fish_server can read, and cannot create tables or roles.`
Limitation: Render runs the pre-deploy step in the server's environment, so the owner URL is
present there too. This protects against bugs and SQL injection, not against a full takeover
of the server machine.

**D16 · 2026-10-14 · The test suite uses its own database login.**
Found while writing `docs/setup.md`: logins belong to the whole database server, so tests
that changed `fish_server`'s password broke the local development server after every
`check.sh`. Tests now use `fish_server_test_<random>` (via `FISH_APP_DB_USER`) and remove it
when they finish.

**D17 · 2026-10-14 · Training runs on the M5 MacBook Pro; no GPU request.**
Replaces T2.1 subtask 15. B3 trains on the Mac's GPU through PyTorch's MPS backend (PyTorch
2.14.1 ships Python 3.14 builds for Apple Silicon). GPU training is not bit-for-bit
repeatable, so final evaluation runs on the CPU and every training run records device,
library versions and seeds. Fallback: rent a cloud GPU for a single run only if it would
take more than a day.

**D18 · 2026-10-12 · Licences: Apache-2.0 for code, CC BY 4.0 for the corpus.**
Alternatives: MIT (no patent grant), CC0, CC BY-NC (blocks some research use). The consent
screen (T1.5) must state the CC BY 4.0 release.

**D19 · 2026-10-17 · Card numbering and the deal are frozen with the generator.**
Card = 6 × set + position; sets are low clubs to low spades, high clubs to high spades, then
the 8s and jokers; suits in bridge order (clubs, diamonds, hearts, spades); the red joker
before the black. The deal shuffles 0–53 with the `deal` stream and gives seat *k* positions
9*k* to 9*k* + 8; the first player is `below(6)` on `first_player`. Alternatives: dealing
round-robin (one card to each seat in turn), or numbering by suit and rank. Both are equally
good; what matters is choosing once, because the event log names cards by number. Frozen
deals for ten seeds, checked by the JavaScript implementation. Specified in
`docs/determinism.md` §6.

**D20 · 2026-10-17 · Call priority uses three fixed draws per window.**
`below(2)` for the team that goes first, then `below(3)` for team 0's starting seat, then
`below(3)` for team 1's, from the `priority` stream at the window index; all three are always
drawn, so the order of the draws never depends on an earlier result. Each of the 18 possible
orders has probability 1/18. Alternative: a single `below(18)`. Equivalent in distribution;
three draws read directly off R.8.1. Run-out callers (R.6.2) come from the same order. Frozen
orders for 53 (seed, window) pairs, checked by the JavaScript implementation. Specified in
`docs/determinism.md` §7.

**D21 · 2026-10-17 · Immutable state; a game is a seed plus its actions; events numbered by
R.4.2 only.**
The engine takes an immutable `State` and an action and returns a new state and the records
of what happened, so replay is `new_game(seed)` followed by the actions in order, and any
state can be kept, compared or hashed. Alternatives: a mutable game object (faster, but
replay and tests need copies); the server's log position as the event number (would differ
between website and environment and depend on server-only rows). Only asks, calls and
after-call choices are numbered, the R.4.2 meaning of "event"; the tie-break stream uses the
call's number. Every record is marked public or log-only, the starting point for the
projection (T2.4). Specified in `docs/determinism.md` §8.

**D22 · 2026-10-17 · Canonical Ruleset v1.1: the seed breaks a tied vote among the tied
seats.**
v1.0's R.5.2 said the seed chooses the seat on a tie without saying among which seats, so a
seat with no votes could have won. v1.1 states it: among the tied seats on a tie, among the
scoring team's players holding cards when the caller does not choose or no votes are cast.
Changed before any game was recorded, so no v1.0 games exist; `RULESET_VERSION` is "1.1".
The draw is `choice` over the seats in ascending order from the `tiebreak` stream at the
call's event number, frozen with 65 vectors checked by the JavaScript implementation
(`docs/determinism.md` §8).

**D23 · 2026-10-17 · Timer outcomes are engine actions; the server only keeps time.**
When a website timer runs out, the server applies `AssignTimeout` (R.4.3: an incorrect call)
or `ChoiceTimeout` (R.5.2: the seed chooses if the caller did not choose; votes not cast are
ignored), and asks `press_is_stale` whether a Call press that crossed a newer event must be
rejected (R.8.7). Alternative: the server decides these itself. That would be a second
implementation of rules, which Plan §3 rules out, and the outcomes would be untested by the
rules suite. A timed-out call is recorded with `assignment` None. The environment never
applies these actions (R.8.6).

**D24 · 2026-10-17 · Whole-game testing: a reference driver, golden replays, CI profile.**
`fish_rules.playout.random_game` plays complete games under environment mechanics (a window
at the start and after every event, every seat asked in every window) with a seeded, legal,
deliberately skewed policy: random calls are rare and a team that holds a whole set often
calls it, so correct calls and the caller's after-call choice occur. A uniform random policy
almost never made a correct call, which left the caller-chooses path untested. Eight golden
games (`docs/determinism.md` §8) replay on every run; the whole-game test checks the R.9
invariants at every step of a tenth of the profile's examples (100 games in CI). CI now sets
`HYPOTHESIS_PROFILE=ci`, which T2.1 §9 intended but the workflow had not set. The driver is a
test tool: the environment (T2.3) and B0 (T5.1) replace it for anything else.

**D25 · 2026-10-17 · Rule traceability is checked: every rule is cited by a test or owed.**
`scripts/check_rule_citations.py` lists the 37 rules of Canonical Ruleset v1.1 (R.9 counts as
one) and scans every package's tests for citations: "R.x.y" in a docstring or comment, a range
"R.x.y-R.x.z", or a test named `test_rx_y_...`. It fails on a rule nobody cites that is not
owed, on an owed rule that is now cited, on a citation of a rule that does not exist, and when
`RULESET_VERSION` no longer matches the version its list was written for. Five rules can only
be tested in the website or client and are owed: R.2.5 and R.2.6 by T3.4, R.8.4 and R.8.5 by
T3.1, R.8.8 by T3.5. Alternative: a hand-kept matrix in the doc. It would drift; the script
runs as a pre-commit hook (so in CI's hooks job) and in `scripts/check.sh`. A citation shows a
test exists, not that it is right; review still judges that.

**D26 · 2026-10-17 · Action indices: one flat space of 913, relative to the acting seat, in
fish-rules.**
T2.1 §16 left the discrete action encoding to T2.3. Every seat action is an index in
`range(913)` (`docs/determinism.md` §9): asks by opponent index and card, calls and
declarations by set, a pass, the 729 assignments of six cards to three teammates as one
base-3 number, and one block of three "nominate teammate" indices that is a choice or a vote
by phase. Targets are relative to the acting seat, so one policy plays any seat. It lives in
fish-rules, not fish-env, so the projection (T2.4) can put the mask in the observation and
the website can use the same mask without NumPy or PettingZoo. Alternatives: absolute seats
(a policy would have to learn six copies of each action); assignments as six one-card steps
(a smaller space, but the engine takes the call whole and a half-made assignment would be a
new state the rules do not have); separate Choose and Vote blocks (three extra indices with
the same meaning). The layout is frozen with vectors, as `fish-action-index-v1`.

**D27 · 2026-10-17 · The environment applies windows itself, selects the lowest acting seat,
and raises on an illegal action.**
`fish_env.FishEnv` is a PettingZoo AEC environment with agents `seat_0` to `seat_5`. It opens
a window at the start and after every event and closes it once all six seats have answered
(R.4.2, R.8.9); agents choose only seat actions, never `OpenWindow` or `CloseWindow`. When
several seats may act (a window, a vote), `agent_selection` is the lowest of them: the order
`fish_rules.playout` used to play the golden games. Window answers are
hidden from the other seats, so the order cannot change the result. An action the mask does
not allow raises `IllegalActionError` and changes nothing. Alternative: PettingZoo's
`TerminateIllegalWrapper`, which ends the game with a penalty; a benchmark would then score a
broken agent instead of failing. Until T2.4 the observation is the seat's own hand plus the
mask.

**D28 · 2026-10-18 · The environment's reward is the game result, once, at the end.**
When a game finishes (R.7.1), every seat of the winning team is rewarded +1 and every seat of
the other team -1, so the teams' rewards sum to zero; every earlier step rewards 0. A game
stopped at 1,000 asks (R.8.2) has no result: every agent is truncated, not terminated, and
rewarded 0, matching its exclusion from analysis. `infos` holds the outcome and the winner at
the end. Alternative: +1/-1 per set claimed. It would reward a team that claims four sets and
loses, and the research questions measure beliefs and calls, not set counts; per-set reward
is easy to rebuild from the events for anyone who wants it.

**D29 · 2026-10-18 · A game record format in fish-rules; the environment seeds only from the
game seed.**
`fish_rules.record` defines the record every component writes: the ruleset version, the
action encoding, the seed as a decimal string, the outcome, the winner and every action
(`docs/determinism.md` §8). It lives in fish-rules so the server (T3.2) writes the same
record without importing fish-env; the corpus schema (T1.6) wraps it rather than replacing
it. `replay_record` rejects a record from another ruleset version or encoding, or one whose
replay does not end as recorded. `FishEnv.reset(seed=s)` uses `s` as the game seed and
nothing else; without a seed it draws one from the operating system's secure source and
keeps it in `game_seed`, so an unseeded game is still reproducible from its record. The
environment uses no NumPy or Python random state, so PettingZoo's `np_random` plays no part.

**D30 · 2026-10-18 · Environment conformance: PettingZoo's checks, the golden games, 100%
coverage.**
The environment passes PettingZoo's `api_test` (wrapped and raw) and `seed_test` on every run,
with three of `api_test`'s advisory warnings allowed and the reasons written beside them. Every
golden game, given to the environment one seat action at a time, reproduces its actions and
its state hash after every agent step, and reference games from `fish_rules.playout` produce
identical action logs, so the environment and the reference driver apply the same mechanics
(R.4.2, R.8.9). fish-env joins fish-rules at 100% branch coverage in CI and `scripts/check.sh`.
`reset` now accepts and ignores `options`, because `api_test` passes options and expects an
environment without settings to accept them; D29's rejection of options is withdrawn.

**D31 · 2026-10-24 · One projection, in fish-rules, decides what every player sees.**
`fish_rules.view.project(state, seat, last_event)` gives a seat its own hand, every hand
size, the scored sets, the most recent event (with a call's true holders), the phase and
current player, the call being assigned, the choice in progress with only its own vote,
whether a window is open with only its own answer, the outcome, and its legal action indices
(R.2, R.4.3, R.5.2, R.8.3). The website and the environment both use it (Plan §3). It never
holds the seed, other hands, other seats' declarations or votes, or a window's priority
order: website players cannot see the priority order, and seeing it would tell a seat
whether its declaration will proceed. The most recent event is passed in, tracked with
`latest_event`, rather than stored in `State`, which would change the state hash and every
golden replay. Alternative: a projection per platform; two functions would drift, and a leak
in either would be invisible to the other's tests.

**D32 · 2026-10-24 · Leak tests change what is hidden and require the view not to move.**
A seat's view must be a function of what that seat may know. The leak tests check it
directly: at every step of random games and for every seat, they deal the other seats' cards
again among themselves with every hand size kept, replace the seed, and redraw other seats'
window answers and other members' votes, and the seat's view (legal actions included) must
not change. They also check that every seat sees the same public information, and that no
view holds an earlier event or a log-only record. Each kind of leak was introduced on
purpose once (another seat's cards, declaration or vote, the seed, others' window progress) to
confirm the tests catch it. The pre-pilot audit of what the server actually sends (T3.7)
builds on this; it does not replace it.

**D33 · 2026-10-24 · Views travel as fish-view-v1 JSON, written in fish-rules.**
The server sends each client its view as plain JSON written by `fish_rules.view.view_to_data`
(`docs/determinism.md` §10), so the website and the environment start from the same
projection and the same encoding of it. The layout is named `fish-view-v1` and frozen with
124 vectors from the golden games, covering every phase and every kind of event. The legal
action indices travel with the view, so the client disables illegal actions without any rules
logic (Plan §3). There is no `view_from_data`: nothing in Python reads views back, and the
client's TypeScript types come from the server's protocol models (T3.1), which mirror this
layout.

**D34 · 2026-10-24 · Agents observe fish-obs-v1: 648 bits, seat-relative, built from the view.**
`fish_rules.observation.encode(view)` writes everything in a seat's view as fixed blocks of
bits (`docs/determinism.md` §11): own hand, hand sizes, the state of each set, phase,
current player, the call being assigned, the choice in progress with the seat's own vote, the
seat's own window answer, the most recent event (a call's assignment and true holders card by
card), and the outcome. It encodes the view, never the state, so it cannot see more than the
projection allows. Seats are slots relative to the observer, in the same order as the action
layout, so one policy plays any seat and a nominate index points at the same teammate in the
observation and the action. Hand sizes are one-hot rather than counts, so every entry is 0 or
1. It lives in fish-rules so the baselines and the website's bots (T3.5) encode views the
same way without NumPy. Alternatives: a dict of arrays per field (policies flatten it
anyway); absolute seats (six copies of every pattern to learn). Frozen
with vectors as `fish-obs-v1`. The legal mask stays beside it, not inside it.

**D35 · 2026-10-24 · The environment observes through the projection.**
`FishEnv.observe` builds each agent's observation from `fish_rules.view.project`: the
`observation` entry is the view encoded as `fish-obs-v1` (648 bits) and the `action_mask`
marks the view's legal action indices. The environment keeps the most recent event from the
engine's records and passes it in, so agents see exactly what website players see (Plan §3),
and the leak tests on the projection cover the environment too. The hand-only placeholder
from T2.3 is gone, and with it the all-zero observation that PettingZoo's `api_test` warned
about.

**D36 · 2026-10-24 · Agents see a view and a generator, never the seed; fish-env is optional.**
An agent (`fish_agents.base.Agent`) is given its seat's view (`fish_rules.view`) and a random
generator, and returns an action index. It is never given the game seed, which would reveal
the deal. The generator for a decision comes from the game's `bot_policy` stream at index
event number × 6 + seat (`docs/determinism.md` §2); a seat deciding twice before the next
event keeps drawing from the same generator. A game played by seeded agents is therefore
reproduced from its seed alone, and the website's bots (T3.5) draw the same way. Two
games of the same agents on the same deal always play out the same way; an optional agent
seed can be added if an evaluation needs several plays of one deal. `fish_agents.play` runs
six agents in `FishEnv`; fish-env is an optional extra (`env`) of fish-agents, so the server,
which depends on fish-agents for its bots, never installs PettingZoo, Gymnasium or NumPy.
fish-agents joins the other packages at 100% branch coverage in CI.

**D37 · 2026-10-24 · B0 (b0-v1): uniform over legal actions, declaring in a window 1 time in
100.**
`fish_agents.b0.B0` chooses uniformly among its legal actions at every decision, except that
in a declaration window it passes and declares (a uniformly chosen set) only one time in 100.
Uniform play in windows declares about nine times in ten, so almost every window ends in a
call: in 200 measured games not one ask was made, which would leave the H1c placebo nothing
to learn from and the ask paths of the property tests unexercised. At 1 in 100, B0 games
average 35 asks and 7.6 calls, all finished, at about 23 games a second on one core. B0 looks
only at its legal actions and whether a window is open, so its choices reveal its hand only
through which actions are legal; a hand with fewer legal asks makes each of its asks
likelier, so the H1c placebo gain over B2 should be near zero but not exactly zero (T5.5 and
T6.4 must allow for this, for example by comparing against B0's exact action likelihood).
The definition is frozen as `b0-v1` and pinned by five frozen games.

**D38 · 2026-10-24 · The performance smoke: 1,000 B0 games per CI run, numbers kept.**
`scripts/bench_b0.py` plays B0-vs-B0 environment games and reports games per second,
microseconds per legal-mask computation, and the games' mean actions, asks and calls. CI's
performance job plays 1,000 games (about 45 seconds), shows the numbers in the run summary
and uploads them as the `performance` artifact. It fails only if the script fails: timings
vary between runner machines, so a slowdown is read from the trend rather than a fixed
threshold. The game statistics do not vary between machines, so a change in them is a change
in behaviour. First numbers, on the development container: 24 games a second, 16 µs per
mask, 418 actions, 36 asks and 7.6 calls per game.

**D39 · 2026-10-24 · The nightly soak: 100,000 B0 games, every R.9 check, in parallel.**
`scripts/soak_b0.py` plays B0-vs-B0 environment games across worker processes and checks every
state of every game: `check_consistency` (cards conserved, phase and pending state agree), the
R.9 invariants (the turn never falls to a player without cards, the current player can always
act, at most nine calls, the scoring team chooses and a correct call keeps the initiative),
event numbering, a proper end, and that the record replays to the same final state. The
nightly workflow runs 100,000 games on as many processes as the runner has cores. At about 17
checked games a second per core that is roughly 50 minutes on a 2-core runner (the repository
is private) and 25 on a 4-core one (once public), inside the 120-minute limit. It fails on the
first broken game and names its seed, so one command reproduces it. The run summary and a
`soak` artifact keep the numbers.

**D40 · 2026-10-24 · Legal indices are computed directly; per-seat sweeps get a smaller share.**
`fish_rules.action_index.legal_indices` built every legal action and encoded it, with full
input checks: 729 objects whenever a call was being assigned, for every seat at every step.
That was 85% of the cost of building a view. It now computes the indices phase by phase,
directly. Two tests prove it unchanged: at every step of random games the indices decode to
exactly the engine's legal actions, and at every state of every golden game, in every phase,
they equal the encoded legal actions; the frozen action-index, view and observation vectors
pass untouched. Views are 2.7 times faster to build, B0 games 3 times faster (77 a second
on the development container) and a legal mask 10 times faster (1.5 µs). The five test files
that check every seat at every step of whole games now run a fortieth of the profile's
examples (10 in dev, 25 in CI, 1,250 nightly) rather than a tenth; at a tenth, the nightly
profile would have asked them for 5,000 whole games each, past the job's 120-minute limit.

**D41 · 2026-10-24 · The engine is property-tested under website mechanics too.**
Every whole-game property test before T2.5 played environment games: a window after every
event, every seat answering, no timers. The website's mechanics were covered only by unit
tests. `test_website_machine.py` is a Hypothesis state machine that, from any seed,
interleaves Call presses that open windows on any turn, windows closed whoever has answered,
assignment and choice timeouts, legal seat actions, and arbitrary seat actions that may be
illegal. After every step it checks the consistency and R.9 invariants, that the engine
accepts a seat action exactly when its index is legal and that the legal indices equal the
encoded legal actions, and, for every seat, that the view ignores everything hidden from it
and encodes to an observation. At the end the actions must replay to the same final state.
Runs are up to 300 actions, a twentieth of the profile's examples (50 in CI). In 50 runs,
30 reached the end of a game, 21 had a call time out and 25 a choice time out. Letting a seat
that has already voted vote again was caught.

**D42 · 2026-10-24 · Games are checked through their logs, and a frozen digest is compared
across hash seeds.**
A game is its record (seed and actions, R.10.2), so the property tests now replay games from
the record as JSON text, not from the actions in memory: random playout games, finished or
cut short, and every website-mechanics run must replay to the same records and the same
state after every action. `scripts/replay_digest.py` hashes the replays of 300 fixed games
(100 each of playout, B0 and website mechanics: 109,224 actions) into one digest, frozen in
`packages/fish-agents/tests/vectors/replay_digest_v1.json`. CI's determinism job recomputes
it under `PYTHONHASHSEED` 0 and 4242 and compares the outputs, so a change in how any game
plays out, or a dependence on hash order anywhere from the deal to B0's choices, fails the
build. It takes about 10 seconds per run. Reversing the order of the seed tie-break changed
all three kinds' digests.

**D43 · 2026-10-24 · Every hash-seed and nightly run covers all three game packages.**
T2.1 asks for the suite to be run under two `PYTHONHASHSEED` values. CI ran only the
fish-rules tests that way, and the nightly profile only on fish-rules. The determinism job
now runs the fish-rules, fish-env and fish-agents tests under both seeds (about 10 more
seconds each), and a second nightly job runs fish-env and fish-agents at the nightly profile,
apart from the fish-rules job so neither nears its time limit. The server's tests are left
out of both: they hold no game logic yet. The first nightly-profile run of fish-env found a
wrong check in `test_conformance.py`: it required the run-out caller to hold cards, which
R.6.2 does not (R.9 makes run-out its exception). The engine was right; the check now
applies to turns only, and the failing game (seed 1759, policy seed 735) is kept as an
`@example`. `docs/testing.md` describes the whole suite.

**D44 · 2026-10-24 · The corpus design (T1.6).**
`docs/corpus.md` fixes what every website game records before the server writes one. The
log is the seed and the engine actions, each stamped on the server's monotonic clock when
its input arrived and when its update was sent, with its cause (a seat or a timer). Round
trips, rejected inputs, connections, handovers and bot delays are server log rows. Response
time is derived from the log by one function, never stored. Every play and consent table is
append-only; a withdrawal is a new consent row. The held-out cohort is drawn in blocks of 20
sign-ups, 3 per block from a frozen stream, so it is exactly 15% at every multiple of 20. A
game enters the corpus only if it was completed (finished or stopped at 1,000 asks) and
every person who held a seat in it is eligible; one ineligible person removes the whole game,
since their actions are in every other seat's history. The release keeps times relative to
the game's start and the month it was played, under per-release pseudonyms; contact data,
internal ids, wall-clock times and network identifiers never leave the server.

**D45 · 2026-10-25 · The corpus record (`fish-corpus-v1`) and the cohort draw
(`fish-cohort-v1`) live in fish-rules.**
Both are plain data and pure functions, so they sit with the rules, standard library only,
where the server, the research code and anyone reading the released corpus all use the same
definition. A corpus record is a game record plus the game's conditions, its six seats, per
action the received and sent times and the cause (a seat or a timer), and the server log
rows. `read_corpus_record` checks every field and replays the game; `corpus_record` refuses
to write a record that does not read. Response time and the record-level analysis flags are
functions of the record, never stored. Under website mechanics no call-entry freeze falls
inside a decision point (only the caller acts in one, and it ends with the call), so nothing
is subtracted for it. The format is for website games only; T5.4 will define the synthetic
set's. The cohort draw adds a seventh RNG stream, `cohort`, seeded by the cohort seed:
3 positions from a shuffle of each block of 20 sign-ups. Its vectors are checked in Python
and JavaScript.

**D46 · 2026-10-25 · The corpus tables (migration 0003).**
Ten tables and a sequence hold docs/corpus.md §2 to §5, defined once in `fish_server.db` and
created by migration 0003. A test compares the two with Alembic's autogenerate and fails on
any difference. Every table except `player_contacts` gets the append-only triggers, so a
game's ending is a row of its own (`game_endings`) rather than a column filled in later, and
contact addresses are the only rows that can be deleted. Check constraints repeat the
single-row rules of `fish-corpus-v1`; rules that need the whole game stay in
`fish_rules.corpus`. Nothing is stored twice: a note answer is keyed by seat, not person, and
whether a seat was bot-filled follows from its controller. Seeds are `numeric(20,0)`, because
a 64-bit unsigned seed does not fit `bigint`. Tests that named the head revision now read it
from the migration scripts.

**D47 · 2026-10-25 · Corpus membership and export (`fish_server.corpus_export`).**
Membership is one SQL query over the latest consent and age events, run at every export, so a
withdrawal or a new consent changes the next export with nothing edited. A game is exported
only if it ended under the rules, a person played in it, and every person in it is eligible
(and, for `--public`, consented to the release). Each record is built with `corpus_record`,
which reads it back and replays it, so the export stops on any stored game the log cannot
reproduce rather than write it. Release game ids follow start time; pseudonyms are 64 random
bits per person per export, never derived from internal ids, so two releases cannot be linked
by them. The export connects as the server's read-and-insert login. The website-mechanics
game driver moved from the fish-rules tests into `fish_rules.playout` as
`random_website_game`, so both packages' corpus tests use the same games.

**D48 · 2026-10-25 · The datasheet is planned before collection (T1.6 close-out).**
`docs/datasheet-plan.md` takes each question of *Datasheets for Datasets* (Gebru et al.,
2021) and says what answers it and when: most are fixed now by the corpus design, counts
come from the frozen export through `fish_rules.corpus` and are never counted by hand, and
the rest are written at release. Six questions need decisions outside the design (creators
and contact, funding and compensation, the ethics approval reference and impact analysis,
hosting and a DOI, whether older versions stay available after withdrawals, and how long raw
data is kept); they are listed there for T7.1. T1.6 is complete: the design
(`docs/corpus.md`), the record format and cohort draw (D44, D45), the tables (D46), the
membership and export (D47), and this plan.

**D49 · 2026-10-25 · Three packages are published, together, at one version (T2.6).**
fish-rules, fish-env and fish-agents go to PyPI, always released together at the same
version, and each requires its siblings at that minor version (`>=0.1,<0.2`). Alternatives:
independent versions (every combination would need testing, for no user benefit while the
three change together); one package (anyone wanting only the rules would install NumPy and
PettingZoo). Versions follow semantic versioning, so while at 0.x a minor release may change
the interface. fish-server and fish-research carry the `Private :: Do Not Upload` classifier,
which PyPI refuses, so they cannot be published by mistake. Each package's `__version__` is
read from its installed metadata, so there is one place to change it. The packages require
Python 3.14, as developed (D1); supporting older versions would mean CI on each of them, and
waits until someone needs it.

**D50 · 2026-10-25 · The packages are tested the way a stranger installs them.**
`scripts/check_install.py` builds the three packages, runs `twine check --strict`, installs
the wheels into an empty environment outside the repository with everything else from PyPI,
checks each imports from there at its declared version, and runs every Python block of the
READMEs PyPI shows and every example, from an empty folder with `python -I`. It runs in CI on
every pull request. Alternative: rely on the workspace's tests, which run against the
repository itself and so cannot notice a file missing from a wheel, a dependency declared
only in the workspace, or a README example that has stopped working.

**D51 · 2026-10-25 · The release documents itself, and tests hold the documents to the code.**
Four examples (`examples/`) run after `pip install` and in CI. The README is written for a
first-time reader. The Canonical Ruleset is copied into `docs/rules.md`, so the public
repository carries the rules it implements; a test requires it to number exactly the rules
the citation check traces and to carry `RULESET_VERSION`, and the planning document's copy
and this one change together. `CHANGELOG.md` and `CITATION.cff` (CFF 1.2.0) name each
release, and a test requires them to agree with the package version and with each other.

**D52 · 2026-10-25 · Releases are published from a version tag, by trusted publishing.**
Pushing `vX.Y.Z` runs `.github/workflows/release.yml`: it checks that the tagged commit is on
main and that the tag, the three versions, the changelog and the citation agree
(`scripts/check_release.py`); builds the files once, through the install check, and uploads
exactly the files that check installed and ran; publishes them to PyPI with `uv publish`;
then makes a GitHub release with the same files and the changelog entry as its text. PyPI
trusts the workflow through OIDC (trusted publishing). Each package publishes from its own
environment (`pypi-rules`, `pypi-env`, `pypi-agents`), since PyPI accepts only one pending
publisher per workflow and environment; only version tags may use them, and the first waits
for an approval, which covers the other two. Its actions are pinned to commits, since it
holds the right to publish. Alternatives: an API token in the repository's secrets (a
long-lived credential that anything able to read the secret could use); uploading by hand
(not repeatable, and the files would not be the ones CI checked). Uploads skip files already
on PyPI, so a run that fails halfway can be re-run. Running the workflow by hand rehearses a
release without publishing. With this, T2.6 is in place; the release itself is tagging v0.1.0
(`docs/runbooks/release.md`).

**D53 · 2026-10-26 · Layer 1 is exact, and works from one unknown: the deal before what is
remembered.**
Layer 1 (`fish_rules.deduce`, T2.7) names a seat for a card if and only if some deal fits
everything the seat has seen and remembers with the card there. Cards move only in public, so
every remembered fact becomes a constraint on the deal just before the first remembered event,
and full, last-k and no memory are the same computation on shorter runs. It takes a seat's
view and its remembered events, not the game state, so it can only use what the seat was
shown; the public view (no hand) is the same with the hand left out. Alternative: constraint
propagation alone (each fact applied to each card, repeated until nothing changes). That is
what the task's title suggested, but it misses deductions that need counting (three seats,
three cards, two of which can only be with two of them), and B1, RQ1's floor and RQ2's
certain-miss asks all need the exact answer.

**D54 · 2026-10-26 · The solver is one flow with lower bounds and one pass over its residual
graph's components.**
A deal that fits is a flow: each card dealt once, each seat its hand size, each "held one of
these" constraint at least one card. One maximum flow (after the standard reduction of lower
bounds) finds a deal; every other deal differs by residual cycles, so a card can be with a
seat if and only if the flow puts it there or the edge's ends share a strongly connected
component. About 1 ms per deduction, in the standard library. Alternatives: enumerating deals
(far too many); asking a flow, SAT or integer-programming solver about each card and seat
(270 questions where one suffices, and fish-rules takes no dependencies, D2).

**D55 · 2026-10-26 · Exactness is checked by replaying other deals through the engine.**
Besides checking that the truth is always named, the tests take deals that put a card with
another named seat and play the game's own actions from them in the engine, requiring every
public record and the seat's every view to be unchanged. That checks Layer 1 against the
rules themselves rather than against its own list of facts, so a fact the list missed fails
it. The tests were run against four deliberately broken versions first, and caught each. They
take a smaller share of Hypothesis examples than other whole-game tests (a hundred-and-
sixtieth, 312 games nightly) to keep the nightly fish-rules job inside its limit, and a
separate nightly job checks the same on 3,000 B0 games (`scripts/soak_deduce.py`).

**D56 · 2026-10-26 · Layer 1 is used through a tracker, and over records (T2.7 close-out).**
Agents pass their views to `Tracker`, which remembers each event once, keeps the last k when
asked (ready for T2.8's memory wrapper), and starts a new run after a gap, since only an
unbroken run says where cards are. Analysis uses `knowledge` (a seat's deduction at the deal
and after every event, where beliefs are scored) and `certain_misses` (RQ2), both for any
memory length; when a call and its after-call choice come from one action, they are one
decision point. Layer 1 is listed under Unreleased in the changelog and ships in 0.2.0, with
the memory wrapper (T2.8), rather than in a release of its own. T2.7 is complete:
`docs/deduction.md` describes it.

**D57 · 2026-10-27 · k counts events, not views.**
Last-k memory (T2.8) keeps the latest k events: asks, calls and after-call choices. A seat is
shown each event in several views (the window after it, the turn, a call's assignment), and
how many depends on the platform: the environment asks every seat in every window, the
website opens a window only when someone presses Call (R.8.9). Counted in views, the same k
would mean less memory in benchmark games than in corpus games; counted in events, it means
the same on both, and it is what Layer 1's tracker already counts (D56). The corpus's `k`
records events. Alternative: views, the unit an agent is handed; rejected for the reason
above.

**D58 · 2026-10-27 · Memory belongs to the agent, which is shown every view.**
`fish_agents.memory` gives a seat a `Memory` (its remembered events, the view that first
showed each, and Layer 1 from exactly those), and `Remembering(agent, setting)` makes an agent
with `act(view, memory, rng)` an ordinary `Agent` with one memory per seat. To remember events
others cause, an agent must see views it does not act on, so `Observer` (`observe(view)`) is
added and `play_game` shows every observer its seat's view after every action; this draws no
randomness, so an agent that ignores its memory plays B0's games exactly. Like the tracker,
memory keeps an unbroken run and starts again after a missed view. The module needs only
fish-rules, so the server's bots can use it (T3.5). Alternatives: replaying the game's records
for the agent (it would see more than it was shown if it missed views, and the server has no
such records for a bot); keeping memory in the engine (Plan §3: memory is the player's, and
the rules must be the same under every setting).

**D59 · 2026-10-27 · The environment puts memory in `infos`, not in the observation space.**
`fish_env.memory_env(remembered)` adds, to each agent's `infos` entry, the observations it had
just after each event it remembers: `int8`, shape `(n, 648)`, oldest first. The observation
and action spaces stay `fish_env.env()`'s, so policies and conformance tests written for it
run unchanged, and a learner chooses its own encoding of the past (stacked, recurrent,
attention). Alternatives: a fixed-shape stacked observation (full memory has no bound, and a
padded maximum would be most of every observation); a Gymnasium `Sequence` space (poorly
supported by PettingZoo's tests and by learning libraries).

**D60 · 2026-10-27 · 0.2.0: Layer 1 and memory (T2.8 close-out).**
T2.7's deduction and T2.8's memory are released together as 0.2.0, as D56 planned; the three
packages require each other at 0.2. No frozen encoding changed, so 0.1.0's games replay
identically. The code supports every Python 3.14 release: CI's 3.14.0 refuses the slotted,
frozen dataclass form for classes with no fields, so the four field-less control actions
declare empty `__slots__` themselves. T2.8 is complete: `docs/memory.md` describes it.

**D61 · 2026-10-28 · The table: the website's mechanics around the engine, on a passed-in clock.**
`fish_server.table` turns presses, seat actions, connections and the passing of time into
engine actions and log rows; it reads no clock and does no input or output, so every website
rule is tested at exact times (T3.1). A press names its set, so it is one input: `OpenWindow`
and the presser's `Declare` together. A timer's outcome is recorded at its deadline, not when
it was noticed, and every input first fires the timers due by its arrival, so the log holds
things in the order they happened on the server clock (R.8.5). On a turn the current player
may only ask: R.4.3 makes the website's calls start with a press. The turn timer stops for a
window, an assignment or a choice instead of pausing, because on the website each of them
ends in a new turn, which starts a fresh 60 seconds (R.8.4). Alternatives: timers as asyncio
tasks that apply their action when they wake (the recorded time would be when the loop got to
it, and tests would need real time); letting the current player send `Call` on a turn (the
engine allows it, but the website's rules route every call through a window).

**D62 · 2026-10-28 · People start out waiting to connect; handovers release their person.**
A person has the same 30 seconds to connect at the deal as to reconnect later, so a seat
whose player never arrives is handed over rather than stalling the table; when the turn timer
and the reconnection run out together, the turn timeout is the reason recorded. The table is
given the bot that replaces people (`Controller`); until T3.5 brings B1 and its delays
(R.8.8) it is a stand-in, `b0-v1`, that waits 2 seconds and chooses among the actions the
website allows. A person whose seat is handed over is told once and released to the lobby,
since R.8.4 says they do not reclaim it. Alternatives: waiting for every player before the
deal (one missing player would hold five); keeping the person attached as a spectator (they
could not play again until the game ended).

**D63 · 2026-10-28 · Protocol 2: action indices, the website's own lists, strict parsing.**
Seat actions travel as `fish-action-index-v1` indices from the player's own seat, so the
client needs no rules and the encoding is the frozen one agents use. Each `update` carries
the view exactly as `fish-view-v1` (D33; the `View` model is checked against all 124 vectors
and every view of random games) plus `actions` and `pressable`, the website's lists, because
the view's `legal` is the environment's mask, with direct calls and passes. Timers travel as
milliseconds left, since the client's clock is not the server's. Client messages are parsed
strictly: no strings for numbers, no booleans, no unknown fields. A table's start is its
first `update`, not a message of its own. Alternatives: actions as `fish-actions-v1` objects
(more to validate, and a second encoding for the client to build); changing `fish-view-v1`
to carry the website's lists (it is frozen, and the environment shares it).

**D64 · 2026-10-28 · Sign-in by emailed link, sent through Resend.**
No passwords: a link, valid once for 15 minutes, starts a 30-day session in an `HttpOnly`
cookie. The link opens a page with one button, because mail scanners open links by
themselves and would use them up. Only SHA-256 hashes of links and sessions are stored, and
since the server's login may only insert (D15), using a link and ending a session are rows of
their own, made at most once by a primary key. The first sign-in makes the player and draws
the cohort at once (corpus.md §2.1); a transaction lock on the address keeps two first
sign-ins from making two players. Sign-in tables, like contact addresses, are `PRIVATE`:
never exported, and removable. Email goes through Resend (a sending subdomain,
`mail.thedefinitivesanjeevexperience.com`; free for 3,000 a month and 100 a day), called with
the standard library, with limits of 3 links per address in 15 minutes, 10 requests per
network address an hour and 90 emails a day. Alternatives: Amazon SES (cheaper at volume, but
an AWS account and a sandbox to leave); Postmark ($15 a month); passwords (resets need email
anyway, and a password store is a liability); a link that signs in on opening (scanners).

**D65 · 2026-10-28 · Matchmaking: two solo queues, rooms by code, seats drawn at random.**
The solo queue is two queues, the held-out cohort's and everyone else's, so cohort players
meet only each other and a table from the cohort queue is a cohort table (corpus.md §2.1).
Groups use six-character room codes without look-alike characters; a group table is never a
cohort table, so mixed games stay out of the cohort test set (§6). A table forms as soon as
six wait together, from those who waited longest. Seats and seeds come from the operating
system's randomness, so nobody can choose a partner or predict a deal. Alternatives: one
queue with cohort players skipped over (the same result, harder to reason about); seating in
join order (friends who join together would be partners).

**D66 · 2026-10-28 · One process, games in memory, each game one task.**
The server runs as one process with one event loop (D10's single $7 instance). Each game is
one task that takes its inputs from a queue in the order they arrive and stamps each with the
server clock as it takes it, so R.8.7's "in the order it receives them" holds by construction,
and sleeps until the next timer, bot action or ping. Each connection sends from its own queue,
so a slow client delays nobody; an action counts as sent once its update is in every
connected seat's queue (corpus.md §5.1). Rows are written in order by one writer per game,
from a thread, so the database never blocks the loop. A restart ends games in progress; their
rows stay without an ending, for T3.2 to mark abandoned. This settles T2.1's open question of
how game state and queues are held. Alternatives: game state in the database or Redis, to
survive restarts and allow several processes (much more machinery for a pilot of a few
tables, and every action would wait on a round trip); a lock around a shared state instead of
a task per game (ordering by lock acquisition is not arrival order).

**D67 · 2026-10-28 · T3.1 close-out: a whole game, end to end, as the test of the server.**
`test_end_to_end.py` starts the real server on a real port; six scripted players sign in by
cookie, are matched by the solo queue, play a whole game over real WebSockets, answering
pings; and the corpus export reads the game back from the database as a `fish-corpus-v1`
record that replays to the same end, with response times and round trips. It takes about ten
seconds, mostly declaration windows. R.8.4 and R.8.5 are now cited by tests; R.2.5, R.2.6
(T3.4) and R.8.8 (T3.5) remain owed. `scripts/try_server.py` checks a deployed server the way
a player reaches it. T3.1 is complete: `docs/server.md` describes it.

**D68 · 2026-10-28 · Consent as the approved documents set it: per seat, with withdrawals.**
T1.6's consent design (D44 to D47) did not follow the approved Consent Screen (§3) and
Research Plan (§6): it kept each player's latest consent and age events, with fields the
screen does not ask for (`research_use`, `public_release`, `no_notes`) and none for US
residence, made a withdrawal a consent row that a later acceptance would undo, and decided
membership at export from each player's latest events, so a game could not say which text
its players had accepted. Migration 0005 replaces it before any study data exists:
`consents` holds each acceptance with the screen's version and its three confirmations;
`withdrawals` is a record of its own, with its channel; and `seat_consents` copies each
person's latest acceptance onto their seat when the game starts. A corpus game is one whose
every person's seat has flags and none of whose people has withdrawn. Everyone who plays has
agreed to the CC BY 4.0 release, so the export has no separate public mode. Alternative:
keeping T1.6's tables and rewording the approved documents to match (they were approved as
written, and the seat flags are what lets a game show the consent it was played under).

**D69 · 2026-10-28 · The corpus record carries the seat flags: `fish-corpus-v2`.**
The Research Plan (§6) lists each seat's consent, age-eligibility, residence and
outside-communication flags among what is released, so each person's seat in the record has
`consent`: the version of the text and the three confirmations, all true, as copied when the
game started (D68); a bot's seat has `null`. The reader refuses a person's seat without them.
Adding a field changes the record's shape, so the format takes a new name (D45), and
`fish-corpus-v1` is retired: no game was recorded in it, so nothing has to read it. It ships
in fish-rules' next release. Alternative: leaving the flags out and representing consent only
by membership (a released game could not show what its players had accepted).

**D70 · 2026-10-28 · The acceptance travels with the sign-in link; only those who may play wait.**
The consent screen comes before the email field (Consent Screen §2), so a new person accepts
before they are a player. The version they accepted travels with their sign-in link and
becomes a row of `consents` when the link is used: nothing about them is stored before they
press Continue, and nothing at all if they never use the link. A signed-in player accepts a
new version with `POST /consent`; the site shows one version, set by `FISH_CONSENT_VERSION`
(`v1.0`, or `v1.0-pilot` on staging), and the server refuses an acceptance of any other or
with a box unticked. Withdrawing is `POST /withdraw` with a JSON confirmation, or
`python -m fish_server.withdraw` for a request by email; it is recorded once. The lobby lets in
only a player who has accepted the current version and not withdrawn: a withdrawn player's
new games would leave the corpus and take five other people's games with them. JSON bodies
also keep other sites from submitting these forms for a signed-in player. Alternatives:
recording the acceptance on Continue before the email (it would belong to nobody, or need a
cookie before consent); letting a withdrawn player play on (the cost falls on others).

**D71 · 2026-10-28 · Games that cannot go on end `abandoned`, and a log never has a gap.**
A game in the server's memory ends early in three ways, each recorded as `abandoned`
(corpus.md §3) and told to its players. On shutdown (a deploy, a restart) the server stops
every game, writes its rows and its ending. A write that fails is retried for about a minute,
enough for a database restart or failover; if it never succeeds the game is stopped and
nothing more of it is written, because a later row after a missing one would make a log that
cannot replay. A crash leaves a game with no ending, so at start and every minute the server
marks `abandoned` each game with no ending, not running in it, that has written nothing for
five minutes: a live game writes a round trip per person every 5 seconds and its bots act
every few seconds, so during a deploy, when the old server still runs its games, none of them
is caught. Before any ending is written the stored actions are counted and their numbers
checked; a game with a gap ends `abandoned`, since the export would otherwise stop on it.
Alternatives: marking every game without an ending at start (it would abandon the old
server's live games during a zero-downtime deploy); recording which process runs each game
(a column on an append-only table for something a quiet-time rule settles); buffering rows in
memory without limit while the database is down (a crash would lose them, and the game would
go on unrecorded).

**D72 · 2026-10-28 · The note-taking question: protocol 3, asked of those still seated.**
When the rules end a game, the server asks each person who still holds their seat and is
connected "Did you take notes during this game?" (`note_question`, question `v1`), and writes
their `note_answer` (`yes`, `no` or `declined`) for that seat, once. The question waits for an
answer only while the player stays connected and does not start another game; otherwise the
seat is `unanswered`, as corpus.md §4.2 counts it. A person a bot replaced is not asked: their
seat's play was partly the bot's, and the handover already flags the game. Abandoned games ask
nothing, since they never enter the corpus. The two messages change the protocol, now
version 3. Alternatives: asking everyone who ever held a seat (the released person may be
playing another game by then); asking before the final update (the game's end would wait on
the answer).

**D73 · 2026-10-28 · T3.2 close-out: the website end to end, consent to corpus.**
`test_end_to_end.py` now reaches the real server as a browser would: six people accept the
consent screen, ask for a sign-in link over HTTP, use it, connect with the cookie, are
matched by the solo queue, play a whole game and answer the note-taking question; the export
reads the game back with every seat's consent flags and note, and leaves it out once one of
them withdraws on the website. A second test stops the server mid-game as a deploy does.
uvicorn closes every WebSocket with 1012 (service restart) before the app's shutdown runs,
so players learn of a restart from that code, which the client (T3.4) shows, not from a
message; the game then ends `abandoned`, as D71 says. T3.2 is complete: the consent
redesign (D68–D70), endings and the log (D71), and the note-taking question (D72) are in
`docs/server.md` and `docs/corpus.md`.

**D74 · 2026-11-01 · The age gate is the consent screen's first confirmation.**
T3.3 was planned as "Age gate (all participants 18+)". Under the approved Consent Screen it is
the first of the three confirmations: "I live in the United States and I am a legal adult
where I live: 18 or older (19 or older in Alabama or Nebraska; 21 or older in Mississippi)".
Nobody plays without ticking it (D70), and the server stores it with every acceptance and
copies it to every seat (D68, D69). No birth date is asked: the text promises that we never
collect age, and a date would add a record to protect without making the attestation any
truer. Alternative: a birth-date field (collects what the consent text says we do not).

**D75 · 2026-11-01 · The server serves the web client.**
The image builds the client in a Node stage and keeps only `client/dist`; `fish_server.pages`
answers `/`, `/account` and `/information` with its `index.html` (never cached) and serves
`/assets/` (cached for good: the names carry a hash of the contents). Every other path is
404, so a mistyped endpoint is never answered with a page; the client's list of pages and the
server's are checked against each other. One service and one address keep the `HttpOnly`
session cookie working with nothing to configure, and the sign-in link's redirect to `/` now
lands on the client. Locally, Vite serves the live client and forwards the server's paths.
Alternatives: a separate static site (a second service, and cross-site cookies); serving the
client for every unknown path (a typo in an endpoint would answer 200 with a page).

**D76 · 2026-11-01 · The study texts live in the client, word for word, by version.**
`client/src/study/texts.ts` holds each text as typed data, and the pilot is built from the
same sentences as v1.0 with exactly the eight parts of Consent Screen §4 swapped, so the rest
is word for word by construction; both were compared line by line with the approved doc. A
version is never edited (typo fixes aside), so anyone can reread exactly what they accepted.
`versions.json` beside the texts and `fish_server.study` list the same versions and last days,
and tests on both sides check that they agree; the server refuses to start with a
`FISH_CONSENT_VERSION` it has no text for. Alternatives: Markdown files rendered at run time
(a parser, and a second shape to keep in step); the server sending the text (an old version
would still have to be kept somewhere, and the client could not check it).

**D77 · 2026-11-01 · Withdrawing on the website closes at the end of the text's last day.**
"You can withdraw until 14 February 2027" (31 March 2027 for the pilot) is read as the end of
that day in US Eastern time, where the study runs. `GET /study` says the day and whether
withdrawing is open; after it the account page shows when it closed instead of the button,
and `POST /withdraw` answers 409. A request by email has no deadline in code: the researcher
decides, as Consent Screen §3 allows for the extra games in March. Alternative: midnight UTC
(seven hours early for every participant).

**D78 · 2026-11-01 · Returning players accept again; T3.3 close-out.**
Anyone without a session sees the consent screen, so a returning player whose session has
expired ticks the boxes again and the new acceptance rides their sign-in link: one more row of
`consents`, and no way to sign in without an acceptance. A signed-in player whose accepted
text is not the one shown accepts the new one with `POST /consent` before their next game.
The account page's withdrawal asks for confirmation in words true under both texts. The
website is tested end to end in Chromium (`test_browser.py`, marked `browser`, run by
`check.sh` and CI after the client is built): the key points fit on the first screen at phone
width in both texts and colour schemes, and one person accepts, signs in, rereads, withdraws
and signs out, with the database checked at each step. Alternative: a "Sign in" shortcut for
returning players (a new person could make an account without accepting).

**D79 · 2026-11-02 · Game nights: Sundays for everyone, alternate Wednesdays for each group.**
Tables of six fill only when people come at once, so the study has scheduled nights (Research
Plan §3; docs/recruitment.md §3): every Sunday, 8–10 pm Eastern, from 13 December to
14 February, and every other Wednesday for each of the two groups, none on 24–25 December or
31 December – 1 January. The held-out cohort is about 15% of sign-ups and plays only with
itself, so it needs nights of its own; giving the other group alternate Wednesdays too means
every player is told of "your group's game nights", and nobody learns which group is held out.
The pace is 110 corpus games a week; two full weeks short add a Friday night. Alternatives:
cohort-only nights announced as such (it would tell people their group); one weekly night
(the cohort's tables would rarely fill).

**D80 · 2026-11-02 · Each site has one address of its own, and `onrender.com` is switched off.**
Invitations link to `fish.` (the study) and `fish-pilot.` (the pilot, on staging) under the
researcher's domain, sign-in links point there (`FISH_PUBLIC_URL`), and the Render address
answers 404 (`renderSubdomainPolicy: disabled`). A second address for the same site would
split people's sessions between them, and an unfamiliar `onrender.com` link in an email reads
as a phishing attempt. `test_blueprint.py` holds each service's `FISH_PUBLIC_URL` to its one
domain. Alternative: keeping both addresses and redirecting in the server (more code for the
same result).

**D81 · 2026-11-02 · Invitations are sent word for word from the recruitment page.**
Every message is in docs/recruitment.md before it is sent, and `scripts/broadcast.py` takes
its words from there and nowhere else, so what was sent is what the datasheet can quote. It
sends only to the lists a message's heading names (or a Test list), refuses anything left
unfilled, builds each week's game nights from the schedule (whose weekdays it checks), and
makes a draft unless told to schedule. Bulk email goes through Resend Broadcasts from its own
subdomain, `news.`, with an unsubscribe link, so that complaints about invitations cannot slow
sign-in links from `mail.`. The full-access key it needs stays in the researcher's keychain.
Alternatives: pasting messages into Resend's editor (the sent words could drift from the
page); sending from a personal Gmail (about 500 a day, and the spam folder).

**D82 · 2026-11-02 · Players reach the game-night lists from the Render Shell, by group.**
Only the study database knows who has accepted, who has withdrawn and who is in the cohort,
and it is reachable only inside Render, so `python -m fish_server.audience` runs in the
production Shell before each Monday's email. It puts each player in their group's segment and
takes everyone who withdrew out of every list, invitations included, so no one is invited to
play who can no longer play. It never changes a subscription: an unsubscribed contact stays
unsubscribed. The key is typed at a prompt and never stored on the server, and it prints
counts, never addresses. The pilot site refuses it. Alternatives: a full-access key in the
server's settings (a leaked server would expose the contact lists); exporting a CSV of
addresses to the researcher's computer (another copy of the email list to delete).

**D83 · 2026-11-02 · Progress is counted as the export counts; T4.1 close-out.**
`python -m fish_server.stats` counts corpus games with the export's own membership rule
(`corpus_export.membership`, now shared), so a withdrawal lowers past weeks as it lowers the
corpus, and reports each Eastern week's pace against 110, bot handovers (T4.4) and, on the
pilot site, how long games take (M3's `{N}`). T4.1's tools are complete: the schedule and
messages (D79, D81), the sites' addresses (D80), the lists (D82) and the counts; recruitment
itself runs from 16 November to 9 February as docs/recruitment.md §2 sets out.

**D84 · 2026-11-02 · Three Resend lists, not five (changes D81, D82).**
Resend's free marketing plan allows three segments. The Test list goes, since each draft can
send a test copy to the researcher ("Send test email"), and the Gov School and Pool lists
become one, `Invited`: until 7 December it holds only the Gov School group, which is exactly
who M1 and M2 are for, and the rest of the pool joins it before M3. Every later invitation is
then one broadcast to one list, so someone on both of the researcher's lists is one contact
and gets each message once. The Players lists stay two, because each group has its own
Wednesday nights. `scripts/broadcast.py` sends a message only to its heading's list, and
`python -m fish_server.audience` takes withdrawn players out of `Invited`. About 950 people
are invited in all, chosen from the willing pool, so the free plan's 1,000 contacts also hold
every invitation and every player. Alternative: the paid marketing plan, for more segments
and the whole pool of about 5,000 (more invitations than the study needs to manage).

**D85 · 2026-11-02 · B1 (b1-v1) calls only what it can prove, at every memory setting.**
B1 calls a set exactly when Layer 1 shows all six cards with its team, asks the likeliest ask
with each card's possible holders weighted equally, and breaks only ties with its generator;
on the website, `would_call` presses Call for the same certain calls (R.8.8). With little
memory such calls are rare, so six B1s often reach 1,000 asks: in 10 games each, all
finished at full memory, 5 at last-8, 4 at last-2 and none with no memory, while against three
B0s B1 finished and won every game at every setting. T6.7 reports the finished share at each
setting, and the website should end a game once only bots are left (T3.5), so no B1-only table
plays on to 1,000 asks. The definition is frozen as `b1-v1`, pinned by five games. Alternative:
also calling when the chance of being right (equal weights) clears a fixed bar. Games then
finished more often, but at 1/16 and 1/64 full-memory B1 beat B0 only 5 and 4 times in 10,
every call could be wrong, and the bar would be a free parameter of the baseline.

**D86 · 2026-11-02 · B1 is evaluated nightly, at four memory settings, against three opponents.**
`scripts/eval_b1.py` plays B1 with full, last-8, last-2 and no memory against three B0s,
against three full-memory B1s (each seed played with B1 as either team, so seat and first
player cancel out) and against itself, 200 seeds each, and reports finished games, B1's win
share of the finished ones with a 95% Wilson interval, asks, and its proved and forced calls.
The same run is the soak: every game gets the B0 soak's R.9 checks (`check_record`, now
shared) and a replayed record, and a call B1 proved that was wrong fails the night. Win
shares count finished games only, since R.8.2 excludes the rest. In 40 seeds, B1 won every
game against B0 at every setting and lost every game to full-memory B1 at every lower one, and
every proved call was right. Alternative: a separate soak of B1 self-play. It would check
fewer kinds of game than the evaluation already plays.

**D87 · 2026-11-02 · T5.2 close-out: B1 is ready for the website's bots.**
B1 (`b1-v1`) decides from Layer 1 alone (D85), is pinned by five games, presses Call on the
website through `would_call`, takes about 1.2 ms a decision (the performance smoke), and is
evaluated and checked every night (D86). What T3.5 takes from it: `b1(MemorySetting.last_k(k))`
as the bot, shown every view; `would_call` after every event, with the decision dropped if a
window, assignment or choice has begun when its delay ends (R.8.8); and the draws of both from
the seat's `bot_policy` generator, so a website game's bots replay from its seed. The value of
k, and what happens to a game with no people left, are T3.5's to settle.

**D88 · 2026-11-03 · The client names cards and action numbers itself, checked against the
frozen vectors.**
The game screens (T3.4) show cards and offer the actions in `update.actions`, so the client
reads action numbers (`fish-action-index-v1`) and card numbers (§6 of determinism.md) in
`client/src/game`. It decides nothing: which actions a player may take still comes only from
the server. Its tests read `action_index_v1.json` and `deal_v1.json` from fish-rules' vectors
(through `import.meta.glob`, so the image's client build, which has only `client/`, never
needs them) and check all 913 numbers for a seat on each team, both ways. Alternative: the
server sending each action already described. It would make every update several times
larger, for what a hundred lines of client code and a frozen layout give.

**D89 · 2026-11-03 · One game connection per page, drawn a message at a time, retried for
30 seconds.**
`client/src/game/connection.ts` holds the page's one WebSocket to `/ws`: it sends
`client_hello` with its own `PROTOCOL_VERSION` (a server test checks it matches), answers each
`ping` before anything is drawn, and keeps the latest lobby, update, question, rejection and
error. `useGame` draws each message with `flushSync`, so two messages that arrive back to back
are both shown rather than batched into one render (R.2.6; T3.7 checks the client adds no
delay). A connection that drops is tried again after 1, 2, 4, 8 and 15 seconds, 30 in all, the
time a seat is held (R.8.4); the server then sends the game where it stands. It is not tried
again when the server refused it (1008: signed out, or an older page, which must reload) or
closed it because Fish was opened elsewhere (1000), so two tabs never take a game back and
forth. A restart (1012) says so. Alternative: retrying forever. A player whose seat has gone
to a bot gains nothing from it, and an idle tab would keep reconnecting.

**D90 · 2026-11-03 · The table shows seats 1 to 6, from the player's side, and only the latest
event.**
On screen, seats are numbered 1 to 6 (seat 0 in the data is "1") and named from the player's
side: "You", "Teammate 3", "Opponent 5", so no one needs to know the data's numbering, and
the study collects no names to show instead. The other team's three seats sit above the
player's team, each with its hand size, a "bot" label where a bot plays it (never which
kind), and, at the current player's seat, the turn timer (R.2.6). Below them is the most
recent event in one sentence, with a call's six true holders (R.2.3), and nothing older
(R.2.2); then what the game waits for, where a window says only that a call was declared
(R.8.3). Timers count down on the device's clock from the `ms_left` of the latest update,
so each update corrects any drift. Alternative: seats drawn around an oval table. It does not
fit a phone's width with six names, hand sizes and a timer.

**D91 · 2026-11-03 · Every action is chosen, then confirmed, from what the server offers.**
The table offers exactly `update.actions` and `update.pressable` (`client/src/game/offers.ts`),
sorted into asks by opponent, a call to assign, teammates to choose or vote for, and sets to
name in run-out or to press Call on. An ask is a target, then a card, then "Ask Opponent 4 for
the 5♣"; Call is a set, then "Call Low clubs (2–7)", and the press carries the last event the
player saw (R.8.7). A call's six cards are a grid, one row per card and one column per
teammate, with the player's own cards already theirs, and "Make the call" waits for all six
(R.4.3). Once something is sent, the buttons wait for the next update or a rejection, so a
double tap sends it once; a rejection says why in plain words, and a discarded action says a
call was declared first (R.8.3). Alternative: acting on the first tap. A mistaken ask passes
the turn and a mistaken call scores the set for the other team, so one more tap is worth it.

**D92 · 2026-11-03 · After a game: how it ended, then the question, then the lobby.**
When the server sends a player back to the lobby, the client keeps the game's last update to
say how it ended: the result and the sets each team scored; that a bot took over their seat
(their seat among the update's bots, R.8.4); or that the game had to stop, in the words of the
error the server sent at the table. The note-taking question comes next, in the server's own
text, with "Yes", "No" and "Prefer not to say" (`declined`), and the lobby waits until it is
answered, so a player who goes on playing has always been asked (docs/corpus.md §4.2). The
ending stays above the lobby until the player asks for a table. Alternative: a lobby button
beside the question. A player leaving would then go unasked, and `unanswered` is meant for
people who close the page.

**D93 · 2026-11-03 · A room has a link as well as a code; T3.4 close-out.**
The consent text says the study records "whether you joined a game through a link shared
with friends", so a room shows a link, `/?room=CODE`, beside its code, with *Copy link*. The
link opens the front page; once signed in, the lobby has the code filled in and the player
presses *Join*, after which the code leaves the address so a reload does not use it again.
Someone signing in for the first time arrives from the emailed link on a fresh page, without
the code, and opens the room link again or types it. A group game is flagged the same however its players joined. T3.4 is complete: the lobby, the
table, every action, the end of a game and the connection (D88 to D92), described in
`docs/client.md`, and played end to end by six people in a browser on every CI run.
Alternative: joining as soon as the link opens. A link sent to the wrong person would seat
them at once; one tap on *Join* costs little.

**D94 · 2026-11-03 · Bot waits come from the seed, and every one is recorded.**
R.8.8 has bots wait 1.5 to 4 seconds before every action and every Call press until pilot
data exists. `fish_server.bots` draws each wait uniformly, in whole microseconds, from the
game's `bot_delay` stream at event number x 6 + seat (determinism.md §2), so a game's bot
timing follows from its seed like everything else in it. Each wait is a `bot_delay` row when
it ends: not dropped if the bot then acted, dropped if the game moved on first (a press opened
a window, a timer fired), and the bot then waits afresh for the new state. Alternative: a
wait drawn from the operating system. The bots' timing could then not be reproduced, and
RQ1's sensitivity set includes games with bot seats.

**D95 · 2026-11-03 · The website's bot is B1 remembering the latest 8 events, from the moment
it takes the seat.**
A person who is away for 30 seconds or lets the turn timer run out is replaced by `b1-v1`
with last-8 memory (R.8.4; T3.5), and the handover row records exactly that. Bots only ever
replace people: a table still needs six to start (Research Plan §5). Eight events is about a
round of the table; in T5.2's evaluation B1 at last-8 beat B0 in every game and lost every
game to full-memory B1. The bot is shown every view its seat is shown from the moment it
takes it, as a player sitting down would be, not the events before. It chooses among the
actions the website allows, passed to B1 as the view's legal actions, so on a turn it asks
(a call starts with a press, R.4.3), and its random choices come from the game's
`bot_policy` stream (`fish_agents.PolicyStreams`), so a game replays from its seed with the
bots' play in it. Alternatives: full memory, which no person playing without notes has;
and handing the bot the person's last views, which no player taking a seat would get.

**D96 · 2026-11-03 · A bot presses Call only for a call it can prove, decided after every
event.**
R.8.8 has each bot decide after every event whether to declare. The website's B1 decides
with `would_call`, which names a set only when what it remembers proves all six cards are
with its team, and only on a turn; it decides too on taking a seat. The press waits its
delay and is made only if the decision is still about the current events and no window,
assignment, choice or run-out is in progress, so a decision another event overtook (even a
bot's own ask in the same instant) is dropped and made afresh. This also covers R.9 on the
website: a turn offers only asks, and a player with no ask holds only whole sets, which B1
always proves. Every call a bot pressed for in the random server games is right. Alternative:
pressing for calls B1 thinks likely. That is not the B1 frozen in D85, and a wrong call by a
bot scores a set for the other team in a game people are playing.

**D97 · 2026-11-03 · A game nobody is left in ends abandoned.**
When a bot replaces the last person at a table (R.8.4), the game stops in that instant, no bot
acting after, and is written `abandoned`, like a game a restart stopped (corpus.md §3). Nobody
is watching it; six B1s with last-8 memory reach 1,000 asks in a third to a half of their games
(D85, D86), which would hold a game open for an hour; and it could not enter RQ2's set, which
has no handovers. No rule changes: R.8.4 hands the seat to a bot, and stopping a game is the
server's, not the rules'. Alternative: playing it out at bot speed, for RQ1's sensitivity set.
Its last part would be bots alone, whose actions are not scored, at the cost of a game's worth
of server time.

**D98 · 2026-11-03 · T3.5 close-out: B1 replaces people on the website.**
A person away for 30 seconds or out of turn time is replaced by `b1-v1` with last-8 memory
(D95), which waits 1.5 to 4 seconds from the seed before each action and press (D94),
presses Call only for calls it can prove (D96), and a game it is left alone in ends
`abandoned` (D97). Bots never fill an empty seat: a table needs six people (Research Plan
§5), so the corpus's `bot_filled` is never true for a website game, and RQ1's bot-seat
sensitivity set is the games with a handover. Checked by `test_bots.py`, `test_game.py`
(and nightly, 1,250 whole games), and end to end over real sockets with a person who leaves.
The pilot's response times (T4.2) will replace the uniform waits; only `draw_delay` changes.

**D99 · 2026-11-03 · Coming back: the game as it stands, or a word on what happened.**
A person who reconnects within the 30 seconds of R.8.4 is sent their seat's update at once,
the same as anyone's after a change: the view, the actions and presses open to them, and the
timers, the turn timer not restarted, so being away never buys time. The view holds only the
latest event (R.2.2), so nothing they missed is replayed. A person released while away, by a
handover or by their game ending, has no connection to be told on, so the hub keeps one line
for them ("A bot took over your seat while you were away…", "Your game ended while you were
away.") and sends it once when they next connect, before the lobby; the page shows it where
it shows how a game ended. Tested over real WebSockets on a turn, mid-assignment and
mid-vote. Alternative: saying nothing, which left a returning player at the lobby with the
page guessing that the game "had to stop".

**D100 · 2026-11-03 · Simultaneous calls are checked over real sockets.**
Six people press Call on one set in the same instant, sent together over real WebSockets to
the real server: the server opens one window for the first press to arrive and takes the
rest as declarations in it (R.8.3), and when it closes the call that proceeds is the first of
the declarers in `priority_order(seed, window)` (R.8.1), which the test computes itself from
the game's seed. Arrival order varies from run to run and the caller is usually not the
first to arrive, so a server that went by arrival would fail. The same test sends an ask
inside the window (discarded, its sender told) and a press that had not seen an ask moving
a card of its set (stale, R.8.7), and replays the recorded actions to the same call. No
change to the server was needed.

**D101 · 2026-11-03 · Uptime: two keyword checks per site, every 5 minutes, by email.**
UptimeRobot's free plan checks each site from outside Render every 5 minutes and emails
when a check fails and when it recovers. There are two checks per site: `/health` for the
server and `/health/db` for its database. The server stays up when the database doesn't,
and Render's own health check deliberately ignores the database (it must not restart a
working server over it). Both are keyword checks (`"status":"ok"`, `"database":"ok"`), so a
200 from something other than this server still fails. `scripts/try_server.py` now checks
`/health/db` too, including that the database is at the checkout's newest migration, which
shows whether a deploy finished. What to do on an alert is `docs/runbooks/monitoring.md`.
Alternatives: Render's notifications alone, which report failed deploys but not an outside
view of the site or a database the server can't reach; a paid plan with 1-minute checks,
which a study with scheduled game nights doesn't need.

**D102 · 2026-11-03 · The export writes one game at a time.**
`fish_server.corpus_export` used to build every record before writing any. A test game is
about 18 KB of JSON and 64 KB in memory, and a real 20 to 30 minute game, with a round-trip
row per seat every 5 seconds, is likely to be 15 to 20 times that. At the 1,000-game target,
building the whole export at once would need about a gigabyte, on the server's 512 MB instance,
during the study, beside games in progress. Now `records` yields one record at a time and
`main` writes each as it comes. It writes under a temporary name, renamed when complete (a
failed export still leaves no file), gzips a `.gz` name, and prints the file's SHA-256.
`export` still returns a list, for tests. The restore drill builds the export the same way.

**D103 · 2026-11-03 · Backups: Render's three days, and one weekly corpus copy on the laptop.**
Render's point-in-time recovery restores the whole database, but only to the last 3 days on
the Hobby workspace (D14). A fault noticed later would lose everything before it. So each
Monday from 14 December to 15 February, the corpus export is copied to the researcher's
laptop. It is made in the production Shell, copied with `scp -s` over Render's SSH (the image
now has OpenSSH's server and SFTP server, which Render needs for SSH into a Docker service),
and checked there with `scripts/check_export.py` (every game replays; the count and SHA-256
match the server's). The folder is FileVault-encrypted, owner-only and excluded from Time
Machine, and only the latest copy is kept, so a withdrawal leaves it within a week. It is
deleted by 30 June 2027 (`docs/runbooks/backups.md`). The copy is the corpus only:
pseudonymized, with no addresses or ids. It can't rebuild the database, and a withdrawal
made after it can't be found in it.
The restore drill now also checks the restored copy: at least as many rows in every
append-only table as at the marker, and an export that builds. Alternatives: a database dump
on the laptop, which would put email addresses there; an export download page on the site,
which would expose the whole corpus to the web; opening the database to the laptop's address,
which `ipAllowList: []` rules out.

**D104 · 2026-11-03 · T3.6 close-out: the website is ready for real players to drop out, race and lose a server.**
- **Coming back** (D99): a person who reconnects within 30 seconds sees the game as it stands,
  their turn timer not restarted. A person released while away is told why when they next
  connect. Tested over real WebSockets on a turn, mid-call and mid-vote, and in Chromium with
  the connection cut and restored.
- **Simultaneous calls** (D100): six presses in one instant open one window, and R.8.1's
  priority order, not arrival, decides the call. Tested over real sockets.
- **Monitoring** (D101): UptimeRobot checks `/health` and `/health/db` every 5 minutes and
  sends email alerts.
- **Backups** (D102, D103): Render's point-in-time recovery for the last 3 days, a restore
  drill that now also checks every append-only table and the export on the restored copy, and
  one weekly corpus copy on the laptop. The export writes one game at a time.

Three steps are done by hand, each with a runbook and a record:
- the restore drill, repeated before launch (`docs/runbooks/restore-drill.md`);
- the UptimeRobot monitors and a test alert (`monitoring.md` §1);
- the SSH key and a trial copy from the pilot site (`backups.md` §1).

The consent text v1.0 must say that the laptop copy exists before the study site opens (T4.3).
That wording goes to Dr. Hany first; the pilot text is unchanged, since pilot games are
never copied.

**D105 · 2026-11-07 · The server's logs hold no IP addresses, email addresses or sign-in links (T3.8).**
The privacy policy promises it (Terms and Privacy §2). Before this, uvicorn's access log
wrote each visitor's real address (which `--proxy-headers` supplies for the sign-in limit)
and each whole URL, including live sign-in tokens, and Render keeps logs for 7 days. Now
uvicorn's access log is off, and `fish_server.logs.AccessLog` logs the method, path (never
the query), status and time. A formatter on every handler scrubs email-, IP- and token-shaped
text from every line, tracebacks included. The engine hides query parameters, and the hub
logs through `fish_server` rather than `print`. A test runs uvicorn with the Dockerfile's own
command behind a forwarded address and reads everything it writes. Alternatives: dropping
`--proxy-headers`, which would leave the sign-in limit counting Render's proxy as one address;
keeping the access log and disclosing it, which the user declined.

**D106 · 2026-11-07 · The terms are agreed to with the consent screen, and recorded with it (T3.8).**
Each acceptance (`consents`, and the `sign_in_links` an acceptance travels with) now names the
version of the terms of use and privacy policy shown with it (migration 0007, `terms_version`).
The two documents share one version, so a change to either is a new version of both. A person
may play only while their latest acceptance is of the site's current text and current terms.
A new version of either brings the same consent screen back, and the client needs no new
screen for it. Rows from before the migration have no terms version, so those people accept
again; on staging that is only test sign-ups, and production has none yet. The site's version
is `FISH_TERMS_VERSION`: by default `v1.0`, or `v1.0-pilot` on a site showing a pilot text, and
a mismatch stops the server starting. So neither site needs a new setting in `render.yaml`.
The column is never exported: what a person agreed to as terms is not research data.
Alternatives: a separate acceptance table and screen for the terms, which would mean two
records and two screens for one moment of agreeing; a version tied to the consent text, which
couldn't change without changing that text.

**D107 · 2026-11-07 · The terms and privacy policy on the website; the laptop copy in consent v1.0 (T3.8).**
`/terms` and `/privacy` show the version the site names, word for word from Terms and Privacy
§1-3 (`client/src/legal/legal.ts`). The pilot site's versions are built from the same
sentences, and a test checks that they differ in exactly the parts §3 lists.
`client/src/legal/versions.json` and `fish_server.study.TERMS` are checked against each other,
as the consent versions are. Every page's footer links both. The consent screen's agreement
line opens them in a new tab, so leaving to read them doesn't lose the ticks. A notice says
whether it was the study information or only the terms that changed.
Consent v1.0's "How your data is kept" gains Dr. Hany's approved sentence about the weekly
laptop copy (D103). v1.0 is changed in place rather than made a new version because no one can
have accepted it yet: only the staging site runs, and it shows the pilot text. The pilot text
keeps the paragraph as it was, since pilot games are never copied, so it now differs from
v1.0 in nine parts (Consent Screen §4).
A browser test checks the privacy policy's claims after a sign-in and every page: one
`fish_session` cookie, httpOnly, SameSite Lax, 30 days; no request or socket to any other
site; and nothing in local or session storage, IndexedDB or caches.

**D108 · 2026-11-07 · Every email links the privacy policy, and none is tracked (T3.8).**
The sign-in email ends with "Privacy policy:" and the site's own `/privacy`. Each study email's
footer (`[unsubscribe]` in recruitment.md) now links the privacy policy of the message's site,
taken from §2's Site column (M1 and M2 the pilot's, M3 to M7 the study's; M7's cell was blank
and is now "study"), beside the unsubscribe link. A message with no site is refused.
The privacy policy says we don't track opens or clicks. Resend leaves both off by default, but
they are per-domain settings anyone could turn on. So `scripts/broadcast.py --create` reads
both sending domains from Resend's API (`open_tracking`, `click_tracking`) and refuses to
make a broadcast while either is on. The sign-in domain's emails go out from the server with a
sending-only key that can't read domains, so the broadcast check, run before every study
email, covers that domain too.

**D109 · 2026-11-07 · Requests about an address, and the 31 March deletion, have a command (T3.8).**
The privacy policy promises answers within 30 days: what is held, a corrected address, or an
address deleted sooner. It also promises every address is deleted on 31 March 2027, in the
database as well as at Resend. `python -m fish_server.contacts` does each one, from the
Render Shell, as the owner, since the server's login may only add to these tables:
- `show` prints everything the study database holds about the address, to send the person;
- `correct` changes it (never to another player's) and deletes the links to the old one;
- `forget` deletes it from `player_contacts` and `sign_in_links` and ends the person's
  sign-ins, keeping their games and acceptances;
- `forget-everyone --yes` deletes every address and sign-in record.

None of these touches an append-only table or the corpus. `docs/runbooks/requests.md` says
when to use each and how to check that a request is genuine. Alternatives: SQL typed in the
Shell, which is untested and easy to get wrong on the day; leaving the sign-in links, which
also hold addresses, which the policy rules out.

**D110 · 2026-11-07 · T3.8 close-out: terms of use and a privacy policy, both true of the site.**
Dr. Hany approved the Terms of Use v1.0 and Privacy Policy v1.0, with their pilot versions
(Terms and Privacy tab) and the laptop-copy sentence in consent v1.0. What makes each promise
true:
- the logs hold no addresses or sign-in links (D105);
- the terms version is recorded with each acceptance and re-asked on a change (D106);
- `/terms` and `/privacy`, the footer links and the agreement line are on the site, and a
  browser test checks the cookie, outside requests and storage claims (D107);
- every email links the policy, and broadcasts refuse while Resend tracks opens or clicks
  (D108);
- requests and the 31 March deletion have a command and a runbook (D109).

Still done by hand: the live check on staging before the pilot, and each request as it comes.

**D111 · 2026-11-07 · The leak audit covers when a message is sent, not only what it says (T3.7).**
`docs/leaks.md` lists everything the server sends a browser: each WebSocket message and its
fields, each HTTP response, what each is computed from, and the rule that lets its reader know
it. The projection's own leak tests (D32) cover a view's content. The audit adds the rest of
each update, the other messages, and whether and when each is sent, because a message that
arrives because of something hidden reveals it. It found two leaks of that kind:
- every new entry sent every seat an update, so a declaration in a window (R.8.3) or a vote in a
  choice (R.5.2) was announced by an update to the others;
- ping nonces came from one counter per game, so the gaps between a seat's pings showed whether
  others were connected, before a bot took the seat (R.8.4).

Both are shown by strict expected-failure tests in `test_game.py`, which subtask 2's fixes turn
into passing ones. "Every outbound client payload" (Task Order T3.7) is read as everything sent
*to* a client. What clients send carries only what they already know, and goes only to the
server, so the audit lists it without finding anything to fix there.

**D112 · 2026-11-07 · A seat hears only of what changes for it; each seat counts its own pings (T3.7).**
These fix the audit's two findings (D111, docs/leaks.md §3, §4).

`Game` now remembers what it last sent each seat. It sends a new update only when the update
differs from that, comparing everything but the time left on the timers: their deadlines
instead. A declaration or a vote changes only its maker's update, so only its maker is sent
one. The exceptions are deliberate: a reconnection and a rejected input get the state as it is
now (R.8.7), and a last update goes to a person whose seat is handed over. Comparing deadlines
rather than names is what lets a timer that starts or moves still count as a change. Neither
timer moves on a hidden entry: the turn timer is off during windows and choices, and the phase
timer runs from the phase change.

Ping nonces are now counted per seat, and a pong is matched by its seat and nonce together.
The round trips written are unchanged.

Tests show both leaks: a declaration and a vote, a whole-game property that no seat is sent an
update showing it nothing new, and the same over real sockets. Each failed on the old code.
Alternatives: sending every seat an update at fixed intervals, which hides the timing but adds
traffic and delay to every change; a dummy update to every seat after each hidden entry, which
would still show that one happened.

**D113 · 2026-11-08 · The wire leak test scrambles what the table hides as well as what the state does (T3.7).**
`test_wire_leaks.py` checks every seat's whole update, at every step of whole random games
played through `Game`, against a copy of the table with everything hidden from that seat
scrambled. The state is scrambled by the projection leak tests' own `scramble`, loaded from
`fish-rules/tests` so there is one definition of what a state hides. The table's record of who
else is connected or away is scrambled as well. So the fields outside the view (`actions`,
`pressable`, `timers`, `bots`) are held to the same rule as the view. With D112's
send-on-change rule, that also covers whether an update is sent at all.
The test also checks that rejections go only to their sender and that each seat's ping nonces
count up from 1 on their own. Planting either a hand leak or a connection leak in `update`
fails it at once. It runs in the nightly server-games job at 1,250 games. Alternative:
comparing two whole games dealt differently but alike for one seat, which would need every
input replayed under both deals and wouldn't reach the table's own state.

**D114 · 2026-11-08 · Drawn at once is checked inside the page (T3.7).**
The client draws each message with `flushSync` (D90). T3.7 checks it three ways.
- `useGame.test.tsx` looks at the page right after each of several messages pushed back to
  back, before the next is pushed.
- A browser test wraps each of six real pages' WebSocket in an init script. After the client's
  own handler for an update returns, the table's `data-updates` count must already include it.
  `GameState.updates` counts updates for this, and the table shows it. Measuring inside the
  page shares no clock between processes, so the test doesn't depend on machine speed.
- `delays.test.ts` fails on any CSS transition or animation, and on any timer, deferred
  render or transition in the client's code apart from the reconnection wait and the
  countdowns' tick.

With `flushSync` removed, all of them fail: in the browser, every update appeared one behind.
Alternatives: timing from the server's send to a screenshot, which measures the network and
the machine more than the client; a rule against batching only in review, which nothing
enforces.

**D115 · 2026-11-08 · T3.7 close-out: nothing the server sends tells a player more than the rules do.**
The audit (`docs/leaks.md`, D111) covered every WebSocket message, every HTTP response, and
when each is sent. It found two leaks, both in when things are sent, not in what:
- updates announcing a declaration or a vote to every seat;
- ping numbers counting the other seats' pings.

Both are fixed (D112). They are guarded by tests that failed on the old code, by the wire
leak test over whole random games (D113, 1,250 nightly), and by checks that every update is
drawn before the next message is read (D114). No game with people had yet been played on the
website, so no recorded game was affected.
Live checking needs nothing beyond `scripts/try_server.py` after the deploy. The leaks are
properties of the code, and the tests exercise the same code: real sockets, six real
browsers. The first game night of the pilot is the live run.

**D116 · 2026-11-08 · The pilot is checked at the tables, not by asking players (T4.2).**
The pilot runbook (`docs/runbooks/pilot.md`) gives the checks before the first night, what
to watch each night, and the order of the work from 5 to 7 December: the report, M3's game
length, the bots' delays, the MDEs, then production. Whether events and timers show as they
happen is checked by eye at a table the author plays at, against the automated checks
(D114). Players are not asked for feedback: the privacy policy says the study collects no
text from them beyond what it lists, and a feedback email would have to be added to it, to
recruitment.md and to the consent screen. The pilot report counts only games started from
1 December, so test games are left out. The last pilot night is Saturday 5 December.
Alternatives: a feedback email after the last night, which would change three approved texts
for what one more table can check.

**D117 · 2026-11-08 · The pilot report reads corpus records (T4.2).**
`python -m fish_server.pilot_report` takes every time from the corpus records of the games
started on or after `--since` (Eastern), through the export's own `records` and
`fish_rules.corpus.response_times`. So the pilot's figures use the same games and the same
definitions the analyses will:
- game length is deal to last action, of finished games, as `fish_server.stats` has it;
- the share of time in call windows runs from each press to its window's close, over the
  same games;
- response times are a person's only, never a bot's, including after a handover.

They are split into the four kinds the bots will draw delays for (R.8.8): a turn
(an ask or a call), a Call press, an assignment, and an after-call choice or vote. A turn's
call is grouped with its asks because it is the same decision, and on its own it would have
too few times for 101 percentiles. `--out` writes every percentile as JSON, aggregates only,
for subtask 3. The report reads only. It names no game, seat or person, and refuses to
overwrite a file.
Alternatives: computing times in SQL, which would be a second definition of a response time;
a separate kind for calls.

**D118 · 2026-11-08 · The bots wait as long as the pilot's people did, by kind of decision (T4.2).**
`fish_agents.delays` holds the bots' delay tables, by version. Each game records the version it
used (`games.bot_delays`, migration 0008, and `bot_delays` in the corpus record's `game`), so
its bot waits follow from its seed and that version.
- `uniform-1.5-4s-v1` is the old wait, 1.5 to 4 seconds. It draws exactly as before, so games
  already played keep their waits; staging's earlier games are filled with it. The pilot site
  keeps it; production uses the pilot's table from 8 December.
- A percentile table holds each kind's 101 percentiles of people's response times (the pilot
  report's `--out`, D117), with any below zero raised to zero. A wait is drawn from the row of
  the decision the bot faces, by its inverse distribution function, linear between
  neighbouring percentiles and in integers. The kind is the phase's: a turn or run-out, a
  window (a press), an assignment, a choice or vote.
- No network allowance is subtracted: a person's time runs to their input reaching the server,
  so a bot that waits as long looks the same to the others.
- A table is a file, never changed once used, and needs at least 50 times of each kind
  (`scripts/make_bot_delays.py`). The study's site uses `fish_server.study.BOT_DELAYS`. Until
  the pilot it names `stand-in-v1` (1.5 to 4 seconds spread evenly), and three checks keep the
  study from opening with it: `test_study.py` fails from 8 December,
  `scripts/try_server.py` fails against the study's site, and `/health` names the table.

`fish-corpus-v2` takes the new field without a new name: it has never been released, and no
record of it has left the server (D45 freezes a format when it is released). The H1c placebo
will draw its B0 games' timing from the same tables (T5.5).
Alternatives: one distribution for every decision, which would make a bot's assignment as quick
as its asks; fitting a parametric distribution, which smooths away the tails the percentiles
keep; a per-site environment variable, which would leave the study's table outside the code
and its review.

**D119 · 2026-11-08 · The MDEs come from proxies' spread across pilot games (T4.2).**
`python -m fish_server.mde` computes, from the pilot's corpus records, the minimum detectable
effect of each primary metric: `2.80 x SE`, for a two-sided 5% test at 80% power. The SE is a
game-level bootstrap with 10,000 resamples, as in the analysis, scaled to 150 and to 1,000
games by the square root of the number of games (`docs/mde.md`).

B2 and B3 don't exist yet, so each metric is stood in for by a proxy on the same games:
- RQ1: Layer 1's log loss, scored exactly as T1.1 scores beliefs;
- RQ2: a hand-count policy's leakage on people's asks;
- RQ3: the pilot's win rate, for a difference of two win rates.

The RQ1 proxy is a single model's loss. The real metric is a paired difference on the same
cards, which should vary less, so that MDE errs large. 150 games is about one test set's
primary-set games, and RQ1's headline is computed per test set (Research Questions §5.1): at
1,000 games alone, its MDE would look 2.6 times smaller than the test it describes.

The command runs on the pilot site, so pilot games never leave the server. It uses the
standard library only, since the server image has no research packages. It names nothing.
T6.4 and T6.5 recompute each MDE with the real metric once B2 and B3 exist, as a new section of
`docs/mde.md`; the figures recorded before launch stay.
Alternatives: waiting for B2 and B3, which would miss "recorded before launch"; a simulated
effect on bot games, which says nothing about how people's games vary; MDEs at 1,000 games
only, which overstate what RQ1's test sets can detect.

**D120 · 2026-11-08 · The pilot is rehearsed on staging with six scripted players (T4.2).**
`scripts/rehearse.py` plays whole games on a deployed site as six test accounts at a private
room. A room rather than the solo queue, so the held-out cohort can't split them. Each player
waits 0.8 to 4 seconds and makes a random legal move. It presses Call after 4% of updates,
and whenever its turn leaves it no ask, so games end by the rules. In one game a player goes
away for 40 seconds and a bot takes the seat.

The rehearsal (`docs/runbooks/rehearsal.md`, by 22 November) then runs every command of the
pilot runbook's §4 on those games:
- the pilot report, whose response times must be at least the waits the script chose;
- the MDEs, timed;
- `make_bot_delays.py`, as a dry run into another folder (`--tables`).

So the whole path from a game to the bots' table and the MDEs is tried once, over the
internet, before the first night. The games are left out of the pilot by `--since`.
`test_rehearse.py` runs the script against the real server on a real port.
Alternatives: rehearsing with people, who are the pilot; rehearsing locally, which would miss
Render's Shell, the deploy, the migration and the network.

**D121 · 2026-11-08 · Ruleset v1.2 for R.8.8; T4.2 close-out: the pilot is ready to run.**
R.8.8 now says how bots wait on each site: the pilot's 1.5 to 4 seconds, and on the study's
site the pilot's response times for the same kind of decision, by a delay table each game
records (D118). That is a rule change, so the ruleset is v1.2 (R.10.1).

The bump is made before any pilot game, so the pilot and the study share v1.2. It changes no
play anywhere: the eight golden games and the replay digest's actions and endings are as
before, and only the version they carry and the digests over it differ. Only the author's
test games on staging were played under v1.1.

The corpus is one ruleset's games (R.10.2). So a completed game under another version now
stands `other_ruleset`, left out and counted like the other reasons, instead of stopping the
export. Staging's v1.1 test games would otherwise stop its corpus copy and restore drill.

T4.2's code and runbooks are done:
- the pilot runbook (D116);
- the pilot report (D117);
- the bots' delays by kind (D118);
- the MDEs (D119);
- the rehearsal (D120).

What remains is to run them: the rehearsal by 22 November, the three pilot nights from 1 to
5 December, and on 6 and 7 December the report, M3's game length, the bots' table and
`docs/mde.md` §3, all before the study opens on 8 December.

**D122 · 2026-11-08 · The study's site is `fish-production`, deployed only by a site tag (T4.3).**
`render.yaml` adds `fish-production` and `fish-production-db`, alike staging but with:
- the study's address;
- consent and terms v1.0;
- a sign-in limit of 1,500 a day (Resend Pro);
- its own cohort seed, Resend key and generated database password.

Render deploys its `production` branch once CI's checks pass. Only `.github/workflows/deploy.yml`
moves that branch. Pushing a tag `site-YYYY.MM.DD` (`.2` and on for a second that day) runs it,
and it moves the branch only if:
- `scripts/check_deploy.py` finds the tag well formed and its commit on main;
- CI passed on that commit as a push to main.

The move is forced, so a rollback is a new tag on an older commit of main. Run by hand, the
workflow checks a tag and moves nothing. So every study deploy is a named, reviewed version of
main, chosen for a moment between game nights, and never a side effect of a merge.

The database is 5 GB. A game with six people takes about 0.6 MB, mostly pings (measured: 20
40-minute games with 2,880 pings each), so 1,000 games need about 0.6 GB. Storage can grow but
never shrink. The plans match staging's and can be raised in the dashboard.
Alternatives: deploying production from main, where a merge on a game night would end games; a
manual deploy in Render, which records the version nowhere but Render.

**D123 · 2026-11-09 · The study's site is built by 29 November and opens on 8 December (T4.3).**
`docs/runbooks/launch.md` sets the order of the one-time steps, so none fails for want of an
earlier one:
1. its own Resend key and a new cohort seed;
2. the `production` branch, pushed once by hand, since Render needs it to exist;
3. the merge that makes the Blueprint create the service and database;
4. the first tag deploy, so the site refuses tables before its address works;
5. the address;
6. then a second change switching the `onrender.com` address off.

Render won't switch that address off before the custom one is verified, so `render.yaml`
leaves `renderSubdomainPolicy` out for production until then. `test_blueprint.py` names it in
`ADDRESS_PENDING`, which the second change empties.

Anyone signed up may play at any time, so every game on the study's site is a study game. The
site is therefore built well before launch, but refuses new tables until 8 December (subtask
3), and its author never plays on it.

Deploys after launch go through staging first and are tagged outside 7:30 to 10:30 pm on game
nights. A rollback is a tag on an older commit with the same newest migration. Otherwise the
pre-deploy step refuses an unknown database revision, and the fix goes forward.

**D124 · 2026-11-10 · Each site takes tables only on its own days (T4.3).**
Anyone signed up may play at any time, so each site states when it takes new tables, by
Eastern day (`fish_server.opening`):
- `FISH_OPENS=2026-12-08` on the study's site, so it can be built and checked from late
  November with no one playing on it early;
- `FISH_PILOT_ENDED=2026-12-06` on the pilot site, so no one plays pilot games after the pilot.
  Its lobby links to the study.

The days are in `render.yaml`, read at every request, so each site opens or closes at midnight
by itself, with no deploy or setting to remember. `test_blueprint.py` checks the study's day
against `fish_server.study.LAUNCH`, and both sites' boundaries to the second.
`FISH_TABLES_OPEN=yes` reopens only an ended pilot site, for a test on staging. The server
refuses it on the study's site, so that site can't open early.

While closed:
- finding a table, making a room and joining one are refused in the same words `/study` gives
  in `tables`, which the lobby shows instead of its buttons;
- signing in, the study information, withdrawing and games already being played are
  unaffected;
- `scripts/try_server.py` expects the refusal and passes on it.

Unset, as in development and tests, tables are open.
Alternatives: switching sites by hand on the day, which can be forgotten; closing sign-up too,
which would stop pilot players from withdrawing on the site.

**D125 · 2026-11-10 · Collection is watched by hand, against written lines (T4.3).**
`docs/runbooks/collection.md` gives the Monday routine (stats, segments and M4, the corpus
copy, a record row) and what to watch on each game night. Its §3 table gives each signal, where
to read it, the line past which to act, and what to do:
- pace: two short weeks, then a Friday night;
- group 2's tables;
- bots in more than 20% of a week's corpus games, since those games are left out of RQ1's
  primary set;
- abandoned games above 10%;
- the database at 80% of its disk;
- server load on game nights;
- errors, the site down, email, and requests.

`fish_server.stats` gains the two it lacked: seats handed to a bot by reason (a person dropped
out, or a turn ran out, which point to different fixes), and the database's size against its
disk with a projection to 1,000 corpus games. It warns past 80%. The disk sizes it measures
against are checked against `render.yaml`.

During collection, game code changes only to fix a fault, recorded with the first game it
affects, so the corpus stays one study.
Alternatives: a daily emailed report from a Render cron job, declined for now (no new service);
no written lines, which leaves each Monday's judgement to be remade.

**D126 · 2026-11-10 · Launch week is rehearsed on the closed study site (T4.3).**
Between creating the study's site (by 29 November) and 7 December, it is closed and holds no
games. So `docs/runbooks/launch.md` §2 rehearses there every launch-week step not yet done
once:
- a tag the Deploy workflow refuses;
- a dry run;
- a rollback and back, to a commit that keeps the site closed;
- the Monday commands on an empty corpus;
- an M3 draft sent as a test, then deleted.

`scripts/try_server.py` now also checks each site against the calendar:
- the study's site shows v1.0, and is closed before `study.LAUNCH` and open from it;
- the pilot site shows the pilot's texts, and is closed from `study.PILOT_ENDED`.

A forgotten `FISH_TABLES_OPEN` fails it. `test_blueprint.py` ties both days to `render.yaml`.
So the same command checks a site on any day, before, during or after launch.
Alternatives: rehearsing on staging, which is the pilot during these weeks; no rehearsal,
leaving the first rollback and the first Monday copy to the study's first week.

**D127 · 2026-11-10 · T4.3 close-out: the study's site is ready to create.**
T4.3's code and runbooks are done:
- `fish-production` and its database in the Blueprint, deployed only by a site tag (D122);
- the launch runbook, with the order of the one-time steps (D123);
- each site taking tables only on its own days (D124);
- watching collection against written lines (D125);
- launch week rehearsed on the closed study site, with `try_server` checking each site
  against the calendar (D126).

The T4.3 pull request stays a draft until `docs/runbooks/launch.md` §1 step 4, because merging
it makes the Blueprint create the study's site.

What remains is to run them:
- creating the site by 29 November, after the pilot rehearsal;
- rehearsing launch week by 6 December;
- the launch week itself, from 5 to 13 December;
- the collection routine from 14 December to 15 February.

**D128 · 2026-11-10 · A weekly integrity check of everything stored (T4.4).**
`python -m fish_server.integrity` reads every stored game, in the corpus or not, and exits 1 if
any check finds a fault:
- `seats`, `actions`, `stale`: six seats, a completed game's actions numbered with no gap, and
  no game left without an ending for an hour;
- `consent`, `cohort`, `draw`: consent flags on every person's seat, tables holding the group
  their matchmaking says, and every player in the group the cohort seed gives their sign-up
  number;
- `versions`, `seeds`, `notes`, `two tables`: known encodings and bot delay tables, no game
  under another ruleset since the study opened, no shared seed, no answer on a bot's seat, and
  nobody seated in two games at once;
- `records`: every completed game of this ruleset builds into a record that reads and
  replays, withdrawn games included.

The export checks only the games it writes and stops at the first that fails. This reports
every fault, with the game's ID and nothing else that names anyone. It never repairs: what to
do about a fault is decided and recorded each time. `two tables` counts a person as seated
until their handover or the game's last action, with five seconds' allowance, since a person
a bot replaced may join another table. Tests damage stored games as the database's owner, one
way per check, and each is found in its game.
Alternatives: relying on the export and the laptop check, which see only corpus games and one
fault at a time; repairing in the command, which would change the record of what happened.

**D129 · 2026-11-10 · `stats` counts the analysis sets and the weekly handover share (T4.4).**
On the study's site, `python -m fish_server.stats` now shows, within the corpus:
- the primary set, split by group;
- the held-out test set, which is group 2's primary games;
- games with a bot handover, as a count and a share;
- rooms, games with a yes to note-taking, games with a note answer missing, and finished
  games.

A second weekly table gives each week's corpus, primary, group 2 primary and
handover games with their share: the share T4.4 tracks.

The corpus target is 1,000 games, but RQ1's headline is computed on primary-set games of each
test set (Research Questions §2, §5.1), so those are the counts that say whether the study will
have enough. The sets are counted in SQL, for speed. `test_stats.py` checks them game by game
against `fish_rules.corpus.analysis_flags` on the exported records, so there is still one
definition.
Alternatives: building every record to count its flags, which takes minutes each Monday;
reporting only the corpus total, which hides a primary set that grows slower.

**D130 · 2026-11-10 · Each week's copy is checked against the last (T4.4).**
`scripts/check_export.py --previous <last week's copy>` checks, on the laptop, that every game
collected by last week is in this week's copy and unchanged. Each export draws new pseudonyms,
and release ids move up when a withdrawal removes a game, so the files never match byte for
byte. A game is found by its seed, and compared by a hash of its record without the release
id, the pseudonyms and the note answers. The people must still line up: last week's pseudonyms
map one to one onto this week's, across all games.

Two differences are allowed:
- a note-taking answer arriving for a seat that was `unanswered`, since a person is asked until
  they answer;
- games gone because a person withdrew. Their number is given with `--gone`, from the rise in
  the server's count of withdrawn games, so a game can't disappear unnoticed.

Anything else fails, naming games by seed. The integrity check (D128) shows the database is
consistent now. This shows it hasn't been changed since, which an append-only database
shouldn't allow, but only a second copy can show.
Alternatives: comparing files or their hashes, which differ every week by design; a manifest
of hashes kept on the server, which whatever changed the games could change too.

**D131 · 2026-11-10 · A fault is answered by a recorded exclusion, never a repair (T4.4).**
`docs/runbooks/collection.md` puts the integrity check (D128) and the copy comparison (D130)
into the Monday routine. Its §4 says what each fault means, where to look, and the steps:
keep the copies, find the cause, fix it by a PR, decide about the games in `decisions.md`,
and only then leave a game out.

Leaving a game out is new. `python -m fish_server.exclude <game id> --reason "…"` adds a row
to `game_exclusions` (migration 0009), which is append-only like every corpus table. The game
then stands `excluded`: left out of the export and counted in its summary, in `stats` and in
the pilot report. The integrity check counts its faults as known and passes again. The game's
own rows are never touched, and an exclusion can't be changed or undone, even by the owner.

Without this, one corpus game that doesn't replay would stop every export, and so the weekly
copy and the freeze, until someone edited the database by hand.

The record in §6 gains the primary set, group 2's primary games, the handover share, the
export's withdrawn games (which the copy check's `--gone` needs), and both checks' results.
§3 gains a line for the primary set: under 70% of a full week's corpus games.
Alternatives: skipping games that fail to build, which would hide faults; deleting or
repairing rows, which the append-only tables refuse by design; a list of excluded games in
the code, which needs a deploy and puts game IDs in the repository.

**D132 · 2026-11-10 · T4.4 close-out: corpus integrity is checked every week.**
T4.4's code and runbooks are done:
- the integrity check of everything stored (D128);
- the analysis sets and each week's handover share in `stats` (D129);
- each week's copy compared with the last (D130);
- fault responses and recorded exclusions, in the Monday routine (D131).

Games with a bot in a seat are flagged by the record itself (`analysis_flags`), not by a
stored mark. `stats` counts them by week, and they stay in the corpus, outside the primary set.

The datasheet plan now says what the datasheet will report from this: the sets' counts, the
weekly checks, and every fault and exclusion with its decision.

T4.4 is built on the T4.3 branch and reaches main with it, at `docs/runbooks/launch.md` §1
step 4. What remains is to run it: once on the pilot's games (6 or 7 December), then every
Monday from 14 December to 15 February, and a last time before the freeze (T4.5).

**D133 · 2026-11-17 · Layer 2 counts deals exactly, by a dynamic programme over hand sizes;
its cost per view, measured by a prototype, is what T5.3 and T5.4 are sized from.**
(Number reserved on 17 November; entry written on 9 December, when the prototype was added to
the repository.) B2's card probabilities are exact counts of the deals consistent with Layer 1's
constraints. The count goes card by card, set by set: the state is the number of cards each
seat has received so far, plus a bit mask of which "holds at least one of these" constraints of
the current set are met, and only states with every bit set survive the end of a set. A forward
and a backward pass give every card's exact marginal. At most 55,252 hand-size states can arise
at one card in the public view, 6,000 in one seat's view with full memory and 11,606 with any
memory, each times 2^6 for the mask (CC1).
The prototype is kept, unchanged, at `packages/fish-research/prototypes/b2_count/`, run by hand
and outside CI, lint, type checks and tests (its README says how). `check.py` confirms it: the
closed forms at the deal, 54!/(9!)^6 deals in the public view and 45!/(9!)^5 from one seat; brute
force on 400 small positions; and support equal to Layer 1's on 2,702 real positions.
`bounds.py` reproduces the three bounds. The figures cited for T5.3 and the CC1 and A4 goals
come from `python timing.py 10` on 17 November, ten random games fixed by their seeds, on a
2-core Intel Xeon virtual machine at 2.10 GHz (exact chip model not shown), 7 GB of memory,
Python 3.14.6, pure Python on one core: a seat's view with full memory took a median of 9 ms and a mean
of 40 ms for exact marginals, about 185 ms at the deal (the costliest position), and the public
view 6 to 13 times that. A reference run of the
same command on the same ten games, at the commit that added the folder, on a Linux x86-64
cloud machine (Intel Xeon at 2.30 GHz, 2 cores, Python 3.14.6), gave a median of 11.3 ms and a
mean of 47.3 ms, 281 ms at the deal, with the public view 6.1 times that at the median and 11.9
times at the mean. Absolute times depend on the machine, by different factors at different
positions, so a speed-up (A4) is measured against the prototype on the same machine; the bounds
and checks do not depend on it.
The README has the full table. T5.3 builds the count properly inside `fish-agents` and records
its own costs beside these, and T5.3's tests replace `check.py`. The prototype stays as the
record behind the cited figures.
Alternatives: sampling deals instead of counting them, which gives probabilities with sampling
error where an exact answer is affordable; keeping the prototype outside the repository, which
leaves the cited figures with no code at a known commit for anyone (or T7.2's reproducibility
check) to rerun.

**D134 · 2026-11-28 · The table is drawn as seats around a felt table, on a phone too; this
replaces D90's layout and keeps its rules.**
The six seats sit around an oval table: the other team's three along the far side, your
teammates to your left and right, and you at the near side; on a phone your team sits in one
row along the near side, so the table is short enough to leave room below it. Seat
names, hand sizes, the "bot" label (never which kind) and the turn timer at the current
player's seat are as D90 sets out, and so is everything shown: the latest event only (R.2.2),
with a call's six true holders (R.2.3). The latest ask is also drawn as an arrow from asker to
target, and the sets already scored stay shown as a row of tiles (R.2.2). Your hand is drawn
as cards grouped by set. Tapping an opponent opens the cards you may ask for, so an ask is
still an opponent, a card and a confirmation (D91). The Call window and a caller's assignment
keep their present steps and buttons, restyled only. Nothing moves: the arrow appears with the
event, and the client still has no transition or animation (T3.7). The pilot's response times
set the study's bot delays (R.8.8), so an ask must need no scrolling that depends on the
screen: at 1280×800 and 390×844 the opponents, the cards and the confirm button are all on
screen, and on a phone with its browser bars showing the confirm button stays at the bottom of
the screen (a browser test holds both). For the same reason pilot and study must be played on
the same layout: this
one is live before the pilot's first night, and the client changes after that only to fix
faults. Every game's `server_commit` names the client it was played on, since the client is
built into the same image. D90's reason against an oval table, that six names, hand sizes and
a timer don't fit a phone, no longer holds: the phone layout fits them at 390 px wide.
Alternative: keeping D90's stacked rows. They fit, but we judged that the site read as a
form, not a card game.

**D135 · 2026-12-08 · SS1: the held-out cohort's intervals get a two-way interval beside the
game bootstrap's; the in-population set's stay as planned.**
SS1's simulation ([ss1.md](ss1.md); `fish_research.ss1`, `scripts/ss1_simulate.py`) asked
whether the game is the right unit to resample when the same people play many games. 34
settings, 2,000 corpora each, 1,999 resamples, root seed 20261208. The decisions it rests on,
made on 8 December before the run:
- the held-out cohort's claim is about new players, so its truth is the population ratio; the
  in-population set's is about its own players, with their traits held fixed;
- each piece of RQ1's gain is credited to the player whose event caused it, and a vote after a
  wrong call is split equally among the players who voted; the game's opening gain is a
  game-level observation with no player;
- the denominator is shared by exposures estimated by kind of event (ask, call, after-call
  choice) and stage (early, mid, late) on the validation split, with r_val from the same
  split; the fallback shares (card-decisions only) apply when r_val's 95% interval includes
  zero;
- when the two-way variance comes out negative, the larger of V_player and V_game replaces it;
- the rule: if the game bootstrap's coverage is below 93% at any ρ ≥ 0.05 for a test set, for
  RQ1 or RQ2, the paper reports the two-way interval beside the planned one for that test set
  and question.

The run passed its own checks: about 95% coverage with no traits and with players who never
meet twice, the two-way and bootstrap variances equal with no traits, and standard errors 1.06
to 1.08 times the pilot's. Its results:
- for the cohort, the game bootstrap's coverage falls from 95% with no traits to 87% (RQ1) and
  84% (RQ2) at ρ 0.05, and 68% and 60% at ρ 0.2. So the rule applies to the cohort, for both
  questions. It holds for the in-population set (94–95% throughout), whose claim is about its
  own players;
- the two-way interval covers 92–95% over the expected participation shapes, is no wider than
  the game bootstrap's with no traits, and never needed the negative-V fallback;
- the estimated and fallback shares give the same results, and a cohort shift confined to asks
  changes two-way coverage by +0.05 ± 0.05 points, so the estimated shares are safe. The
  assumption they rest on, that the cohort's gain differs from the validation split's by the
  same factor for every kind of event, is recorded with that result;
- the two-way interval undercovers modestly (90–92%) at participation more extreme than
  expected, and more (84–93% for RQ1) when the most active players also have the strongest
  traits or when a gain carries another player's trait. These are stated as limits beside it.

The 1,000-game set, which is not a test set, behaves like the cohort, so docs/mde.md §4's
recomputation also gives each MDE from the two-way standard error. Dr. Hany agreed on
8 December: for the held-out cohort's results, RQ1 and RQ2, the two-way interval is reported
beside the planned one, which stays primary, with the primary metrics unchanged; the
in-population results keep the planned interval alone.
Alternatives: the pigeonhole bootstrap as the companion interval. It holds up better in the
stress settings (90–96%), but covers 98–99.5% and is 28% wider when players have no traits,
and its spread of resampled ratios is unstable with the estimated shares.

**D136 · 2026-12-09 · SS1 rerun and review: the shift and mix checks get a stress calibration;
RQ1's pigeonhole bootstrap uses the fallback shares; the two-way interval stays the cohort's
companion interval; two questions go to Dr. Hany.**
A review of the 8 December run ([ss1.md](ss1.md), D135) found that two of its checks could
not fail. In its calibration asks carry 101.4% of the expected gain, because a call's is
negative, so a cohort shift confined to asks moves the cohort's truth by 0.3% against a
proportional one, and players' different event mixes barely move the shares. D135's "the
estimated shares are safe" rested on those checks. They are kept, as the plausible
calibration, and their result is reported as what it is. Beside them, a stress calibration,
kind factors (0.6, 6.5, 6.5) with a strong lean toward or away from asks (mix 1.0), gives
calls and choices about half the gain at the same total gain and observation sizes, so the
shift moves the truth by 12.4%. There the estimated shares pass the rule (−0.25 ± 0.15
points, against a limit of −0.30), and the fallback shares fail it (−0.70 ± 0.19, from 97.7%
to 97.0%); the cascade does not reach the fallback. A test now fails if a stress shift's
truth comes within 5% of the proportional one. Also added: carry 0.1 and 0.2 at ρ 0.1 beside
0.5 (cohort RQ1's two-way coverage 92.5%, 90.8%, 84.0%; the 1,000-game set reaches 83.0%,
below D135's "84–93%"); bias and RMSE in every cell; and corpus-by-corpus evidence:
coverage is lost to the standard error, not to bias (at most 4% of the RMSE for RQ1, 9.5% for
RQ2), a noisy one in the central grid and one too small on average under informative
participation and carried traits (RMS SE 0.86 and 0.75 of the RMSE); the corpora that choose
the fallback shares are atypical, the share method itself making no difference in the
plausible calibration; and, on noisy corpora with no traits, the estimated shares keep each
cohort player's score centred. The fallback shares'
scores drift, by an artefact of the simulation (its game-level observation carries gain that
a real game's does not), which ss1.md states, and which may contribute to the fallback's and
the pigeonhole bootstrap's failed shift checks (the pigeonhole: −0.25 ± 0.11). 39 settings, the same seeds; every cell outside
the changes is unchanged.

RQ1's pigeonhole bootstrap reweights the ratio with the fallback shares, card-decision counts,
and records the share of its resamples whose denominator cancels. With the estimated shares, a
few resamples' denominators cancelled and gave absurd ratios. The fallback shares give the
same coverage (cohort RQ1, shape 1.5, ρ 0.2: 95.7% against 95.6%) with no blow-up in the
central grid; the rerun reproduced all 204 of the 8 December fallback and RQ2 pigeonhole cells
exactly. Corrected from D135's alternatives: the pigeonhole bootstrap holds 94.7–95.7% at the
expected shapes' worst, where the two-way interval holds 92.0–94.0%, and it is 28–43% wider
than the two-way interval with no traits.

The two-way interval stays beside the planned one for the cohort, as agreed on 8 December; the
pigeonhole bootstrap is reported for information, since switching to it after seeing the
results would reopen an agreed rule, and it too fails the stress shift check. Two questions for Dr. Hany, with the numbers in ss1.md
§5: the cohort's equivalence rule, which a true gain of zero passes only 66.7% of the time
with the game-level interval at ρ 0, and with the two-way interval beside it 65.2% at ρ 0,
31.2% at ρ 0.05 and 11.1% at ρ 0.1; and, only if the pigeonhole bootstrap is ever used, a rule
for intervals with more than 2.5% of their resamples cancelled (10 stress corpora in 2,000,
all of which covered, so there is no sign that they undercover). Not covered by the simulation, and stated in ss1.md §7: traits that
differ by kind of event for the same player, a sweep of the game-level variance, multi-actor
votes, and r_val's interval using a game-level standard error.
Alternatives: resampling the delta-method scores, r + Σ (w − 1) z, which has no denominator.
Tried on 9 December and dropped: it loses the ratio's nonlinearity and covered up to 4.6
points less at the same width. Keeping the estimated shares in the pigeonhole bootstrap with a
guard: the fallback shares remove the main cause instead. Reporting the pigeonhole bootstrap
instead of the two-way interval: better coverage at the expected shapes' worst, but a change
of an agreed rule after the results.

**D137 · 2026-12-09 · The held-out cohort's equivalence margin is the MDE at 150 games from
the two-way standard error, fixed from SS2's ρ before any test set is opened.**
Research Questions §6 reports a near-zero RQ1 gain as smaller than a margin if the 90%
intervals lie inside it; for the held-out cohort both of them must, the game-level and the
two-way one (D135). The margin was ±0.0140 bits per card, the MDE at 150 games, 2.80 times the
game-level standard error. SS1 ([ss1.md](ss1.md) §5, D136) showed that a true gain of zero
passes that rule 66.7% of the time with independent games, and, with the two-way interval
beside it, 31.2% at ρ 0.05 and 11.1% at ρ 0.1: the margin was sized for a standard error that
ignores recurring players. The cohort's margin keeps the same definition with the right
standard error: 2.80 times the cohort's two-way standard error at 150 games, computed by
docs/mde.md §4's recomputation with the real metric on the training split and the ρ that SS2
measures there, and never below ±0.0140. It is recorded, with its date, before any test set is
opened (S11), and the paper states it. A true gain of zero then passes about two times in
three whatever ρ is, at the cost of a wider margin when ρ is large: at shape 1.0 about 1.5
times at ρ 0.1 and 2 times at ρ 0.2. The in-population test set keeps ±0.0140 and its
game-level interval, since its claim is about its own players and ρ does not affect it.
Decided by the primary researcher on 9 December under Dr. Hany's delegation of the choice.
Alternatives: keeping ±0.0140 for the cohort and stating in advance that its test is
underpowered, which would likely conclude nothing if ρ is near 0.1; making the equivalence
claim on the in-population set only, which drops the claim about new players that the cohort
exists to test.

**D138 · 2026-12-12 · The corpus counts only games started from opening night, 13 December
2026, to 14 February 2027, by the Eastern date each started; the rest are stored and left out,
and the study's site takes no new tables after 14 February.**
The study's site has taken tables since 8 December (`FISH_OPENS`, D124), so that it could be
checked before launch, but the invitations, the planning doc and the datasheet all say
collection runs from 13 December to 14 February. Games started before opening night are
therefore not study games, and games started after 14 February could no longer be withdrawn
(the last day to withdraw, Consent Screen §1). Membership gains one standing,
`outside_collection`, for a game that started outside these days
(`fish_server.corpus_export.membership`); the export, `stats` and `exclude` read the days
from the site's `FISH_COLLECTION` (`2026-12-13/2027-02-14` on the study's site, set in the
Blueprint and checked against `fish_server.study.collection("v1.0")`), and the export's
summary prints the days it used. It is unset on the pilot site, whose games of 1 to 5 December
the pilot report still reads, and in development and tests, where every day counts. The start
decides, so a game begun late on 14 February counts. It is checked before the other reasons
after ruleset, so the summary shows every early game. From 15 February the study's site takes
no new tables (`FISH_CLOSES=2027-02-14`, beside `FISH_OPENS`; `fish_server.opening`), saying
in the lobby that the study's games have ended and thanking people, so no one plays a game
that cannot count; signing in, the study information and the account page stay up, and a game
already being played goes on. `try_server` expects `collection_over` from that day. If the
stretch gate passes (G1, 28 February), T8.3's cross-play games in March need tables again,
kept apart from the corpus; that is a new decision then, not a change to this one. Decided by
the primary researcher on 12 December.
Alternatives: counting the games of 8 to 12 December, which the invitations did not ask for;
taking the days from the consent text on each game's seats, which needs no setting but puts
wall-clock dates inside every function the tests call, so every test that plays a game today
would leave the corpus after 14 February; moving `FISH_OPENS` to 13 December, which needed a
deploy before opening night and would not have kept later games out; leaving tables open
after 14 February with the window alone, which keeps the corpus right but lets people play
games that silently do not count.

**D139 · 2026-12-13 · R.2.5 is corrected in place to describe the note-taking question; the
ruleset stays v1.2.**
R.2.5 said that participants attest they will not keep written notes, but no such attestation
was ever asked for: the consent screen's three confirmations are residence and age, taking
part, and no outside communication (Consent Screen §1), and the note-taking question is asked
after each game and recorded with it (T1.6, [corpus.md](corpus.md)). R.2.5 now says that.
R.10.1 asks for a new version when a rule changes; this corrects a description of what the
platform records, not a rule of play: no legal action, outcome, timer or observation differs,
`RULESET_VERSION` stays "1.2", and the golden games and the replay digest are unchanged. The
changelog in [rules.md](rules.md) records the correction with its date. Decided by the primary researcher
on 13 December.
Alternatives: v1.3, which would give games played under identical rules two labels in the
middle of collection, to be analysed separately by R.10.2 unless shown not to affect play,
and would need a deploy that ends every game in progress; leaving R.2.5 as it was, which
describes a promise the site never asks for and disagrees with the planning doc.

**D140 · 2026-12-14 · The Mathematical Methodology Audit is adopted; Research Questions §3.1
no longer calls leakage mutual information.**
The planning doc gains a tab, the Mathematical Methodology Audit: 13 audits (MMA1–MMA13) of
whether the methods in Research Questions support the claims the paper makes, each with its
estimand, assumptions, proof or counterexample, checks and closure, in an order of work that
gates T5.5's policy head (MMA2's conceptual part), T6.4 (MMA13's signed-off analysis
configuration) and T6.5 (MMA2, and MMA5's matching specification) before any test set is
opened. Dr. Hany agreed it on 14 December, after an independent review. It changes no primary
metric, split or earlier decision; each amendment it leads to is agreed and recorded on its
own, with the data already seen. Two follow from it now. First, MMA2 shows that the per-action
leakage score of Research Questions §3.1 is not the mutual information between action and
hand: when the rules-only distribution of hands is the true one and the policy is correct, its
mean is I(H;A|S) + E[log₂ p(𝓛_A|S)], an expected divergence, so the mutual information less
what the action's legality reveals; otherwise, as soon as earlier actions have carried
information, it can differ from it in either direction and can be negative. §3.1 now says it
measures what actions reveal beyond legality, relative to the rules-only distribution; the
estimator, its bias correction and the choice of n are unchanged. Second, MMA8: P2's martingale
test tracks a fixed fact (the holder at the deal, or the current holder with the public
transfers accounted for), and B2, which is a martingale only where a history is equally likely
under every consistent deal, is tested only on synthetic histories that meet that condition.
H2d is not changed yet: MMA12 shows that adding response times to the policy head's input does
not estimate the information timing carries, I(H;T|A,S), and its new wording is agreed before
any test set is opened. Decided with Dr. Hany on 14 December.
Alternatives: keeping §3.1's wording, which states a quantity the estimator does not estimate;
changing the estimator to target the mutual information itself, which would need a model of
the true hand distribution given the public history, the very thing RQ1 asks about, and would
no longer separate what the rules force.

**D141 · 2026-12-14 · Confirmatory decision rules; the in-population split is by permanent game
id; "locked" is defined; G1 gets its form. D135 and Research Questions §5.4 are amended.**
An independent review of the draft registration of the research and analysis plan found that
nothing said what result supports a primary hypothesis, that the in-population split would not
exist until the freeze although T5.5 fine-tunes B3 on human games in January, and that G1 had a
date but no criteria. Decided with Dr. Hany on 14 December, before any model has used a human
game and before any outcome has been computed on a corpus game. First, the held-out cohort
decides RQ1 and RQ2; the in-population results are supporting analyses with ordinary intervals,
outside the confirmatory family. Each primary metric is a ratio of totals: bits over
card-decisions for RQ1, bits over actions for RQ2. H1a and H2a are one-sided tests that the
metric exceeds zero and H2c is two-sided; each p-value inverts the cohort's primary bootstrap
procedure, the smallest α at which the matching interval excludes zero; Holm's correction across
the three holds the family-wise error rate at 0.05, and the adjusted p-values decide support,
with 95% two-sided intervals reported for estimation. This amends Research Questions §5.4,
which applied Holm only to the secondary family. Second, it amends D135: the cohort's primary
interval is the two-way one if SS2's estimate of ρ on the training split is 0.05 or more, the
point at which SS1 found the game-level interval's coverage fell to 87%, and the game-level one
otherwise; both are always reported, and a disagreement is reported as a robustness concern.
The MDEs are recomputed under these tests and added to [mde.md](mde.md) §4 beside the pre-launch
figures. Not rejecting a null is never read as equivalence, which D137's procedure alone tests.
Third, the in-population split is a deterministic hash of each game's permanent `game_id` with
a registered seed, so that withdrawals and exclusions move no other game
([corpus.md](corpus.md) §6); it is implemented, with loaders that enforce it and tests of
stability, overlap and cohort isolation, before B3 uses any human game. Fourth, "locked" means no
behavioural analysis, outcome metric, model evaluation, feature selection, tuning or other
research decision uses a test set; backups, exports, integrity replays, eligibility checks and
pre-specified monitoring may read it. Fifth, G1's quantitative thresholds, evidence and decision
authority (the RQ1 and RQ2 milestones, environment and baseline validation, compute, training
and cross-play runs, remaining hours, protected writing time, the site's readiness for
cross-play tables and the RQ3 protocol) are agreed before 28 February; H3's rule and whether it
joins the confirmatory family are fixed before G1; if G1 fails, RQ3 is deferred and the site does
not reopen for cross-play. The primary metrics, hypotheses and the equivalence rule are
unchanged. The audit records the rules as MMA14 and the split as part of MMA13.
Alternatives: leaving the decision rules to the analysis, which would let the choice of
interval, direction or correction follow the results; keeping D135's game-level interval primary
for the cohort, which SS1 showed undercovers when players recur; drawing the split at the
freeze on release game numbers, which withdrawals and exclusions would renumber and which would
leave January's B3 work unable to tell future test games from training games; developing B3 on
synthetic games only until the freeze, which would push T5.5 into March.

**D142 · 2026-12-14 · The held-out cohort's primary interval is the two-way one, always; the
confirmatory p-values and a t fallback are defined; H2d is redefined; SS1 is extended to the
whole procedure. D141 is amended.**
A colleague's review of D141, checked by an independent review, found that D141 called each
confirmatory p-value an inversion of "the cohort's primary bootstrap procedure", while the
two-way interval of `fish_research.ss1.intervals` is r ± 1.96·√V from a cluster-robust variance,
not a bootstrap; that choosing the interval by SS2's estimate of ρ could pick the game-level one
when it undercovers, and SS1 found the game-level interval already at 91.9% (RQ1) and 90.3%
(RQ2) for the cohort at ρ = 0.02, below D141's threshold; and that SS1 never tested the whole
procedure. Decided with Dr. Hany on 14 December, before any outcome has been computed. First,
D141's adaptive rule is replaced: the cohort's primary interval is the two-way one, always, with
the game-level one beside it, subject to the validation below. Second, the p-values: for H1a and
H2a, z = r / √V and p = 1 − Φ(z); H2c's statistic is D, human leakage minus the B2 policy's, with
z = D / √(V_human + V_B2) (V_B2 zero if B2's leakage is exact) and p = 2(1 − Φ(|z|)); a negative V
takes the existing fallback, max(V_player, V_game). Where the game-level bootstrap is used, p =
(1 + #{bootstrap values ≤ 0}) / (B + 1), B = 10,000, doubled from the smaller tail for H2c. An
untestable metric enters Holm with p = 1. The one-sided 95% lower bounds are reported,
unadjusted. Third, if the validation finds the normal reference anti-conservative, a t
distribution with G − 1 degrees of freedom (G the smaller of the numbers of players and games)
replaces it in every cohort two-way interval, bound and test, D137's 90% equivalence intervals
included; D137's margin stays 2.80 × the two-way standard error at 150 games, never below
±0.0140, whatever the recomputed MDEs ([mde.md](mde.md) §4) give. Fourth, SS1 is extended to
the whole procedure on synthetic data before any test set is opened: training and cohort
corpora from SS1's generator, ρ estimated on the training corpus, the cohort's two-way tests,
Holm; expected settings (participation shapes 0.5, 1.0, 1.5 crossed with ρ 0, 0.02, 0.05, 0.1,
0.2, under the complete null and each partial null, false nulls at 1× and 3× their MDE) decide,
stress settings (shape 2.5, informative participation, carryover, a cohort with twice the
training split's player share) are reported; 4,000 replications a setting; each Type I error
and the family-wise error at most 0.05 + 2 Monte Carlo standard errors, coverage at least 93%,
fixed before it runs; if the t fallback also fails, the rule returns to Dr. Hany. Fifth, H2d
becomes the difference in action-level belief updates between B3 and B3-no-time on the acting
player's hidden cards, from the other seats' views; it does not isolate the current action's
timing, since B3 also conditions on earlier response times, and an estimator of I(H;T|A,S) with
a model of response time stays an exploratory extension (MMA12). The cohort's monitoring gains
distinct cohort players with a primary game, games per cohort player and the share of cohort
primary-game seats held by the five most frequent cohort players, counts only, added to `stats`
in January. The primary metrics, the directions of H1a, H2a and H2c, the analysis sets and the
equivalence margin are unchanged.
Alternatives: keeping D141's adaptive rule, made conservative with the upper end of ρ's
interval, which still needs its threshold validated and still undercovers near ρ = 0.02;
restricting H1d to the actor's own cards for H2d, which would carry what earlier timing
revealed; an H2d that estimates I(H;T|A,S) directly, which needs a model of response time.

**D143 · 2026-12-14 · H2c is paired with B2's policy at the same human decision points; the
equivalence margin is written as a formula; the SS1 extension validates the equivalence test
on a separate batch; degenerate cases are defined; the confirmatory methodology is frozen until
S11. D142 is amended in two places.**
A colleague's review of D142, checked by an independent review, found that Research Questions
never said where B2's leakage is measured, and that D142's variance for H2c, V_human + V_B2 with
"V_B2 zero if B2's leakage is computed exactly", is wrong in general: computing B2's leakage
exactly at a position removes only the Monte Carlo error there, not the sampling variance across
positions, and estimates on the same positions are correlated. Decided with Dr. Hany on 14
December, before any outcome has been computed. First, H2c compares human leakage with the
leakage of B2's policy, at full memory, evaluated at the same human decision points: at each
aligned human action, B2's term is its expected leakage over its own action distribution, each
candidate action scored against its own legality-restricted reference with the same procedure
and correction as the human term (the true hand kept in the reference, or Layer 2's exact sum,
where B2 is deterministic); decision points are aligned by kind of action, and human Call presses
without a matching B2 decision are left out and counted. D is the ratio of totals of the
per-action differences, and its inference is the cohort's two-way procedure on those
differences, two-sided, with the paired game bootstrap beside it; the covariance is accounted
for by construction, and D142's phrase is withdrawn. The estimand is B2's policy on the human
distribution of decision points, not B2's own play; MMA2's check indicates, rather than
measures, the bias from estimating human leakage with a learned policy and B2's with its known
one. Second, D137's margin is written as a formula, δ_cohort = max(0.0140, 2.80 × SE₁₅₀), with
SE₁₅₀ the two-way standard error, projected to a 150-game cohort test set, of RQ1's information
gain on the training split with SS2's ρ ([mde.md](mde.md) §4); this restates D137. Third, the
SS1 extension also tests the equivalence rule, at true effects of 0, ±0.5, ±0.9, ±1 and ±1.25
times the setting's population margin, with the margin estimated in each replication from an
independent training corpus; a declaration is false when the true effect is at least the
estimated margin, and false declarations are held to 0.05 + 2 Monte Carlo standard errors in
every expected setting. Fourth, the extension chooses normal or t on a selection batch and
validates the result on a fresh batch with new seeds; its expected grid is 195 settings (15
cells of participation shape and ρ, each under the complete null and the 6 partial nulls with
false nulls at 1× and 3× their MDE), plus an all-alternative configuration, the stress kinds and
the equivalence settings; a timed benchmark on the M5 comes first, and if the full grid is too
long, replications are reduced in stress settings only, amending D142's 4,000 a setting there.
Fifth, statistical degeneracy (a single player or game among the clusters with observations, a
zero denominator or standard error) makes a test not testable, with p = 1 in Holm, never
supported and never equivalence; software or data faults stop the analysis for investigation
and are never converted into p = 1. Sixth, from this decision until the S11 analysis, the primary
metrics and estimators, H1a, H2a and H2c and their tests, Holm's correction, the cohort's two-way
procedure and the rule for adopting the t fallback, the equivalence rule and its margin formula,
the analysis sets, the partition and the meaning of "locked" (D135–D137, D140–D143) change only
for a demonstrated mathematical inconsistency, a failed validation criterion, an implementation
problem that prevents the approved procedure from running, or a new threat to validity supported
by concrete evidence. Decisions already scheduled (MMA2's closure, MMA5, the margin's record,
MMA13's configuration, adopting the t fallback by its pre-set rule, H3 and G1) are made under
their own rules; other concerns are recorded as notes in the Mathematical Methodology Audit; any
change after S11 is reported as a deviation.
Alternatives: B2's own bot-versus-bot games for H2c, independent but comparing different mixes
of positions, and needing its own degrees of freedom for the t fallback; choosing and validating
the reference distribution on one batch, which could fit Monte Carlo noise; no freeze, which
would leave the January build chasing a changing specification.

**D144 · 2026-12-15 · A withdrawn game is in nothing used after its removal: models and
recorded numbers behind results, decisions or the release come only from the frozen export
taken after withdrawal closes, with manifests checked against withdrawals; the H1c placebo
takes its timing from the main study, not the pilot.**
The main-study consent text says "Removed games are never used or published", and withdrawal
is open until 14 February 2027, but T5.5 fine-tunes B3 on the human training split from 18
January, and SS2's ρ, D143's SE₁₅₀ and the recomputed MDEs are computed on that split. The
pilot consent says pilot games "are not used to build or test AI agents", yet the H1c placebo
was to train on B0 games timed by the pilot's delay tables. Found by the Research Ethics
Verification and checked by an independent review; decided with Dr. Hany on 15 December.
"Never used" is read as from removal onwards, and the paper says so. Before withdrawal closes,
work on human games is development: its models and numbers guide the build and are never
reported or recorded as a decision's number, and design choices made on it (an architecture, a
learning rate) are not undone. Every model and recorded number behind a result, a decision or
the release (B3, B3-no-time, ρ, SE₁₅₀ and the margin, the MDEs) is trained or computed from the
frozen export alone, from weights that have seen no human data, before any test set is opened;
the frozen export, its cut-off, the manifests, the deletion of interim exports and removals
after the freeze are as [corpus.md](corpus.md) §6 sets out. The partition is unaffected: it
hashes the permanent `game_id` (D141), so a withdrawal moves no other game. The placebo's B0
games take their response times from the frozen export; the bots' delay table for live play
and the pilot-based floor of 0.0140 in the margin stay, as setting the bots' timing and planning
the study's statistics, which the pilot consent allows. Aggregates computed from pilot games
before a pilot withdrawal (the delay table, never changed once used, and the pilot MDE) are not
recomputed; "further use" in the pilot consent is read as no new use of the withdrawn games.
Nothing frozen by D143 changes: withdrawn games were always outside every analysis set, and the
estimators, tests and margin formula are unchanged; this fixes which export they run on
(registration amendment A6). The manifest check and a benchmark of fine-tuning time on the M5
are a January subtask, before T5.5 uses human games; the comments in `fish_agents.delays` and
`fish_server.pilot_report` that name the placebo are corrected with it.
Alternatives: closing withdrawal before any training, which participants were not told;
starting human training only after the freeze, losing five weeks of development; retraining
only if a manifest holds a withdrawn game, though the final models need the complete data
anyway; keeping pilot timing in the placebo, an arguable conflict with the pilot consent for no
scientific gain.

**D145 · 2026-12-16 · The in-population split hashes each game's deal seed, not its internal
`game_id`; mixed games are in no set; the partition is `fish-partition-v1` with a seed derived
from its name, and the loader locks the test sets.**
D141 split the in-population games by a hash of each game's permanent internal `game_id`. That
id never leaves the server and release ids are renumbered on every export, so the split could
be computed only on the server: a new record format carrying it, a bridge in
`scripts/check_export.py` from last week's copy, and a production deploy during collection.
Every record already carries the game's deal seed, which never changes between exports and is
released. Decided with Dr. Hany: the split hashes the deal seed. It keeps every property D141
asked for (fixed before any outcome, unchanged when other games are added, excluded or
withdrawn) and adds one: anyone can recompute it from the released corpus. The algorithm,
`fish-partition-v1`, is in [corpus.md](corpus.md) §6 with its thresholds (⌊0.70 · 2^64⌋,
⌊0.85 · 2^64⌋, exact integers); `fish_rules.partition` implements it with golden vectors. Its seed
is not drawn but derived from the name (the first 8 bytes of SHA-256 of `fish-partition-v1`):
collection opened on 13 December, and the weekly export of 14 December held 33 corpus games,
so a drawn seed could in principle have been tried until those games fell well; a derived one
cannot, and anyone can check it. No corpus game has been used for any model and no outcome has
been computed on one. Two games with the same seed, which the integrity check `seeds` flags,
always land in the same set. Games mixing cohort and other people, which D141 kept out of the
cohort test set and training and Research Questions §5.1 keeps out of validation (the cohort's
games are never used for training, validation or tuning), are in no set at all, counted and
reported. The loader (`fish_research.splits`) refuses a test set without the S11 analysis's
unlock value; it guards against accidental use, and a test checks that nothing else names that
value. D144's remark that the partition hashes the permanent `game_id` is superseded; its point
stands, since the seed is as permanent. This changes the wording of D141's partition, which D143
froze. The registered procedure could run, but only with a new corpus format and a production
deploy during collection, itself a risk to the data; the new key keeps every property D141
required, and Dr. Hany judged that this meets D143's ground of an implementation problem. No
estimand, test, analysis set's definition or margin changes (registration amendment A7).
Alternatives: the internal `game_id` with a `split` field in a new `fish-corpus-v3` and a
production deploy; a drawn partition seed; mixed games hashed like the others and kept only if
they fall in the in-population test set.

**D146 · 2026-12-16 · Manifests list deal seeds and are checked against the newest export.**
D144 asked every model and recorded number to carry a manifest of the permanent `game_id`s it
used, checked against the withdrawal records and kept on the server. The training code reads
the export, which carries no internal id, and the withdrawal records are on the production
server, so that check would need the server and a production deploy during collection. The
deal seed is as permanent and is in every record (D145). Decided by the primary researcher:
a manifest (`fish_research.manifest`, `fish-manifest-v1`) lists the export's name, date and
SHA-256, the partition and sets, and the deal seeds of the games used, and
`scripts/check_manifest.py` fails if any of them is missing from the newest export. A game
leaves the export when a person in it withdraws, when it is excluded after a fault and when it
is removed after the freeze, so this catches all three, which is stricter than D144's check of
withdrawal records alone. Given the frozen export's SHA-256, the check also fails for a
manifest made from any other file, so no development model can pass as a final one. A
manifest holds no personal data, so it is kept with what it describes rather than deleted with
the study database. D144's purpose and rules are otherwise unchanged; nothing D143 froze is
touched. The comments in `fish_agents.delays` and `fish_server.pilot_report` that named the
placebo are corrected (D144).
Alternatives: internal `game_id`s checked on the production server, as D144 first wrote it.


**D147 · 2026-12-16 · SS2's estimator of ρ and the projection of SE₁₅₀ for the cohort's
margin.**
D143 wrote the cohort's equivalence margin as max(0.0140, 2.80 × SE₁₅₀) without saying how SE₁₅₀,
the two-way standard error of RQ1's gain in a 150-game cohort test set, is projected from the
training split; that is part of the margin's record (MMA6), under D137's delegation. Decided by
the primary researcher, before any test set is opened (`fish_research.ss2`). The variance
components are moment estimates: with x = y/d − r each observation's per-unit residual, the
player component is the size-weighted mean of x·x' over pairs of observations sharing a player,
the game component the same over pairs sharing a game, and the residual comes from the squared
residuals; ρ is the player's share of an average observation's variance, as in SS1. The
projection gives each seat the training split's mean size and takes each game's own variance,
beyond its players', directly from the training split's game totals, so it includes RQ1's
game-level observation; the player term uses the cohort's realized games per player at the
freeze, scaled to 150 games, which are counts and not outcomes. On SS1's generator the estimator
recovers ρ (mean 0.002, 0.100 and 0.199 at true 0, 0.1 and 0.2 for RQ2; 0.093 and 0.187 at 0.1
and 0.2 for RQ1), and the projection is 0.93 to 1.02 of the cohort's actual spread for RQ2 but
0.84 to 0.90 of the cohort's own two-way standard error for RQ1 at ρ 0.1 to 0.2, partly because
the estimate of ρ runs about 7% low there. A margin that comes out small makes equivalence
harder to declare, not easier; the SS1 extension's equivalence validation, with the margin
estimated in each replication as D143 requires, measures the effect. MMA6's record of the margin
names this method and its measured accuracy.
Alternatives: a REML fit of the crossed random-effects model, slower and harder to run thousands
of times in the simulation; the training split's own participation, which understates the
cohort's repeat play; a simulated cohort from a fitted participation model.


**D148 · 2026-12-17 · The two-way test's small-sample treatment, and the SS1 extension's
selection rule.**
Selection batch 1 of the SS1 extension (commit 501eaff, docs/ss1x.md §4) returned to Dr. Hany
under D142's rule: neither the normal nor the t reference on CR1 kept Type I error, family-wise
error and coverage within the criteria when player participation is uneven. The estimates are
unbiased but the variance is too small, because H2c's variance comes almost entirely from about
44 player clusters of very unequal size. Dr. Hany asked for two remedies to be compared on
exploratory seeds (§6), and decided:
1. **The procedure's two-way tests use the CR2 variance and the t reference with Bell-McCaffrey
   degrees of freedom** (option 1), for H1a, H2a and H2c and for RQ1's equivalence interval.
   This replaces D142's choice between the normal and t references on CR1, which D143 froze.
   On the exploratory batch it beat option 2 (CR1 with effective-cluster degrees of freedom) on
   every error criterion. Its worst H2c Type I error was 0.064, against 0.089 for t on CR1, and
   every coverage and false-equivalence criterion passed. Most of its failures did not recur on
   a second root; H1a at about 0.058 in the most uneven cell did. It costs 3 to 6 points of
   power for all three hypotheses together.
2. **The selection rule pools two roots and derives its limit from the number of checks.**
   Selection batch 2 and validation batch 2 each pool two fresh roots at 4,000 replications
   per root, so 8,000 per setting, and judge option 1 alone. The error-rate limit (Type I,
   family-wise error, false equivalence) is set so that a test that is exactly valid passes
   every check together with 95% probability, using the real dependence between checks
   (corpora are paired across the grid). It is calibrated from the exploratory batch's option-1
   p-values turned into ranks within each check, which keeps the dependence but removes option
   1's actual rates. It is computed and committed before either batch runs. Coverage stays at
   0.93. Option 1 is confirmed if it passes both batches; otherwise the question returns to
   Dr. Hany. Pooling makes the estimates more precise, and the derived limit corrects for
   multiplicity: with about 2 SEs per check across the grid, even an exactly valid test would
   fail one to three cells by chance.
Alternatives: option 2; a wild cluster bootstrap; keeping D142's references and reporting the
inflation; for the rule, keeping it unchanged, judging pre-specified cells only, pooling
alone, or a margin chosen by eye.

**D149 · 2026-12-17 · Option 1 accepted with its residual excess disclosed.**
Selection batch 2 (commit 9a9333a, docs/ss1x.md §7.1) returned to Dr. Hany under D148's rule.
Option 1 failed in three of 15 cells, all at participation shape 1.5. The one reproducible
excess is H1a's Type I error at shape 1.5, rho 0.2: 0.0594 pooled over four independent
roots (95% CI 0.056 to 0.063), against a limit of 0.0575; that cell's family-wise failures
(up to 0.0635) mostly follow from it. H2c at shape 1.5, rho 0.05 was marginal (465 rejections
against 460). Coverage and false equivalence passed everywhere. Dr. Hany decided:
1. **Option 1 stays the procedure** (D148), and the failed criterion is reported as a deviation
   from D148's rule. Under highly uneven participation H1a's Type I error is about 0.059
   rather than 0.05, and this is reported as a limitation of the procedure.
2. **Validation batch 2 runs as planned**, with the same limit (0.0575), and the five
   shape-1.5 cells are named in advance as known to be marginal: they are measured and
   reported, not judged (`fish_research.ss1x.report.REPORTED_ONLY`). Option 1 is confirmed if
   it fails no criterion in the other ten cells; otherwise the question returns to Dr. Hany.
Alternatives: Imbens-Kolesár degrees of freedom with an estimated within-cluster correlation;
a wild cluster bootstrap; tying the claim to the cohort's measured participation shape and rho.
Each would have been a further change after seeing results, and the first two another round of
batches.

**D150 · 2026-12-18 · Option 3, and the SS1 extension's stopping rule.**
Validation batch 2 (commit bf70e0a, docs/ss1x.md §7.3) returned to Dr. Hany under D149's rule:
option 1 failed H2c's Type I error at participation shape 1.0 with rho of at least 0.05
(0.059 to 0.061 against 0.0575). Pooled over five independent roots (20,000 replications per
cell), option 1 is exact at rho = 0 for every shape, and its excess grows with the
within-player correlation: H2c 0.055 to 0.057 at shape 1.0 and 0.058 to 0.061 at shape 1.5,
H1a 0.057 to 0.059 at rho 0.2. Its Bell-McCaffrey degrees of freedom assume independent errors
and do not change with rho. Dr. Hany decided:
1. **Option 3 is tested: CR2 with Imbens-Kolesár degrees of freedom**, whose working model has
   correlation within players and within games, each estimated from the test's own residuals
   (`fish_research.confirmatory.twoway`, `dof="imbens-kolesar"`). The variance is option 1's; at
   estimated correlations of zero the degrees of freedom are option 1's.
2. **It is tested once:** an exploratory batch on fresh seeds comparing options 1 and 3; a limit
   recalibrated by D148's method from option 3's own p-values and committed before the next
   batch; then selection batch 3 and validation batch 3, each pooling two fresh roots and
   judging every cell.
3. **Stopping rule, fixed now:** whatever those batches show, the procedure changes no further.
   If option 3 passes both, it becomes the procedure. If it fails either, the procedure is
   whichever of options 1 and 3 has the lower pooled excess, and that excess is disclosed as a
   limitation, as in D149. An option's pooled excess is the largest complete-null Type I error
   over 0.05, over every cell and hypothesis, pooling all of that option's independent roots:
   for option 1 the five roots of §7.3 and the exploratory batch's; for option 3 every root
   it runs on. The procedure stays option 1 (D148) until then.
Alternatives: accepting option 1 with a wider disclosure; a wild cluster bootstrap.

**D151 · 2026-12-19 · The confirmatory procedure is option 3 (by D150's stopping rule).**
Option 3 passed selection batch 3 (commit 98bf3c3; docs/ss1x.md §8.2)
and failed validation batch 3 in one cell: H1a at shape 1.5, rho 0.02, 0.05775 against 0.05725
(§8.3). D150's stopping rule, fixed before either batch ran, then sets the procedure to
whichever of options 1 and 3 has the lower pooled excess. Pooled over all their independent
roots, option 1's is 0.0100 (H2c at 1.5 / 0.2, 0.0600 over six roots) and option 3's 0.0034
(H2a at 1.5 / 0, 0.0534 over five). So the cohort's two-way tests, and RQ1's 90% equivalence
intervals, use CR2 with the t reference on Imbens-Kolesár degrees of freedom whose working model
has within-player and within-game correlation estimated from each test's residuals. Its excess,
at most 0.0034 in any cell of the grid, is disclosed as a limitation, and validation batch 3's
failed criterion as a deviation. The SS1 extension is closed and the procedure changes no
further. Decided by the rule; recorded by the primary researcher.

**D152 · 2026-12-19 · The rules' symmetries: every card map exactly, 18 seat maps over seeds
(A1).**
`fish_rules.symmetry` relabels every object the code passes around, and the tests record what
holds (docs/symmetry.md):
1. **Card maps**, every shuffle of the sets and of the cards within each (S₆ ≀ S₉), are exact
   symmetries for a fixed seed: the rules ask only which set a card is in and who holds it,
   and after the deal the draws pick only seats. Steps, views, Layer 1 and whole games relabel
   exactly, from a relabelled start.
2. **Seat maps** are symmetries only if they keep teams together (R.1.1) and commute with the
   clockwise step of call priority (R.8.1): the 18 of ℤ₃ ≀ ℤ₂. They hold over random seeds,
   not for a fixed one. Every step no draw decides is exact; each draw's outcomes are equally
   likely as their images; and the code around each draw is exact with its outcome injected.
   So, treating the seeded streams as independent uniform sources (an assumption, not a
   guarantee of determinism.md), a history and its image are equally likely under any policy
   that is seat-equivariant in distribution, B0 among them. A history here is the sequence of
   states, the order of a window's answers and of a vote's ballots forgotten. The other 54
   team-preserving maps break priority, and the rest split a team.
3. **B1** (b1-v1, frozen) is exact where its best option is unique, equivariant in
   distribution through its uniform tie-break, and not equivariant where it assigns a set it
   cannot fully place, from Layer 1's example deal and the lowest-numbered teammate. That
   touches at most about 1 decision in 13,000 in environment games (scripts/b1_guesses.py),
   more possibly on the website, where a bot can take over a call it did not choose.
4. The module lives in fish-rules for A3's canonical forms and relabelled training. Relabelled
   copies of human games wait on their own checks: card copies on A2, seat copies on a check
   A2 does not cover. No rule changes.
Alternatives: keeping the maps in the tests (A3 would need them again); testing seat maps by
whole-game frequencies alone (a smoke test, kept as the nightly chi-square check, but no
proof). Decided by the primary researcher.

**D153 · 2026-12-20 · What the rules alone predict about hands, exactly, two ways (C3, X1).**
`fish_research.baselines` computes, as exact fractions, what the rules predict before anyone
plays well or badly; `fish_research.baselines_gf` derives the same counts from generating
functions, independently (docs/baselines.md):
1. **The model.** The deal is uniform (R.1.4). Deal-time figures condition on nothing or on
   the observer's own hand; mid-game figures on that hand and the public hand sizes alone, so
   they ignore the history and are the floor Layer 1 and B2 improve on. Choices are uniform
   among legal ones, as B0 makes them. Each figure states what it conditions on.
2. **The ask-direction null.** A random legal asker names a set with chance proportional to
   6 − h, so it leans toward sets it holds fewer of: at the first ask the named set holds
   1.402 of its cards on average, against 1.495 for a uniform choice of askable set and 1.755
   for RQ2's hand-count policy. "People ask for sets they hold more of" is measured against
   1.402, or per ask against `ask_null`. This is exploratory context: RQ2's registered model
   and test stay as D143 froze them.
3. **Checks.** Every count is checked exactly by brute force on small decks and against X1;
   the deal and B0 are checked against them nightly under the `statistical` marker, at 0.001
   each, as smoke tests. X1 sums over roots of unity modulo the prime 2^64 − 2^32 + 1, not in
   floating point, which cannot give Fish's counts exactly.
Alternatives: simulation alone (approximate, and could not check the engine against itself);
floating-point roots of unity for X1 (wrong by several units at Fish's size). Decided by the
primary researcher.

**D154 · 2026-12-20 · L1: Layer 1's possible holders scaled to the hand sizes (L1, K1, R3).**
`fish_rules.deduce.scale` turns a Layer 1 deduction into probabilities by Sinkhorn–Knopp
scaling, and `fish_research.l1score` scores it against the floor on RQ1's cards
(docs/l1.md):
1. **The model.** The one table with Layer 1's zeros, rows summing to 1, columns summing to
   the hand sizes now (R.2.2), and the form a(card) · b(seat) on the allowed entries. It is the
   maximum-entropy table under those constraints (K1). It uses no joint knowledge (R.3.2's
   "held one of these", one seat per card), so it sits between the floor and B2.
2. **The stopping rule.** Stop straight after a row step once every column sum is within
   10⁻⁹ of its target; raise after 10,000 passes. The scaling converges on every table Layer 1
   gives, because Layer 1's exactness supplies a table with the sums that is positive on every
   allowed entry (R3); the most any position needed in the scoring run was 142 passes.
3. **The result.** In bot games with memory L1 beats the floor by 0.029 to 0.036 bits per card
   (95% intervals within ±0.001), growing through the game. With no memory it can lose, since
   it overweights seats that have gained cards in public.
4. **Its standing.** Exploratory context for RQ1. RQ1's registered comparison (B2 − B3) and
   everything D143 froze are unchanged; the comparison with B2 follows T5.3.
Alternatives: the floor's equal weights (ignore the hand sizes); B2's exact marginals (need
T5.3, and are not the cheap middle step); a fixed number of passes (no guarantee the sums
hold). Decided by the primary researcher.

**D155 · 2026-12-20 · DY1: why B1 needs memory to finish.**
`fish_research.dy1` describes a B1 game by what can end it, and `scripts/dy1.py` measures six
B1s at 12 memory settings, 500 games each (docs/dy1.md):
1. **Two ways to stall.** A game is locked when every open set is held by one team, split
   between teammates: every ask then fails, so a locked game stays locked and finishes only if
   its sets are proved (nicknamed the Jail House Lock, docs/dy1.md §2). A game that has not
   locked can churn: cards keep moving and nobody remembers where. A game finishes before it
   locks, or by proving locked sets after.
2. **Claim A.** With no memory a seat knows an unseen card's holder only when one other seat
   holds cards, so a locked game with both teams holding cards never finishes. Proved, checked
   against Layer 1, and seen in all 199 no-memory games that locked.
3. **Claim B.** With memory, misses place cards. A proof made in a lock rests on a median of 84
   events with full memory, so the rate of escaping a lock rises steeply with k; from last-24
   every game finishes. A chain with one proof rate per locked set predicts the locked games
   that finish from last-6 up, and too few below.
4. **Not monotone.** Last-2 finishes 90 of 500, against 263 at last-1 and 167 at last-3; the
   dip is in games that never lock, and its cause in B1's ask rule is left open. B1 stays as
   it is (D85).
Alternatives: a chain on full public states (far too large, and the stalls live in a small
summary); reporting finish rates without the routes (T6.7 would have numbers without a reason).
Decided by the primary researcher.

**D156 · 2026-12-20 · GT1 and N1: which game Fish is, and what a gain in bits buys.**
docs/framing.md frames RQ3 and RQ1 for the paper; nothing registered changes:
1. **GT1.** Fish is a two-team zero-sum game in extensive form, with chance, imperfect
   information and no private channel within a team, so the minimax theorem need not hold
   (Schulman and Vazirani, 2019). With coordination before play (TMECor; Celli and Gatti, 2018)
   the game between teams has a value. RQ3's cross-play gap is read as an equilibrium-selection
   problem inside a team: A1's symmetries map any good plan to equally good ones, so independent
   runs settle on different conventions (zero-shot coordination; Hu et al., 2020). Stated as
   interpretation, not as theorems about Fish.
2. **N1.** If the stronger model's belief is the true distribution given inputs that include
   the weaker model's, a gain of g bits per card can change how often a card's holder is named
   right by at most √(2 g ln 2): 0.12 at g = 0.01, 0.26 at 0.05. A ceiling, not a prediction,
   and for one card only. `fish_research.n1` computes it and the check of its assumption.
3. **The check's limit.** Average KL matching the measured gain is necessary, not sufficient:
   for a model of L1's form against one of the floor's, the two are equal by an identity,
   whether or not the model is true. The check can refute the assumption, never confirm it.
Alternatives: leaving RQ3's gap without a game-theoretic reading; reporting N1's bound without
the check (it would rest on an untested assumption). Decided by the primary researcher.

**D157 · 2026-12-20 · CC1: why exact counting is feasible in Fish.**
`fish_research.cc1` and docs/cc1.md prove the bounds D133 states for B2's count:
1. **In general** the count's state, how many cards each seat has received, has at most
   (n + 1)^(k − 1) values per card for k seats and n cards: polynomial for fixed k. The
   permanent's #P-hardness needs the seats to grow with the cards.
2. **For Fish**, an exhaustive search over every vector of hand sizes gives at most 55,252
   states at a card in the public view, 6,000 in a seat's view with full memory and 11,606 with
   any memory. All three are reached: the first two at the deal, the third on a constructed
   table.
3. **The mask** has at most 6 bits in the public view and 5 in a seat's view, since a seat
   never has an "at least one" fact of its own; D133's 2^6 is the public view's.
The cost cited is D133's prototype's; T5.3 adds its own. Alternatives: leaving the bounds to
the prototype's scratch script (no tests, outside CI). Decided by the primary researcher.

**D158 · 2026-12-22 · T5.3: Layer 2's exact count and B2 (`b2-v1`).**
`fish_agents.layer2` counts the deals and `fish_agents.b2` plays from the count (docs/b2.md):
1. **The count** is D133's, in whole numbers, with one addition from A4: the largest group of
   interchangeable cards is placed together by a multinomial coefficient. It gives the same
   answers. On an M5 MacBook Pro a seat's view with full memory takes 9.4 ms on average against
   the prototype's 22.7, and the public view 101 ms against 243.
2. **The policy** calls only what it can prove, as B1 does, asks the ask likeliest to succeed, and
   makes a forced call likeliest to be right. Ties are broken uniformly, so its distribution over
   actions is exact, as D143 needs. Frozen as `b2-v1`; environment only.
3. **The reference** (MMA3) is uniform over the deals that fit, each counted once. In six games
   the engine's own replay of every placement gave the same totals. It is a rules-only reference,
   not a model of play.
4. **Results.** With full memory every game finishes and B2 wins 132 of 200 against B1. With
   short memory it finishes less often than B1 (70 of 200 at last-8 against 105 on the same
   deals), mostly by churning; T6.7 reports finishing shares. Hand sizes alone (L1) are 28%, 14%
   and 26% of B2's gain over the floor in B0's, B1's and B2's games.
Nothing D143 froze changes. Alternatives: calling above a chosen probability (a threshold to
defend, and calls that can be wrong, so B1 and B2 would differ in two ways at once); the count
without grouping (one no-memory game took 271 s on a 2-core Linux machine, against 16 s).
Decided by the primary researcher.

**D159 · 2026-12-23 · T5.4: the synthetic set's record (`fish-synthetic-v1`) and mix
(`fish-mix-v1`).**
docs/synthetic.md has both in full:
1. **The record** is the game record plus the bot and memory in each seat. Bots draw only from
   the game's seed, so playing a record again checks that those bots made it. Files are named by
   the SHA-256 of their uncompressed bytes.
2. **B3's games** are 100,000 for training and 5,000 for validation, with every seat drawn on its
   own: 10% B0, otherwise B1 or B2 with full, last-24 or last-8 memory, equally likely.
3. **The placebo's games** (H1c) are six B0s: 100,000, 5,000 and 5,000 for training, validation
   and test. Their response times come later, from the frozen export (D144), in a separate file.
4. **Same-bot games**, for sanity checks and stretch goals: 5,000 of six full-memory B1s and
   5,000 of six full-memory B2s.
5. **Seeds.** Each part has its own range from 10,000,000,000 up, so no deal is shared between
   parts or with any earlier run. A part may grow at its end.
Nothing D143 froze changes. Alternatives: tables of six forgetful bots (at last-8, 21 of 40 games
finished and 37% of asks were made locked); no B0 (about 1% of calls are wrong, so B3 would hardly
see a mistake); 30,000 mixed games (an hour's run instead of about three; T5.5 will show how many
are needed). Decided by the primary researcher.

**D160 · 2026-12-23 · H2a tests whether the hand helps to predict asks (MMA2's conceptual part).**
MMA2 proved what the leakage score measures (docs/leakage.md). A player asking at random scores 0.18
to 0.26 bits per ask at bot-game decisions, about 30 to 40 times RQ2's MDE (0.0062), so "human
leakage is above zero" would pass whatever people do. Comparing with a random asker does not repair
it: a habit unrelated to the hand moves a player to either side.
1. **H2a.** On the held-out cohort's asks, the policy head that sees the acting player's hand
   predicts the ask better than a hand-blind head, which uses the hand only to exclude illegal asks.
   One-sided. Support shows that asks depend on the hand beyond legality, not intent, signalling or
   how much is revealed.
2. **Metric: the choice gain.** The sum over asks of log2 [π̂(ask) / π̂₀(ask)] over the number of
   asks, in bits per ask, given that an ask is made. Both heads are renormalised over legal asks. A
   decision with one legal ask scores 0 and is counted. Calls and after-call choices are descriptive.
   It replaces mean leakage as RQ2's primary metric.
3. **The hand-blind head** sees the policy head's public inputs and no others. The hand enters only
   as a mask, and a test swaps the hand to check it. It can choose among all asks at once, a set
   first, or anything between. It is trained separately, on the same games, with the same
   architecture, tuning budget, stopping rule, seeds, pretraining and auxiliary losses (its targets
   from public inputs only).
4. **Fixed before any test set opens,** in MMA13's configuration: both heads in full, and a floor in
   each of 0.001 spread evenly over legal asks (and whether it applies in training or only in
   scoring). Both are used as trained, whichever fits better.
5. **Checks.** The same pipeline is refitted to askers whose behaviour is known, at training-split
   decisions, and scored on games not used for fitting, tuning or stopping. For each hand-blind asker
   of docs/leakage.md §8 the one-sided 95% upper bound of the gain must be below 0.01 bits, and for
   the asker who prefers fuller sets the lower bound must be above it. One null simulation with the
   heads' own log ratios must not reject more often than 0.05 plus two Monte Carlo standard errors.
   Every attempt is recorded, and all checks are rerun after any change. An asker with a favourite
   set per player is reported, not judged.
6. **Verdict.** H2a is supported if its Holm-adjusted p is at most 0.05 and its estimate exceeds the
   largest upper bound among the hand-blind checks. If a check fails, H2a is reported as not
   interpretable, enters Holm with p = 1 and is not supported.
7. **Unchanged:** the test's form (D151), Holm across the three, the cohort deciding, H1a, H2b, H2c
   and H2d. Mean leakage stays RQ2's descriptive metric and H2c's, and is reported beside a random
   asker's score at the same asks. Its name stays "leakage": the policy model's log-likelihood ratio
   relative to the rules-only hands, never mutual information.
Limits: differences between players, memory, and public habits that the hand-blind head represents
less well than the policy head can appear as a gain. No gain is not evidence of a hand-blind player.
Ground under D143: a new threat to validity with concrete evidence. Accessed before the decision: no
main-study outcome and no choice gain on any human game; the pilot's hand-count proxy for leakage
(docs/mde.md §3) was known. Amends Research Questions §3.1, §5.3 and §5.4, D141 and D143.
Alternatives: keeping H2a and reporting the random score beside it (a test that cannot fail); a
random asker's score as the null (above). Agreed with Dr. Hany on 23 December 2026.

**D161 · 2026-12-23 · Response time, and what H1d and H2d can show (MMA12).**
docs/timing.md has the definitions and proofs.
1. **Two times.** A person's response time (docs/corpus.md §5.3) is unchanged. A *public wait* is how
   long everyone saw the game wait before an event (`fish_rules.corpus.public_waits`). Models may use
   public waits only: the log also times presses that lost, who opened a window and every vote, none
   of which other players see (R.4.3, R.5.2, R.8.3).
2. **When.** A wait may be used once the action that ended it has happened, never to predict that
   action. So the policy head and the hand-blind head see earlier waits only.
3. **H1d** is unchanged. It is read as: how long players take helps to predict hidden cards beyond
   their choices. It does not show that anyone's time depends on their cards, since waits also show
   who is playing. B3-no-time gets the same data, tuning budget, stopping rule and seeds as B3.
4. **The shuffled control** is reported beside H1d: the trained B3 is scored again with each player's
   waits shuffled among their own events of the same kind in the same game. If its loss does not
   rise, that fits a gain from pace alone, without proving it. If it rises, that shows nothing by
   itself. (Reworded 25 December 2026: it first said "the gain is only pace".)
5. **H2d scores every card** hidden from the observer both before and after the action, on whether
   the actor holds it, in log loss. Scoring only the cards the actor holds would reward a model that
   leans towards the actor. It covers actions with one known actor: asks, calls and the caller's own
   choice.
6. **The current-wait gain** is reported beside H2d: B3's loss after the action with that action's
   wait marked missing, less its loss with it, on the same cards. H2d's sign alone can mislead: it can
   be negative when an earlier wait was informative, and positive when the action's own wait was noise.
   B3 is therefore trained with some waits hidden at random; T5.5 sets how many, on validation data.
7. **All of these are secondary** (4 and 6 new, descriptive, outside every Holm family). An estimator
   of I(H; T | A, S) with a model of response time is no longer needed and is dropped.
Nothing D143 froze changes. Accessed before the decision: no main-study outcome; the pilot's published
delay table. Alternatives: every logged time (hidden information); taking out the network delay (others
cannot separate it, and the samples are private); replacing H2d by the current-wait gain (H2d is
registered, and costs nothing to keep). Decided by the primary researcher.

**D162 · 2026-12-23 · What B3 may see, and the analysis configuration (MMA13).**
1. **Inputs.** B3's models see only what a player could have known at that moment: their hand, what the
   table was shown, and what follows from the two (docs/features.md). `fish_research.features` is the
   one place inputs are built.
2. **The placebo's waits** come from the training split of the frozen export, not all of it as D144's
   wording allowed: the test sets must not shape a model (D141).
3. **The configuration** (docs/analysis-config.md) fixes the games, model choice, seeds, floors and
   scoring. What depends on B3 is marked open, filled in by T5.5 from training and validation games,
   and signed off by a decision entry before T6.4.
4. **The main choices:** fine-tuning on primary-set games only; one list of configurations for every
   model; five runs averaged into one model; a 0.001 floor in scoring only; no pooling of training
   and validation games.
5. **The deal is not scored**, as Research Questions §1 says ("after each event"). Scorers so far
   included it. Their recorded figures stay.
6. **Numbers taken from the training split** (the cohort's margin, the recomputed MDEs, H2a's checks)
   are cross-fitted in five parts, since B3's gain on games it was fitted to is not its gain on new
   ones. D143's formula and D147's projection are unchanged.
7. **The secondary family** is H1b, H1d, H2b, H2d and H2e, Holm-corrected on its own. Other secondary
   metrics have intervals and no p-values.
Nothing D143 froze changes: metrics, hypotheses, tests, analysis sets and the margin's formula are as
they were. Accessed before the decision: no human game. Alternatives: fine-tuning on every training
game (positions and bots unlike those scored); the best of several runs (rewards luck); p-values for
every secondary metric (a larger family with less power for the five hypotheses). Decided by the
primary researcher.

**D163 · 2026-12-23 · Whole-set probabilities, and whether beliefs fit together (MMA7, MMA8).**
docs/wholeset.md and docs/coherence.md have the proofs and measurements.
1. **B3's whole-set chances** are the law closest to B2's exact one (least KL divergence) that has B3's
   six card chances. A product of card chances is never reported as the chance of a set. Where no law
   has B3's chances, they move towards B2's until one does, and how much was kept is reported.
2. **The exact-set probability** is scored at each call by a person, from the caller's view just before
   the assignment, for the set called. B2, B3 and B3-no-time are compared by log loss in bits per call.
   The mean chance (0 to 1) is reported as registered, but rewards overconfidence.
3. **Call accuracy** is reported with why calls failed: the team lacked a card, a wrong assignment, or
   no time. Run-out calls are apart. B2's best chance on each call is shown beside it, as the best that
   counting deals alone can do, never as a ceiling on people. The same limits P1's call ceiling.
4. **B3 stays as registered**: Layer 1's zeros, the rest learned. B3 scaled to the hand sizes (goal L2)
   is reported beside it. Scaling lowers the loss at every position by a known amount, so plain B3
   can only understate RQ1's gain on this account, and the amount is reported.
5. **Every belief table is checked** (support, sums, known cards) and a failure stops the analysis. The
   five runs are averaged first, then the floor is applied, and scaling comes last.
6. **Calibration error** has ten equal bins over every hidden card and possible seat, for everyone,
   teammates, opponents and by stage. It is always shown with log loss and never ranks models: a
   model that spreads each card evenly scores 0 by construction.
Nothing D143 froze changes. Accessed before the decision: bot games only. Alternatives: the product,
rescaled to possible combinations (worse than B2 at 446 of 1,367 sets, even with perfect card
chances); a scaled B3 as the primary model (it needs an amendment, to gain what can be reported
anyway); a B3 that outputs whole deals (a different model from the one registered). Decided by the
primary researcher.

**D164 · 2026-12-24 · H1c's pass mark, and a random-asking reference beside H1a (MMA4).**
docs/placebo.md has the derivations and measurements.
1. **Random play gives cards away.** A perfect model of six B0s gains 0.0266 bits per card over B2 (95%
   interval 0.0251 to 0.0281), about twice RQ1's equivalence margin. An ask was likelier from a hand
   with fewer legal asks, and B2 does not count that. So "gains little" cannot mean near zero.
2. **H1c passes** if the placebo gains no more over B2 than the perfect model does, on the same cards of
   the placebo's test games (one-sided test at 5%, games resampled). A placebo that gains more has
   seen something hidden: the inputs are searched, and nothing is reported until it is found.
3. **The share of the perfect gain it recovers** is always reported. Under a half, a null RQ1 result is
   read as "B3 may have missed it", not as "people give nothing away".
4. **H1a, its test and its margin do not change,** but its reading is narrowed. Careful players whose
   every ask is an even pick among the legal ones let a perfect model gain 0.232 bits per card (0.208
   to 0.256). So H1a can hold for people who ask at random. It says that play carries information
   counting deals leaves out, not that it shows skill, habit or signalling.
5. **The random-asking reference** assumes only that every legal ask was as likely, and fits nothing
   (`fish_research.walk`). In both test sets its gain over B2, and B3's gain over it, are reported on
   the same cards, one seat at every 25th event, with intervals and no p-value. Only a B3 that beats it
   too supports saying that play carries what neither counting deals nor random choice accounts for.
6. **The placebo's gain is not subtracted** from the gain on people's games: B0's games are shorter and
   its positions differ.
Nothing D143 froze changes. Accessed before the decision: bot games only. Alternatives: replacing B2 by
the reference in H1a (its claim is true as it stands, and the reference does worse than B2 on B2's own
games, so it is no safer a baseline); a pass mark of near zero (a sound placebo would fail it). Decided
by the primary researcher.
Corrected the same day: the figures first read 0.0269 (0.0254 to 0.0284) and 0.247 (0.222 to 0.273). They
divided by the cards a player had not placed, where RQ1 also scores the cards only that player has placed.
No rule changes: H1c and the reference always compare models on the same cards.

**D165 · 2026-12-24 · How many alternative hands the leakage score averages over (MMA2).**
docs/leakage.md §10 has the measurements and the full rule.
1. **The registered correction and rule work.** At 138 asks from bot games and four ways of asking, from
   random to B2's, the number the rule asks for (58 to 20,693) leaves under 0.0001 bits of error after
   correction. With too few hands, the correction can make a sharp player's score worse: −0.030 bits at
   300 hands as B1.
2. **The number is chosen from training-split games only**, with cross-fitted policies, at the upper end of
   the 95% interval of the mean relative variance. One number for every action, recorded before the test sets
   are opened and not changed after.
3. **B2 gets its own number**, larger, because D143 keeps the true hand in its average, which lowers its
   score. It is large enough that this too is under a tenth of RQ2's minimum detectable effect, 0.00062 bits.
4. **The leakage score has no probability floor.** D162's 0.001 does not apply to it. Averages are taken from
   logarithms in 64-bit, so no legal action has probability zero.
5. **Both numbers, the mean first-order bias and the noise from the draws are reported** with the results.

This fills in what Research Questions §3.1 left open. The score, its correction, the 0.00062 and B2's
reference are as D143 froze them. Accessed before the decision: bot games only. Alternatives: a number for
each action (about a tenth of the work for sharp players, but a second sample to explain; allowed if
recorded first); leaving the true hand out of B2's average (changes what D143 froze, for a bias that more
draws remove). Decided by the primary researcher.

**D166 · 2026-12-24 · What may be claimed when people are compared with bots (MMA10).**
docs/platforms.md lists every difference between website games and bot games, and has the measurements.
1. **The platform hardly changes how bots do.** The same bots from the same deals, 1,600 pairs of games:
   nearly the same finishing shares and asks a game, and B2 beats B1 in 68.2% of website games and 67.0% of
   environment games (difference 1.3 points, 95% interval −2.6 to 5.1). Calls come a little later on
   the website, and a different player often makes them.
2. **Every comparison of people with bots states** the platform of each side, the bots' memory, the games
   left out and the share that finished.
3. **T6.7 compares calls people chose and had time to assign with calls bots chose**, and calls at run-out
   apart. B1 and B2 are right on every call they choose by design, so that figure is not a standard for
   people, and how many sets they call that way is shown beside it.
4. **One case in H2c is open**: the person asks where B2 would have called. It is settled with H2c's
   pairing (MMA14) before T6.5. Suggested: B2 chooses among asks there.
5. **RQ3 waits for G1**, and H3's rule and unit are set before it. Suggested: both kinds of partner play
   on one platform, and the deal is the unit.
Nothing D143 froze changes. Accessed before the decision: bot games only. Alternatives: running T6.7's bots
on the website's code (the results would hardly move); counting calls that ran out of time as wrong
in the comparison (bots cannot make that mistake). Decided by the primary researcher.

**D167 · 2026-12-24 · Who the results describe, and what is shown beside them (MMA9).**
docs/selection.md lists every step at which a game or person drops out, and how far that could move results.
1. **The results describe the eligible games people played**, in the primary set, by volunteers who chose to
   sign up. They do not describe all Fish players, or the games left out. Every game is counted at the
   step where it leaves (`fish_server.left_out`), and these counts are published with the results.
2. **RQ1's gain and the choice gain are also reported with each person counting about the same**: each of a
   person's games in a test set weighs 1 over their number of games there. In simulated cohorts, a link
   between playing more and giving more away moved the planned RQ1 estimate by up to 0.020 bits per card,
   and this one by under 0.001. Interval, no p-value. The planned estimates stay primary.
3. **H1b's test does not change, but its reading is narrowed.** Careful bots that ask at random show a rise of
   0.413 bits per card (0.296 to 0.502), because evidence adds up. So a rise does not show that people
   signal more or play better late in a game. Beside it: the random-asking reference's own rise, B3's rise
   less that, and H1b's figure over only the games that reach 18 or fewer cards before their last event.
4. **For H1b's comparison the reference is also scored at every event with 18 or fewer cards in play**, one
   seat each, since every 25th event leaves almost none. D164's overall figures keep every 25th event.
5. **After the freeze, on the training split**, the spread of play and its link to each gain are measured and
   put into docs/selection.md §4's formula. Descriptive, and it changes nothing above.
Nothing D143 froze changes. Accessed before the decision: bot games, simulated corpora, and the counts in
docs/runbooks/collection.md §6. Alternatives: making the person-weighted figure primary (it changes a frozen
estimand, and the planned one is a fair answer to its own question); testing H1b against the reference's
rise (a new hypothesis, late in the day). Decided by the primary researcher.

**D168 · 2026-12-24 · B2's loss beside H1b, and the deal's information budget (C2).**
docs/budget.md counts the bits of the deal left after every event, exactly, in 800 bot games.
1. **How fast a deal is used up depends on who plays.** Half of its 126.2 bits are gone by the middle of B1's
   and B2's games, and in the first 16% of games between careful bots that ask at random.
2. **What is left to learn per card falls through a game**, and B3's gain cannot exceed B2's loss on the same
   cards. The same gain late in a game is a larger share of what was left.
3. **Beside H1b, at each stage: B2's loss per card and the gain as a share of it**, on the same cards, with
   intervals and no p-value. H1b, its test and D167's figures do not change.
Nothing D143 froze changes. Accessed before the decision: bot games only. Alternatives: defining H1b by the
share (it changes a registered hypothesis); showing the exact count of bits instead (it counts cards jointly,
so it is not the ceiling on a gain added up card by card). Decided by the primary researcher.

**D169 · 2026-12-24 · The count as one coefficient, and Layer 1 checked without its flow (A4).**
docs/ring.md has the statement, its proof, the algorithm and the measurements.
1. **B2's count is one coefficient** of a product of linear forms, one variable per seat, in a polynomial ring
   cut off at the hand sizes. That is the line the paper gives beside CC1's bound.
2. **Written from that alone, it gives B2's counts exactly** at 5,922 positions, in 46% to 48% of its mean
   time for a seat's view and 68% to 72% for the public view. The hardest public positions still take 2
   to 3 seconds.
3. **With true and false for the numbers it gives Layer 1's answers without a flow.** They agreed for every
   card at 319,032 positions of 160 bot games. A fact misread from a game would escape this; the engine
   replay is the check for that.
4. **B2 keeps its own count.** `b2-v1` and every figure that rests on it stay as they are, and the faster
   count stays in `fish_research.ring`. The A4 goal said it would move into T5.3 if it was faster; its largest
   part, placing the biggest group at once, already had (D158).
Nothing D143 froze changes. Accessed before the decision: bot games only. Alternatives: moving the faster
count into Layer 2 (the same answers, but every check that rests on B2 would be run again, to save time
nothing needs yet). Decided by the primary researcher.

**D170 · 2026-12-25 · How the size of Fish is reported (CC2).**
docs/size.md has the table, the proofs and the sources.
1. **What was counted exactly is given exactly**: 2^126.2 deals, and 1.9 × 10^28 that fit one seat's hand at the
   start. The second leads the comparison with other games, since it does not depend on how long a game runs.
2. **Everything after the deal is given as a proved range**, never one number: 10^2084 to 10^2214 information
   sets. Beside it stands the range for a game of ordinary length, 10^264 to 10^307 at B2's average of 104
   asks, because the whole-game figure is mostly the 1,000-ask limit.
3. **Other games' figures come from the papers that computed them.** Bridge and Hanabi have none that we found for
   the whole game, and the table says so. Figures worked out here are marked.
Nothing D143 froze changes. Accessed before the decision: bot games only. Alternatives: one estimate of the
tree from its average branching, as for chess (it hides that the true size is not known); leaving the
1,000-ask game out (the rules allow it). Decided by the primary researcher.

**D171 · 2026-12-25 · "Public view", not "common knowledge" (EL1).**
docs/common.md has the theorem, its proof, two legal games and the counts.
1. **The public view is the deals that fit what the table has seen.** It is not called common knowledge, because in
   some positions everyone commonly knows more than it says.
2. **When they differ.** With only the seats each card may be with and the hand sizes, exactly when the cards in
   doubt form one ring round all six seats. "Held at least one of these" facts can also split the deals in other
   ways, or keep a ring whole. If any seat has no card in doubt the two are the same.
3. **How often.** Legal play can reach such a position. None was found in 160 bot games: 3,766 positions decided
   exactly, 2,346 by sampling, and 9,080 not looked at.
4. **Nothing measured changes.** B1, B2, B3 and RQ1 use what one seat knows. RQ2's leakage is measured against
   the public view by definition.
Nothing D143 froze changes. Accessed before the decision: bot games only. Alternatives: using the two words as
if they meant the same (false in the positions above); measuring leakage against common knowledge (it would
change RQ2's metric for a case not seen in play). Decided by the primary researcher.

**D172 · 2026-12-25 · What the miniatures say about signalling (GT2).**
docs/miniature.md has the games, the solver, its proof, every value and the checks.
1. **What was solved.** Four miniatures of Fish, exactly, for teams that agree a lottery over joint plans before
   play (TMECor), not a team-maxmin equilibrium as the goal first said. Two sets of four cards, the goal's own
   example, is out of reach.
2. **Certain misses.** Banning them costs a team something in two versions of one miniature, 1/60 and 1/10.
   Hiding which card was asked for costs nothing there, so the card they name is not what they are worth. What is
   left is passing the turn, and whatever the choice to pass it shows.
3. **Messages through ordinary asks.** In real Fish's last set, with four asks, a team that chooses its asks without
   looking at its hand loses half of what the position is worth to it.
4. **What the paper may say.** "In a miniature with Fish's rules, deliberate signalling can be part of best play",
   from point 3 and not from certain misses. A certain miss is not by itself evidence of a message or a mistake.
   It may not say "in Fish", or that teams without an agreement would play so. Point 3 is reported as found, not
   predicted.
5. **A limit on RQ2 to state beside it.** The leakage score measures what an observer learns who knows how players
   act in general. A rule known only to two teammates can tell them more than it shows.
Nothing D143 froze changes: RQ2's measure, tests and wording stay as registered. Accessed before the decision: no
games by people or bots. Alternatives: solving for a team-maxmin equilibrium (not a linear program, and it may
have no single value); reading point 2 as proof that certain misses are signals (the muted game does not
support it). Decided by the primary researcher.
Corrected the same day: point 2 first said that certain misses are worth something "not for what they say". A
muted miss still shows that the asker knew it would miss, and who was asked. No figure changes.

**D173 · 2026-12-25 · H2a's two heads are chosen by the same loss (MMA2, MMA13).**
D160 makes the policy head and the hand-blind head differ only in seeing the hand, with the same tuning budget and
stopping rule. D162 then chose B3 by belief and asks together, and the hand-blind head by asks alone. So the
policy head may not be at its best at asks, and the choice gain could look smaller than it is.
1. **For the choice gain,** in H2a, its checks, its MDE and the figures beside it, both heads are chosen by
   validation bits per ask: the configuration and the check at which training stops. Nothing else about their
   training changes.
2. **B3 stays as it was** for everything else: beliefs, leakage, H2b, H2c and H2d.
3. **What it costs.** The configurations tried are the same runs, with two checks kept from each. If the two losses
   pick different configurations, the one for asks needs its own five final runs and its own cross-fitted ones.
4. **B3's own choice gain** is reported beside H2a in both test sets, with an interval and no p-value, so that the
   choice made here is open to view.
Nothing D143 froze changes: H2a's metric, test, checks and verdict are D160's. Accessed before the decision: no
human game, and B3 does not exist yet. Alternatives: leaving it, since the uneven choice should make H2a harder to
support and not easier (true on average, but it hides real effects and is hard to explain); choosing the
hand-blind head by a joint loss too (its belief part cannot use the hand, so the two sums would not mean the
same). Raised by an outside reading of the documents. Decided by the primary researcher.

**D174 · 2026-12-26 · A row of 0 over 0 is not an observation (LG1).**
Writing the confirmatory procedure out (docs/confirmatory.md) showed that one row with total 0 and denominator 0,
such as a player who made no ask in a game, made a whole test "not testable" with p = 1. Its seat has no share of
the denominator, so CR2 has no factor for it. Such rows are now left out before the test, in every confirmatory
analysis. A player or game with nothing else does not count, as D143 already says of clusters with no
observations. A row with a total and no denominator is treated as before.
Ground under D143: an implementation problem that prevents the approved procedure from running. No result changes
for a table without such rows, and SS1's simulations had none. Accessed before the decision: bot games only, to
count how often a seat never asks (18 of 300 games between random players, none of 300 between full-memory
B1s). Alternatives: leaving it to T6.6 to write the tables without such rows (one slip there would void a main
result without an error); giving such a seat a factor of 1 (the same numbers, but the player and game would
still be counted). Amends D143. Agreed with Dr. Hany on 26 December 2026.

**D175 · 2026-12-27 · Two faults in the live game server, found while planning LG9.**
Both have been there since the site opened. Neither breaks a recorded game's replay.
1. **A newer connection was shown nothing.** A person who opened Fish again while the server still counted their
   older connection as open was sent only pings until something changed at the table. On their own turn nothing
   does, so after 60 seconds a bot took the seat (R.8.4). Tried over real sockets. A second tab does it, and so
   would a phone back on another network before the server noticed. **Now** the newer connection is sent the game
   at once. No row is added to the log, since the person was never away. Refreshing the page always worked.
2. **A late move was played as the bot's.** An input that waited in the game's queue while its sender's time ran
   out was applied after the bot had taken the seat, and the record gives it to the bot. The gap is a few
   milliseconds. **Now** due timers fire first, and an input from a seat a bot holds is dropped, as one that
   arrives a moment later already was.
Ground under D125: during collection game code changes only to fix a fault, recorded with the first game it affects.
That is the first game started after the deploy, which its `server_commit` shows. Rules, timers, bots, messages
and formats are unchanged. The games so far stay as they are: `scripts/seat_faults.py` counts what these can have
done, without reading any play. Alternatives: writing a disconnect and a reconnect for a newer connection (people
who opened a tab would look as if they had dropped out); giving a late move to the person (R.8.4 replaces a
player who does not act in time); waiting for the end of collection (fault 1 takes seats from people who are there).
**What they did**, in the 272 corpus games to 27 December, all played before the fix: no late move was played as the
bot's, and at most 1 of 28 seats handed to a bot was taken from someone whose page was still answering. Abandoned
games are not in the corpus, and a person who gave up on a blank page looks like one who disconnected.
Decided by the primary researcher; Dr. Hany is told.

**D176 · 2026-12-28 · A fault in the live game server, found by a crowd with bad connections (LG14).**
**The fault.** A player who presses Leave as their table forms was answered with the lobby, though they are seated.
The website then shows the lobby and says "You left the game. The game had to stop.", which is not so, until something
changes at the table. On their own turn nothing does, so after 60 seconds a bot takes the seat (R.8.4). It was there
since the site opened, needs no crowd, and was made to happen with six players. It does not break a recorded game's
replay.
**Now** a Leave from someone who is seated is not answered. They stay at the table they see.
**What it did.** In the 272 corpus games to 27 December at most 1 of 28 seats went to a bot while its person looked at
the lobby. That is the count of D175: a turn that ran out on a page that was answering. Someone who then closed the
page looks like anyone who left, and had pressed Leave. The games stay as they are.
Ground under D125: during collection game code changes only to fix a fault, recorded with the first game it affects.
That is the first game started after the deploy, which its `server_commit` shows. Rules, timers, bots, messages and
formats are unchanged. Alternatives: answering with the game as it is (the table sends it anyway); mending the website
(a page already open would keep the fault); waiting for the end of collection (it can cost a person their seat, and
the others at the table a minute).
Decided by the primary researcher; Dr. Hany is told.

**D177 · 2026-12-28 · Ten rules now say what they left to the reader; none changes, and the ruleset stays v1.2
(LG11).**
A second reader wrote the rules as a program from rules.md and determinism.md alone, with a list of 43 guesses
([second-reader.md](second-reader.md)). It allows the same moves as the engine and the site everywhere they were
compared. So the text was enough, but in places only because the reader guessed well.
**Now** R.4.2, R.4.3, R.5.1, R.5.2, R.6.1, R.6.2, R.8.1, R.8.2, R.8.3 and R.9 say what the game already did: when
windows open in the environment, that a declaration is made once, who wins a vote and when it ends, that run-out begins
at once and with whom, what the 1,000th ask does, and that nobody passes on the website. determinism.md lists the
actions and the state's keys, says that windows are recorded as actions and when nobody has the turn, and counts 222
frozen values where it said 223.
R.10.1 asks for a new version when a rule changes. No legal action, outcome, timer or observation differs, no code
changes, and the golden games replay, so this follows D139. Alternatives: v1.3, which would split games played
under the same rules in the middle of collection; leaving the text, so that the next reader has to guess again.
Decided by the primary researcher.

**D178 · 2026-12-29 · DY1's chain left out running out of cards; the chain and its rate are corrected (LG5).**
**The fault.** D155's chain says a locked game finishes only if enough locked sets are proved. A game also finishes when
a team has no cards left: asking ends and the other team must call the rest, right or wrong (R.6.2). The rate counted
those forced calls as proofs. It was found when LG5 asked who had won the locked games.
**What changes** in docs/dy1.md §§1, 2, 4 and 5, `fish_research.dy1` and docs/dy1-summary.json:
1. 309 of the 845 locked games that finished did so at the lock itself, with a team out of cards. At last-1 that is all
   18, so proofs that come in bursts are not the reason (D155, point 3).
2. The rate at which locked sets are proved is lower: 0.15 and not 1.7 (× 10⁻⁴) at last-1, 1,839 and not 4,186 with full
   memory.
3. The chain now ends a game when a team's sets are all proved, and is held up only to locks with both teams holding
   cards. It predicts too many finishes from last-1 to last-16, where it had mostly predicted too few. The reason
   is measured: the rate falls as a lock goes on, about a thousandfold at last-8.
**What stands**: how often games finish, the two ways to stall, Claim A, the lengths of proofs (which never counted forced
calls), that every game but one finishes from last-24, and the dip at last-2. No game was played again; the saved run was summarized
again. Nothing registered uses the chain. D155 is left as it was written.
Alternatives: only noting it on the page (its numbers would stay wrong); a chain whose rate falls with time (it would be
fitted to these games, and nothing needs it).
Decided by the primary researcher.

**D179 · 2026-12-29 · What counts as the reason for a certain miss, fixed before any person's game is looked at this way
(LG21).**
A reason is the smallest set of past events that, with the screen and the asker's own hand, rules out that the ask could
hit ([reasons.md](reasons.md)).
1. The pieces are whole events, since age belongs to events.
2. A card is taken to stay where it is unless it was seen to move, at no cost. So a reason is the least that has to be
   remembered.
3. Of several equally small reasons, the one whose oldest event is the most recent, then the next oldest, and so on. The
   shortest memory that would have been enough is kept beside it.
4. Asks where every legal ask was a certain miss are counted and left out.
5. The number to look at is the share whose reason is one event. Tried on two players whose mistakes are known, it is
   69% for one that forgets and 0% for one that never puts two events together. A single ask with a longer reason can
   be either, so nothing is said about single asks.
Exploratory. The registered memory test stays as it is, with its two groups. For people it waits for T4.5, uses the
training split, and is shown once Dr. Hany has agreed.
Alternatives: single statements as the pieces (an ask says three things, and nobody remembers one without the others);
charging for "it has not moved since" (every reason would hold nearly every event); Z3's first answer (not always the
smallest).
Decided by the primary researcher.

**D180 · 2026-12-29 · What a model of reasoning strangers says about signalling (LG16).**
docs/strangers.md has the model, its proof, every table and the checks.
1. **What was asked.** Two strangers in Fish's last set think about each other, a few levels deep, with nothing agreed. Can
   the choice of an ask carry a message beyond what the ask says by the rules?
2. **What the paper may say.** "In a model of players who reason about each other, a message can arise with no agreement: from
   what everyone has seen, or from a small habit that points at the asker's own cards." With it goes that where only the hand
   sizes are known there is none.
3. **What it may not say.** That people do this, or that it holds for Fish as a whole. No size is quoted without its
   settings, since the weight and the lean decide it.
4. **Beside D172.** GT2 is about teams with a plan and stays as it was. In its miniature these strangers send nothing along
   the line of play where the plan's message is needed.
5. **RQ2** keeps its registered measure, tests and wording. This is one more reason why leakage by itself does not tell a
   message from a mistake.
Exploratory. No game by a person or a bot was used. It says something new about play, so Dr. Hany was asked before it was
shown, and agreed on 29 December 2026.
Alternatives: fitting the weight and the lean to people (that needs their games, and is not planned); leaving it out of the
paper.
Decided by the primary researcher.

**D181 · 2026-12-29 · The research and analysis plan is registered on OSF: osf.io/xldfr.**
Deposited and public on 29 December 2026, after collection began and before any test set is opened, so it is never
called a preregistration ([registration.md](registration.md) has the files' hashes and what had been accessed).
1. **The protocol is attached, not copied into the registration**, so that there is one text. The version approved at M1
   was recovered from the planning document's history and is attached beside it.
2. **Private details are left out of the public copies**, and each place is marked.
3. **Later amendments, from A24**, are added on OSF as updates before a test set they affect is opened.

Alternatives: an embargo (the repository is public already); waiting for the open specifications (each week more games
would come in before the plan was on record; what is open is listed in the registration's §5).
Dr. Hany approved the registration and its public deposit on 29 December 2026.

**D182 · 2026-12-29 · Two mistakes in the SS1 extension are corrected; the procedure stays (SS1 Shared Tables Plan).**
Found by a review of the statistics on 29 December 2026 and confirmed with the extension's own code
([ss1x.md](ss1x.md) §10).
1. **The informative-participation null had true effects above 0**, so its family-wise error of about 0.20 counted
   real effects as false ones. Centred, on the same simulated groups, it is 0.038. That limitation, as D151 and
   Research Questions §5.4 give it, is withdrawn. Research Questions is corrected as registration amendment A24.
2. **Negative effects of H1a count as null.** The 60 settings with one were judged again from the stored
   results of every batch: no worst family-wise error moves by more than 0.00025 and none goes over its limit.
**What stays:** option 3, its limit, its pooled excess of 0.0034 and validation batch 3's failure. The recorded
settings stay in the grid, so every batch reproduces.
**Not settled here:** the same review showed that the test's error grows when players affect the scores of the others at
their table. The SS1 Shared Tables Plan measures that.
Alternatives: replacing the two settings in the grid (the batches would no longer reproduce); running the whole
extension again (nothing that decided it has changed).
No human game was used. Decided by the primary researcher.

**D183 · 2026-12-30 · A main test supports a conclusion only where it has been shown to work (registration amendment A25).**
An external review showed that the confirmatory tests err too often when players affect the scores of the others at their
table: any false claim in up to 17% of simulated groups at a coefficient of 0.5 ([shared-tables.md](shared-tables.md)). Other
ways of getting the standard error are being tried. This decides what holds if none works, or if the influence between
people is stronger than the tests can stand.
1. **The proven range.** A test may support a confirmatory conclusion only for as much influence as it passed at in
   both the selection and the validation batch of the SS1 Shared Tables Plan. The influence is measured on the training
   games, before any test set is opened, and the upper end of its 95% interval has to be inside the range.
2. **At least 29 people** must have scores in the held-out group's test set, the smallest number judged.
3. **Otherwise** the estimates and intervals are reported as not confirmed, never as no effect.
Ground under D143: a new threat to validity, with evidence. The tests, hypotheses, measures and margin do not change.
The cost: RQ1 and RQ2 may end without a confirmatory answer.
4. **A test outside its range enters Holm's correction as p = 1**, as D143 has it for a test that cannot be run.
Alternatives: letting the registered test support conclusions because it was registered (its error is known to be wrong
there); dropping the tests (they work where the influence is small).
Points 1 to 3 agreed by Dr. Hany on 30 December 2026, before the grid's results were opened, and point 4 the same day,
after. No human game was used.

**D184 · 2026-12-30 · Two faults in the other ways, found by the trial batch (SS1 Shared Tables Plan, subtask 3).**
**Table members: each cluster is corrected on its own.**
The trial batch showed that this way's variance was nearly always unusable. It had one factor for its whole sum, to be
unbiased for independent scores. With 29 or 45 players who share most of their games the sum's expectation is negative, so
the factor was negative too. Now each player's cluster and each game has its own factor, as the registered test's clusters
have. If someone sat in every game, their cluster has nothing left and the registered result stands in.
**Leave one person out: someone who sat in every game.** There is no estimate without them. The code divided by what
rounding left in place of 0, which gave a meaningless variance. Now the registered result stands in there too.
- **When:** after the trial's error rates for all four ways had been seen, and before the selection batch. Both faults show
  without them, from who played and how much alone.
- **Not changed:** the model way, the limit, the rule and its batches.
Alternatives: dropping a faulty way (the plan promised each a fair trial); leaving it as it was (it would only measure
the mistake).
Decided by the primary researcher. Simulated data only.

**D185 · 2026-12-31 · The model's standard error is put forward for the three main tests (SS1 Shared Tables Plan, subtask 4).**
By the rule of D183, and on the two batches it asks for:
1. **Selection:** the registered way passes only without influence. Leave-out and the model pass up to 0.5, and the model
   has more power, by 1.3 points.
2. **Validation:** the model passes up to 0.5 again. Its proven range is 0 to 0.5. The registered way's is 0.
3. **What would change:** the standard error, degrees of freedom and so p and the intervals of H1a, H2a and H2c. Their
   estimates, hypotheses, family and Holm's correction would not.
4. **What it costs:** the chance of confirming all three falls from 46% to 6%, and at least one from 83% to 38%, at the
   effects the study was planned for and with no influence. Kept as it is, a test could confirm only if the training
   games showed no influence at all, which an interval's upper end can hardly show.
Alternatives: leave-out, which passes up to 1 with about the same chances (the rule was fixed before either was run, and is
not reopened); another search for power (D183 allows no further round).
Dr. Hany decides whether the tests change (D143): he agreed the same day (D186).
Simulated data only.

**D186 · 2026-12-31 · The three main tests use the model's standard error (registration amendment A26).**
1. **What changes:** the standard error, degrees of freedom, p-values and intervals of H1a, H2a and H2c in the held-out
   cohort, RQ1's 90% equivalence interval there included. They come from the model of [confirmatory.md](confirmatory.md)
   §10, which allows for players who affect the scores of the others at their table.
2. **The two-way test of D151 stands in** when the model gives no variance above 0, as in the batches that tested it.
3. **Its proven range is 0 to 0.5** (D185). Outside it, or with fewer than 29 people, D183 applies. The code now does
   this, with the verdict "not confirmed".
4. **What does not change:** the hypotheses, measures, estimates, family, Holm's correction, H2a's checks, the analysis
   sets and the margin, whose SE150 stays the two-way one (D143).
Ground under D143: a new threat to validity, with evidence. D150 had said the procedure changes no further. That was to
stop a search for a better number, and this is a different fault.
The cost, at the effects the study was planned for and with no influence: at least one of the three is confirmed in 38%
of simulated groups and not 83%, and all three in 6% and not 46%. docs/mde.md's figures are for the two-way test, and are
worked out again for this one in T6.4.
Still to do before T6.6: a second program in R for §10, and the rosters from the corpus.
Agreed with Dr. Hany on 31 December 2026, who was told these costs, that the two-way test often stands in, and what
keeping the registered test would mean. Simulated data only; no test set has been opened.

**D187 · 2027-01-01 · Each kind of influence has its own proven range (registration amendment A27).**
D183 let a main test support a conclusion only if the largest upper end over five kinds of influence was inside one
range, 0 to 0.5. While the measurement was being built it turned out that this cannot be met: lasting pairs can hardly be
measured, and in 36 simulated groups without influence a pair coefficient of 0.5 was never ruled out. So no main test
could have confirmed anything.
1. **The rule now:** for each kind, the upper end of its 95% interval has to be inside that kind's range.
2. **The ranges:** 0 to 0.5 for the whole table, teammates, opponents and opposite signs, as D185 showed. For pairs, one
   new batch sets it ([shared-tables.md](shared-tables.md) §7): the model, 24 designs, 8,000 fresh groups in each, pairs at
   1, 1.5, 2 and 3, the same checks and the limit of 0.0588. If the model does not pass at 1, the range stays 0.5.
3. **One batch, no further round.** Nothing is chosen in it.
4. **Not changed:** the tests, D183's 29 people, and p = 1 and "not confirmed" outside the range.
Why pairs may have a wider range: what counts is whether the test works at a given size, and that is tested directly. At
1 pairs did the registered test no harm.
The limit was worked out for more checks than this batch has, which makes it lenient by about 0.001. It is kept because
it was fixed before.
D185's and D186's chances of confirming (38% and 6%) are those once this step is passed. They should have said so.
Alternatives: leaving the rule (no conclusion would ever be possible); dropping pairs from it (harder to defend than
testing them).
Agreed with Dr. Hany on 1 January 2027, before the batch was run. Simulated data only; no human score has been looked at
and no test set has been opened.

**D188 · 2027-01-01 · The proven range for lasting pairs is 0 to 3 (D187's batch).**
The model passed at 1, 1.5, 2 and 3, with a worst error of 0.038 against the limit of 0.0588 and a lowest coverage of
0.966. By D187's rule the range is the largest of these. The other four kinds stay at 0 to 0.5. The code has both
(`procedure.PROVEN`).
The registered test erred more as pairs grew, up to 0.084 at 3. D187 said that pairs did it no harm at 1, which holds
(0.060 against 0.058 without influence), and is no longer so from 1.5.
Decided by D187's rule, which Dr. Hany agreed to before the batch was run. Simulated data only.

**D189 · 2027-01-01 · One more test is tried, as an exception: confirm only if both repairs agree.**
1. **The measurement of influence failed** the mark fixed for it ([shared-tables.md](shared-tables.md) §7), so it is not
   used. Without it D187's rule lets no main test confirm anything. Where it worked it would seldom have let one.
2. **What is tried:** a hypothesis counts as confirmed only if the model of D186 and leaving one person out both reject.
   The test, its batch of 38 cases, the mark and what follows are in the SS1 Shared Tables Plan ("The proposal revised")
   and in shared-tables.md §7, written before the batch was built.
3. **If it passes,** it replaces D186's test and the conditions of D183, D187 and D188, except the 29 people, to which an
   effective number of 13 is added. That will be the next amendment. **If it fails,** no main test confirms anything and
   no other is tried.
**Why it is an exception:** D183 and D187 had ruled out a further round. The idea came from exploratory simulations. No
human score had been looked at and no test set opened.
**Review:** an external statistician supported trying it, not as first written. His points were met, but for two that are
stated as limits: both repairs share a model for their degrees of freedom, and something that moves the whole group at
once escapes them.
**What is expected:** in a trial of 260 groups in each of five mostly hard designs, at least one of the three was confirmed
in 16.5% of groups, at the effects the study was planned for. Most likely the study confirms nothing.
Alternatives: stopping here with the three tests not confirmed (sound, and put to Dr. Hany as such); the largest p over a
stated family of models (would cost more power still).
Approved by Dr. Hany on 1 January 2027, on the full specification, before the batch was built. Simulated data only.

**D190 · 2027-01-01 · The main tests confirm only if both repairs agree (registration amendment A28).**
D189's batch passed: worst error 0.0465 against the limit of 0.0588, lowest coverage 95.9% against 93%, over 24 designs, 38
cases and every set of null hypotheses. By D189, approved by Dr. Hany before the batch was built:
1. **H1a, H2a and H2c** in the held-out cohort are decided by the larger of two p-values, from the model and from leaving
   one person out. Their intervals, RQ1's 90% equivalence interval included, reach as far as the wider on each side
   ([confirmatory.md](confirmatory.md) §10).
2. **The two-way test** of D151 gives the estimates and special cases, is reported beside, and decides nothing.
3. **For a conclusion** at least 29 people have scores and their effective number is at least 13. The influence is not
   measured, and the ranges of D185 and D188 end. This replaces D183's and D187's conditions and D186's test.
4. **Not changed:** the hypotheses, measures, estimates, family, Holm's correction, H2a's checks, the analysis sets and
   the margin.
**Limits, to be stated in the paper:** it is shown to work for the kinds of influence tried and not for every kind. At the
planned effects at least one of the three is confirmed in 17% of simulated groups. An effect shared by all games of an
evening, as large as a game's own, raised the worst error to 0.088 and is not allowed for. That a closed rule was
reopened, and why.
Still to do before T6.6: a second program in R for §10, and the rosters from the corpus.
Simulated data only; no human score has been looked at and no test set has been opened.

**D191 · 2027-01-01 · The main tests confirm only if evenings matter little (registration amendment A29).**
People play on fixed evenings, and games of one evening may be alike even with different players. D190's test does not
allow for that. So one condition is added to it, and D190 itself does not change:
1. **The tolerated size.** Once the held-out group's evenings and the games on each are counted, without scores, D190's
   test is simulated with them and evening effects of growing size. The tolerated size is the largest for which it and
   every smaller size tried keep D189's marks.
2. **The condition.** For RQ1's information gain, RQ2's choice gain and H2c's difference, the upper end of the 95%
   interval of the evening's share of a score's variance, from the training games, is at most half the tolerated share.
   All three scores have to meet it. Otherwise p = 1 for all three hypotheses, no equivalence is claimed in the cohort, and
   the results are reported as not confirmed.
3. **Two batches,** each once and on fresh seeds, before the freeze: one of the interval and one of the whole procedure.
   If the second fails, no formal confirmatory claim is made and no other test is tried.
The full rule with its marks is in [shared-tables.md](shared-tables.md) §7.
**What is assumed and cannot be checked:** that the evening's share in the held-out group is at most twice that in the
training group. Two is a judgement. The paper says so.
**Why one condition and not one for each hypothesis:** an effect too large for some scores only would let both kinds of
error happen in one study, and the bound would be 0.0588 + 0.025. With one condition it is the larger of the two. The
price is that one score can block all three.
**Equivalence** keeps its own limit beside Holm's correction (D137, D143). No limit was ever set for a false confirmation
or a false equivalence together; that chance will be reported.
**Review:** an external statistician asked for more than a stated limitation, and found no flaw in the argument for the
bound under its assumptions.
Alternative: no formal confirmatory claims from the start (sound, and put to Dr. Hany as such).
Approved by Dr. Hany on 1 January 2027, before any evening was counted, any evening effect measured in people's games or
the tolerated size simulated. Simulated data only; no test set has been opened.

**D192 · 2027-01-01 · One private file says which games share an evening.**
D191's check needs to know which games were played on the same evening. The export keeps a game's month and nothing
finer, and D44 keeps clock times on the server, so the check could not have been run.
1. `fish_server.evenings` writes one line for each corpus game, straight after the frozen export: its deal seed and the
   number of its evening. Evenings are numbered in random order. There is no date, clock time, person or internal id.
2. It is used for D191's check alone: to count the evenings and the games on each, and to measure the evening's share in
   the training games.
3. It is kept on the researcher's laptop, never released, and deleted with the laptop's copy of the corpus by 30 June
   2027.
**Why it stays private:** the released corpus has the seeds too, so both files together say which released games share an
evening. What is released does not change, and nothing in the consent text or the privacy policy goes against it: both
say that the time of each action is recorded.
**What it costs:** nobody else can run this one check again from the released corpus. The paper says so.
Alternatives: releasing evening numbers with the corpus (finer than the month that D44 promises); leaving the check out
(then, by D191, nothing could be confirmed).
Approved by Dr. Hany on 1 January 2027. No amendment: the analysis does not change.
