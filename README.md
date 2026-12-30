# Fish

A benchmark for signalling under adversarial observation, built on the card game Fish.

Fish (also known as Literature) is a six-player team card game of hidden information. Each
player sees only their own hand; on your turn you ask an opponent for a card, and to score a
set you must say exactly which teammate holds each of its six cards. Every ask therefore tells
the table something, about what you hold and what you are after, to teammates and opponents
alike. This project measures how much: how much the way people play reveals about hidden
cards beyond what the rules alone allow, how much players leak about their own hands, and
whether any of it is deliberate signalling.

**Version 0.2.0** on PyPI: the rules engine, a multi-agent environment, a random baseline,
exact deduction of where every card can be, and agent memory. Since then, on main and in the
next release: Canonical Ruleset v1.2, B1 (play on exact deduction), B2 (play on exact
probabilities, counting every deal that fits), and the website bots' timing
([changelog](CHANGELOG.md)). See [what's next](#whats-next).

## Install

```bash
pip install "fish-agents[env]"    # the environment, the agents and the rules engine
```

Python 3.14 or later. `pip install fish-env` installs the environment and the rules alone,
and `pip install fish-rules` only the rules engine, which has no dependencies.

## Quick start

The environment is a [PettingZoo](https://pettingzoo.farama.org) AEC environment with six
agents, `seat_0` to `seat_5`. Each agent observes only what its seat may know (its own hand,
the public state and the most recent event), with a mask of its legal actions. This plays one
game with random legal moves, then replays it from its record:

```python
import numpy as np

from fish_env import env
from fish_rules.record import replay_record

game = env()
game.reset(seed=42)
rng = np.random.default_rng(0)
for agent in game.agent_iter():
    observation, reward, terminated, truncated, info = game.last()
    if terminated or truncated:
        action = None
    else:
        action = int(rng.choice(np.flatnonzero(observation["action_mask"])))
    game.step(action)

record = game.unwrapped.record()
print("winner: team", record["winner"])
replay_record(record)  # the same game again, from the seed and the actions alone
```

More in [`examples/`](examples/README.md): writing your own agent and playing it against the
baseline, inspecting a recorded game, and the shape of a training loop.

## What's in it

| Package | What it is |
|---|---|
| [fish-rules](https://pypi.org/project/fish-rules/) | The rules engine: [Canonical Ruleset v1.2](docs/rules.md), immutable states, seeded and exactly replayable games, the projection that decides what each seat sees, and [Layer 1](docs/deduction.md), which works out exactly where each card can be from what a seat has seen. Standard library only. |
| [fish-env](https://pypi.org/project/fish-env/) | The PettingZoo environment: 648-bit observations, masks over 913 actions, declaration windows after every event, and a [memory wrapper](docs/memory.md) for training. Passes PettingZoo's API and seed tests. |
| [fish-agents](https://pypi.org/project/fish-agents/) | The agent interface (`act(view, rng) -> int`), B0 (random legal play), [agent memory](docs/memory.md) (full, last-k or none), and `play_game` for six agents. On main, for the next release: B1, which plays on exact deduction, B2, which plays on exact probabilities, and the website bots' delay tables ([agents](docs/agents.md)). |

Every game is its seed plus its actions, and every encoding a game depends on (the random
numbers, the deal, actions, states, views, observations) is frozen under a name and pinned by
test vectors, so a recorded game replays the same way on any machine, in any later release
([determinism](docs/determinism.md)).

Two more packages live in the repository and are not published: `fish-server`, the study's
website (the game server, sign-in, the consent screen and the corpus export;
[server](docs/server.md), [client](docs/client.md), [corpus](docs/corpus.md)), and
`fish-research`, the analysis ([its configuration](docs/analysis-config.md), and the documents
under [Documentation](#documentation)).

## The game in brief

Six players, two teams of three. The 54 cards (a standard deck and two jokers) form nine sets
of six: the low and high half of each suit, and the four 8s with the jokers. On your turn you
ask an opponent for a card of a set you already hold part of; if they have it, it is yours and
you go again, and if not, the turn passes to them. At any time a player may call a set by
assigning each of its six cards to a teammate: a correct call scores the set for their team,
a wrong one gives it to the other team. The first team to five sets wins. The full rules are
in [docs/rules.md](docs/rules.md).

## What's next

People are playing on the study's website, and games started from 13 December 2026 to
14 February 2027 make up the corpus, to be released anonymised under CC BY 4.0 with a
datasheet ([corpus](docs/corpus.md), [datasheet plan](docs/datasheet-plan.md)). Planned, in
order: B3, a learned belief model, to set beside B2, which counts every deal consistent with
what a seat has seen ([B2](docs/b2.md)), then the research questions answered on the frozen
corpus. Changes are listed in the [changelog](CHANGELOG.md).

## Documentation

- [The registration](docs/registration.md): the analysis plan on OSF ([osf.io/xldfr](https://osf.io/xldfr)), and how a change
  to it is recorded
- [Rules](docs/rules.md): Canonical Ruleset v1.2, the rules the engine implements
- [Environment](docs/environment.md): the multi-agent interface, its actions, rewards and seeding
- [Agents](docs/agents.md): the agent interface, B0, B1 and B2, the website bots' waits, and the
  checks that run their games
- [Deduction](docs/deduction.md): Layer 1, where each card can be, how it works and why it
  is exact
- [Memory](docs/memory.md): what agents remember, for agents and for training, and what k
  counts
- [Symmetry](docs/symmetry.md): the relabellings of cards and seats the rules cannot tell
  apart, how exactly each holds, where B1 is not symmetric, and how many deals are truly
  different, [with GAP](languages/gap/README.md)
- [Baselines](docs/baselines.md): what the rules alone predict about hands, in exact
  fractions, and the null for which sets a random asker names
- [L1](docs/l1.md): Layer 1 scaled to the hand sizes, why it is the maximum-entropy belief,
  why the scaling stops, and what the hand sizes are worth against the floor,
  with the scaling again in [one line of APL](languages/apl/README.md)
- [DY1](docs/dy1.md): why six B1s need memory to finish, the two ways games stall, and the
  proof that a locked game with no memory never ends, with the lock as a chain
  [in PRISM](languages/prism/README.md)
- [Framing](docs/framing.md): which game Fish is, what RQ3's cross-play gap measures, and
  what a gain in bits per card can buy
- [CC1](docs/cc1.md): why counting the deals exactly is feasible, with the state bounds proved
  by search
- [A4](docs/ring.md): the count of the deals as one coefficient of a polynomial, and Layer 1 checked
  without its solver
- [Where each card can be, as rules](docs/rules-page.md): Layer 1 said again in a page of Clingo, and compared at
  12,000 positions; its method is proved [in Dafny](languages/dafny/README.md)
- [Why a miss was certain](docs/reasons.md): the fewest past events that show an ask cannot hit, found
  [with Z3](languages/smt/README.md)
- [Size](docs/size.md): how big Fish is beside poker, bridge and Hanabi, and why solving it needs a
  miniature
- [Leakage](docs/leakage.md): what RQ2's leakage score measures, proved, and what it cannot show
- [B2](docs/b2.md): the exact-probability agent, what its count costs, how it plays, and what
  hand sizes and whole deals are each worth
- [What B3 sees](docs/features.md): every input the learned model may use, and why nothing
  hidden or later can reach it
- [Common knowledge](docs/common.md): when everyone knows more than the table has shown, and the smallest
  games in which it happens, [found with Alloy](languages/alloy/README.md), and the fewest asks,
  [with a planner](languages/pddl/README.md); its theorem is proved [in Lean](languages/lean/README.md)
- [Game length](docs/length.md): how long a game takes, predicted from the pilot's waits, and what a
  shorter timer would change
- [The confirmatory procedure](docs/confirmatory.md): every formula and special case of the main tests, and
  their check [in R](docs/r-check.md)
- [Miniature Fish](docs/miniature.md): the same rules with fewer cards, small enough to solve, and
  what each one is worth, in exact fractions [with Julia](languages/julia/README.md), the two largest
  [with Rust](languages/rust/README.md)
- [Reasoning strangers](docs/strangers.md): whether two players who only think about each other can send a
  message with their asks, [in WebPPL](languages/webppl/README.md)
- [Two drawings](languages/tikz/README.md): the ring of common knowledge and the message in the small game, made from
  the data
- [Response time](docs/timing.md): which waits are public, and what timing can and cannot show
- [Whole sets](docs/wholeset.md): the chance a model gives to all six cards of a set, and how
  calls are scored
- [Beliefs that fit together](docs/coherence.md): how far a model's card chances agree with the
  hand sizes and each other
- [The placebo](docs/placebo.md): what random play gives away, H1c's pass mark, and the
  random-asking reference,
  also told as a story [in ProbLog](languages/problog/README.md)
- [Analysis configuration](docs/analysis-config.md): how B3's models are chosen, trained and
  scored, fixed before any test set is opened
- [Information budget](docs/budget.md): how many bits of the deal are left after every event, and
  what uses them up
- [Website and bot games](docs/platforms.md): how games on the website differ from games between
  bots, and which results that can reach
- [Which games and people](docs/selection.md): every step at which a game or a person leaves the
  analysis, what counts it, and how far results could move because of it
- [Examples](examples/README.md): four short scripts that run after `pip install`
- [Determinism](docs/determinism.md): the random-number scheme behind every recorded game,
  and the frozen encodings of actions, records, views and observations
- [Testing](docs/testing.md): what the tests check, where they run, and what to do when one
  fails
- [Server](docs/server.md): the website's game server: signing in, matchmaking, the
  website's rules, the messages, and what is written as a game is played
- [Every order of events](docs/server-model.md): a model of one table and its server in TLA+, tried in full,
  with the real server's games checked against it
- [The rules, as a second reader wrote them](docs/second-reader.md): a program in Haskell, written from the ruleset
  alone, that plays the same games as the engine, and where its writer had to guess
- [A crowd with bad connections](docs/crowd.md): hundreds of made-up players who vanish and come back, on the real
  server, and what happens when it is killed or loses its database
- [Leak audit](docs/leaks.md): everything the server sends a player, what it comes from, and
  why that player may know it, including when each message is sent
- [Client](docs/client.md): the website players use: the lobby, the table, taking actions,
  and the game connection
- [Synthetic set](docs/synthetic.md): the bot-only games B3 is pretrained on, their record and
  files
- [Corpus](docs/corpus.md): what every website game records, who is in the corpus, and what
  is released
- [Datasheet plan](docs/datasheet-plan.md): how each question of the corpus datasheet will
  be answered, and when
- [The corpus in SQL](docs/corpus-sql.md): the released file as four tables, for readers without Fish, and the
  datasheet's counts made twice ([DuckDB](languages/sql/README.md))
- [Numbers from their files](docs/numbers.md): how a text gets each number from the results it was saved in, and stops
  if one is missing ([Lua, in Pandoc](languages/lua/README.md))
- [Minimum detectable effects](docs/mde.md): the smallest effect each primary metric can show,
  from the pilot, recorded before the study opened
- [SS1](docs/ss1.md): whether a game is the right unit to resample when people play many
  games, and what the paper reports because of it ([full results](docs/ss1-summary.md))
- [SS1's extension](docs/ss1x.md): the whole confirmatory procedure tested on simulated
  corpora, and the one it settled on
- [Shared tables](docs/shared-tables.md): what happens to the main tests when a player's habits show in
  other people's scores, found by an [external review](reviews/2026-12-29-statistics/README.md)
- [Decision log](docs/decisions.md): what was chosen, and why
- [Setup](docs/setup.md): working on the code: a working copy, everyday commands,
  troubleshooting
- [Recruitment](docs/recruitment.md): who is invited and when, the game nights, and every
  message word for word
- [Site addresses](docs/runbooks/domains.md): giving each site an address of its own
- [Email](docs/runbooks/email.md): sending invitations and game-night emails, the weekly
  routine, and what to delete when the study ends
- [Restore drill](docs/runbooks/restore-drill.md): rehearsing a database restore on staging
- [Backups](docs/runbooks/backups.md): what is backed up where, and the weekly corpus copy
- [Requests](docs/runbooks/requests.md): answering requests about personal data, and deleting the email list on 31 March 2027
- [Monitoring](docs/runbooks/monitoring.md): the uptime checks, and what to do when one fails
- [Pilot](docs/runbooks/pilot.md): the three pilot nights, 1 – 5 December, and what follows from them
- [Rehearsal](docs/runbooks/rehearsal.md): the pilot run once on staging with test players, by 22 November
- [Launch](docs/runbooks/launch.md): creating the study's site, launch week, and every deploy and rollback after
- [Collection](docs/runbooks/collection.md): what to check each Monday and game night, 13 December to 14 February, and when to act
- [Releasing](docs/runbooks/release.md): publishing a new version

## Citing and licence

To cite the benchmark, use [CITATION.cff](CITATION.cff) (GitHub shows it as "Cite this
repository"). The code is licensed under [Apache-2.0](LICENSE); the corpus, when released,
under CC BY 4.0.
