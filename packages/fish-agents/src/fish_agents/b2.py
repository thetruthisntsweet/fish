"""B2, the exact-probability agent (T5.3, D158).

B2 plays by B1's rules (``fish_agents.b1``) with B1's guesses replaced by exact chances. Its
belief is Layer 2's (``fish_agents.layer2``): every deal that fits what it has seen and
remembers is equally likely. Where B1 weighs a card's possible holders equally, B2 counts the
deals. It is the policy H2c compares people with (D143).

- **Calling.** Exactly as B1: a set, in any window or on its turn, when it knows where all six
  cards are and all six are with its team. So a call B2 chooses is never wrong, at any memory
  setting, and there is no threshold to set.
- **Asking.** The ask likeliest to succeed, by the exact chance that the target holds the
  card. An ask certain to succeed has chance 1, so it is made if there is one, and an ask
  certain to miss is made only if every legal ask is.
- **The after-call choice and the vote.** Exactly as B1: the teammate with the most asks B2 can
  tell are certain to succeed, then the one with the most cards.
- **Forced calls** (run-out, R.6.2): the set it can assign with the greatest chance of being
  right, and that likeliest assignment. B1 assigns the cards it does not know from one example
  deal instead, which depends on how cards and seats are numbered (docs/symmetry.md).

**Its distribution over actions.** ``best_options`` gives every action tied for best, and B2
picks one of them uniformly with the generator it is given, so ``distribution`` is exact: each
best option has chance 1 / (how many there are). With one best option nothing is drawn. No
choice depends on how cards or seats are numbered, only the draw does.

FROZEN: H2c and T6.7 depend on this definition. It is named ``b2-v1``; a different B2 needs a
new name. B2 plays only in the environment, never on the website.
"""

from collections.abc import Iterable
from fractions import Fraction
from itertools import product
from typing import Final

from fish_agents.b1 import IllegalChoiceError, certain_asks, certain_calls
from fish_agents.layer2 import assignments, count
from fish_agents.memory import Memory, MemorySetting, Remembering
from fish_rules.action_index import (
    CALL_BASE,
    DECLARE_BASE,
    NOMINATE_BASE,
    PASS_INDEX,
    decode,
    encode,
    teammates,
)
from fish_rules.cards import CARDS_PER_SET, Seat, SetId, team_of, team_seats
from fish_rules.deduce.solve import Deduction
from fish_rules.events import Ask, Assign
from fish_rules.rng import SplitMix64
from fish_rules.state import Phase
from fish_rules.view import PlayerView

B2_VERSION: Final = "b2-v1"
"""Names this definition of B2."""


def _best[S: (Fraction, int, tuple[int, int])](scored: Iterable[tuple[int, S]]) -> tuple[int, ...]:
    """The action indices with the highest score, ascending."""
    options = list(scored)
    if not options:
        raise IllegalChoiceError("nothing to choose from")
    top = max(score for _, score in options)
    return tuple(sorted(index for index, score in options if score == top))


def likeliest_assignments(
    seat: Seat, set_id: SetId, deduction: Deduction
) -> tuple[Fraction, tuple[tuple[Seat, ...], ...]]:
    """The greatest chance that an assignment of ``set_id`` within ``seat``'s team is right,
    and every assignment with that chance. The chance is 0, and they are all of the team's
    assignments, if some card is certainly with the other team."""
    team = team_of(seat)
    ways = assignments(deduction.constraints, set_id)
    ours = {who: n for who, n in ways.items() if all(team_of(s) == team for s in who)}
    if not ours:
        return Fraction(0), tuple(product(team_seats(team), repeat=CARDS_PER_SET))
    top = max(ours.values())
    likeliest = tuple(sorted(who for who, n in ours.items() if n == top))
    return Fraction(top, sum(ways.values())), likeliest


def best_options(view: PlayerView, deduction: Deduction) -> tuple[int, ...]:
    """Every action, as an index in ``view.legal``, that B2 rates best, ascending. B2 takes
    each with the same chance."""
    legal = frozenset(view.legal)
    options = _options(view, deduction, legal)
    if not legal.issuperset(options):
        raise IllegalChoiceError(f"B2 chose {options} in {view.phase}, not all legal")
    return options


def _options(view: PlayerView, deduction: Deduction, legal: frozenset[int]) -> tuple[int, ...]:
    seat = view.seat
    match view.phase:
        case Phase.WINDOW:
            sets = certain_calls(seat, deduction, view.scored_by)
            return tuple(DECLARE_BASE + s for s in sets if DECLARE_BASE + s in legal) or (
                PASS_INDEX,
            )
        case Phase.TURN:
            sets = certain_calls(seat, deduction, view.scored_by)
            calls = tuple(CALL_BASE + s for s in sets if CALL_BASE + s in legal)
            if calls:
                return calls
            asks = [i for i in legal if i < CALL_BASE]
            return _best_asks(seat, asks, deduction) if asks else _forced(seat, deduction, legal)
        case Phase.RUNOUT:
            return _forced(seat, deduction, legal)
        case Phase.ASSIGN:
            if view.call is None or view.call.caller != seat:
                raise IllegalChoiceError("asked to assign a call that is not this seat's")
            _, likeliest = likeliest_assignments(seat, view.call.set_id, deduction)
            return tuple(sorted(encode(Assign(seat, who)) for who in likeliest))
        case Phase.CHOOSE | Phase.VOTE:
            mates = teammates(seat)
            return _best(
                (
                    i,
                    (
                        certain_asks(mates[i - NOMINATE_BASE], deduction, view.hand_sizes),
                        view.hand_sizes[mates[i - NOMINATE_BASE]],
                    ),
                )
                for i in legal
                if i >= NOMINATE_BASE
            )
        case _:
            raise IllegalChoiceError(f"B2 has no decision to make in {view.phase}")


def _best_asks(seat: Seat, asks: list[int], deduction: Deduction) -> tuple[int, ...]:
    """The asks likeliest to succeed. Layer 1 alone knows which are certain to, so the count
    is made only when none is."""
    decoded: list[tuple[int, Ask]] = []
    for i in asks:
        ask = decode(seat, i, Phase.TURN)
        assert isinstance(ask, Ask)
        decoded.append((i, ask))
    certain = tuple(sorted(i for i, ask in decoded if deduction.known(ask.card) == ask.target))
    if certain:
        return certain
    belief = count(deduction.constraints)
    return _best((i, belief.ways(ask.card)[ask.target]) for i, ask in decoded)


def _forced(seat: Seat, deduction: Deduction, legal: frozenset[int]) -> tuple[int, ...]:
    """A call that has to be made: the set whose likeliest assignment is likeliest right."""
    return _best(
        (i, likeliest_assignments(seat, i - CALL_BASE, deduction)[0])
        for i in legal
        if CALL_BASE <= i < DECLARE_BASE
    )


def distribution(view: PlayerView, deduction: Deduction) -> dict[int, Fraction]:
    """B2's chance of each action it may take, exactly (D143): the best options, equally."""
    options = best_options(view, deduction)
    return dict.fromkeys(options, Fraction(1, len(options)))


def decide(view: PlayerView, deduction: Deduction, rng: SplitMix64) -> int:
    """B2's action, as an index in ``view.legal``: the one best option, or a uniformly random
    one of several."""
    options = best_options(view, deduction)
    return options[0] if len(options) == 1 else options[rng.below(len(options))]


class B2:
    """The exact-probability agent, a ``fish_agents.memory.MemoryAgent``: use ``b2(setting)``.
    It holds no state of its own, so one instance can play every seat."""

    def act(self, view: PlayerView, memory: Memory, rng: SplitMix64) -> int:
        """B2's action, from what this seat sees and remembers."""
        return decide(view, memory.deduction, rng)


def b2(setting: MemorySetting) -> Remembering:
    """B2 with memory ``setting``, ready to play: an ``Agent`` and an ``Observer``, with one
    memory for each seat it plays."""
    return Remembering(B2(), setting)
