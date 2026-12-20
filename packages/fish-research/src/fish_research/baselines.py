"""What the rules alone predict about hands (C3; docs/baselines.md).

Every number here is a probability under a stated model, computed exactly with whole numbers
and ``Fraction``; nothing is simulated or rounded.

- **The deal is uniform** (R.1.4): every split of the cards into hands of equal size is equally
  likely. A deal-time quantity conditions on nothing, or on the observer's own hand (R.2.1).
- **Mid-game, only the hand sizes** (R.2.2): every placement of the unseen cards that fits the
  public hand sizes is equally likely. That ignores the history, so it is the floor Layer 1 and
  B2 improve on, not what they say.
- **No strategy**: where a choice is involved (which ask, which target) it is uniform among the
  legal ones (R.3.2), as B0 makes it.

Every function takes the deck's ``Shape`` (sets, cards per set, seats per team, hand size), with
Fish's 9, 6, 3 and 9 as the default, so the tests can check each formula by brute force on decks
small enough to enumerate.
"""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction
from math import comb, prod

TEAMS = 2


def choose(n: int, k: int) -> int:
    """C(n, k), and 0 when k is out of range: there is no way to pick a negative number of
    cards, or more than there are."""
    return comb(n, k) if 0 <= k <= n else 0


@dataclass(frozen=True, slots=True)
class Shape:
    """A deck of ``sets`` sets of ``per_set`` cards, dealt ``hand`` cards to each of
    ``2 * seats_per_team`` seats."""

    sets: int = 9
    per_set: int = 6
    seats_per_team: int = 3
    hand: int = 9

    def __post_init__(self) -> None:
        if min(self.sets, self.per_set, self.seats_per_team, self.hand) < 1:
            raise ValueError(f"every part of a deck's shape must be positive: {self}")
        if self.cards != self.seats * self.hand:
            raise ValueError(
                f"{self.sets} sets of {self.per_set} is {self.cards} cards, which does not deal "
                f"{self.hand} to each of {self.seats} seats"
            )

    @property
    def cards(self) -> int:
        return self.sets * self.per_set

    @property
    def seats(self) -> int:
        return TEAMS * self.seats_per_team

    @property
    def team_cards(self) -> int:
        """The cards a team is dealt between its seats."""
        return self.seats_per_team * self.hand


FISH = Shape()
"""Fish: 54 cards in nine sets of six, nine to each of six seats (R.1.1 to R.1.3)."""


# ---------------------------------------------------------------- the deal


def hand_holds(k: int, shape: Shape = FISH) -> Fraction:
    """The chance a dealt hand holds exactly ``k`` cards of a given set (hypergeometric)."""
    rest = shape.cards - shape.per_set
    return Fraction(
        choose(shape.per_set, k) * choose(rest, shape.hand - k), choose(shape.cards, shape.hand)
    )


def hand_distribution(shape: Shape = FISH) -> tuple[Fraction, ...]:
    """``hand_holds(k)`` for k = 0 to the cards in a set."""
    return tuple(hand_holds(k, shape) for k in range(shape.per_set + 1))


def hand_holds_a_whole_set(shape: Shape = FISH) -> Fraction:
    """The chance a dealt hand holds every card of at least one set, by inclusion-exclusion
    over the sets it might hold whole."""
    total = 0
    for j in range(1, min(shape.sets, shape.hand // shape.per_set) + 1):
        ways = choose(shape.sets, j) * choose(
            shape.cards - j * shape.per_set, shape.hand - j * shape.per_set
        )
        total += (-1) ** (j + 1) * ways
    return Fraction(total, choose(shape.cards, shape.hand))


def team_dealt_set(shape: Shape = FISH) -> Fraction:
    """The chance a given team is dealt every card of a given set between its seats."""
    rest = shape.cards - shape.per_set
    return Fraction(
        choose(rest, shape.team_cards - shape.per_set), choose(shape.cards, shape.team_cards)
    )


def expected_whole_sets(shape: Shape = FISH) -> Fraction:
    """The expected number of sets dealt whole to one team or the other."""
    return TEAMS * shape.sets * team_dealt_set(shape)


def some_team_dealt_a_whole_set(shape: Shape = FISH) -> Fraction:
    """The chance at least one set is dealt whole to one team, by inclusion-exclusion: choose
    ``a`` sets dealt whole to team 0 and ``b`` others dealt whole to team 1 (none of their cards
    in team 0), and count team 0's hands that contain the first and avoid the second."""
    n, m, t = shape.sets, shape.per_set, shape.team_cards
    none = 0
    for a in range(n + 1):
        for b in range(n - a + 1):
            free = shape.cards - m * (a + b)
            need = t - m * a
            if need < 0 or need > free:
                continue
            none += (-1) ** (a + b) * choose(n, a) * choose(n - a, b) * choose(free, need)
    return 1 - Fraction(none, choose(shape.cards, t))


# ---------------------------------------------------------------- asks


def ask_success(target_hand: int, unseen: int) -> Fraction:
    """The chance an ask for a card the asker lacks succeeds, given only the target's hand size
    and the number of cards the asker cannot see (54, less its own hand, less the scored sets'
    cards): every placement of the unseen cards that fits the hand sizes equally likely."""
    if not 0 <= target_hand <= unseen or unseen == 0:
        raise ValueError(f"a target holding {target_hand} of {unseen} unseen cards is impossible")
    return Fraction(target_hand, unseen)


def first_ask_success(shape: Shape = FISH) -> Fraction:
    """The chance the game's first ask succeeds, whatever the asker holds and whichever legal
    target it names: 9/45 = 1/5 in Fish."""
    return ask_success(shape.hand, shape.cards - shape.hand)


def first_ask_card_with_opponents(shape: Shape = FISH) -> Fraction:
    """The chance, at the first ask, that the named card is with some opponent rather than a
    teammate: 27/45 = 3/5 in Fish."""
    return Fraction(shape.seats_per_team * shape.hand, shape.cards - shape.hand)


def ask_null(held: Sequence[int], shape: Shape = FISH) -> tuple[Fraction, ...]:
    """The chance a uniformly random legal ask names each set, for a hand holding ``held[s]``
    cards of set s (R.3.2). There are per_set - h asks for a set held h > 0 times per opponent
    with cards, so the opponents cancel and the chance is proportional to per_set - h: a
    random asker leans toward the sets it holds fewer of. Zero for sets not held, and for sets
    held whole (no card left to ask for)."""
    if len(held) != shape.sets or any(not 0 <= h <= shape.per_set for h in held):
        raise ValueError(
            f"a hand's holdings must give 0 to {shape.per_set} for each of {shape.sets} sets"
        )
    weights = [shape.per_set - h if h > 0 else 0 for h in held]
    total = sum(weights)
    if total == 0:
        raise ValueError("a hand with no card it may ask for has no legal ask")
    return tuple(Fraction(w, total) for w in weights)


class Asker(StrEnum):
    """How an asker picks the set it names."""

    UNIFORM_ASKS = "uniform-asks"
    """Uniformly among its legal asks, as B0 does."""
    UNIFORM_HELD_SETS = "uniform-held-sets"
    """Uniformly among the sets it holds a card of and can ask for."""
    HAND_COUNT = "hand-count"
    """In proportion to how many cards of the set it holds: RQ2's hand-count policy."""


def set_weights(held: Sequence[int], asker: Asker, shape: Shape = FISH) -> tuple[Fraction, ...]:
    """The chance each set is named, for a hand holding ``held[s]`` of set s. Only sets the hand
    holds part of can be named: a set held whole has no card left to ask for."""
    if asker is Asker.UNIFORM_ASKS:
        return ask_null(held, shape)
    askable = [0 < h < shape.per_set for h in held]
    raw = [
        (1 if asker is Asker.UNIFORM_HELD_SETS else h) if ok else 0
        for h, ok in zip(held, askable, strict=True)
    ]
    total = sum(raw)
    if total == 0:
        raise ValueError("a hand with no card it may ask for has no legal ask")
    return tuple(Fraction(w, total) for w in raw)


def compositions(shape: Shape = FISH) -> Iterator[tuple[tuple[int, ...], Fraction]]:
    """Every way a dealt hand can split across the sets, with its chance: the multivariate
    hypergeometric weight, the product of C(per_set, h_s) over the sets, over C(cards, hand)."""
    total = choose(shape.cards, shape.hand)

    def split(left: int, sets: int) -> Iterator[tuple[int, ...]]:
        if sets == 1:
            if left <= shape.per_set:
                yield (left,)
            return
        for h in range(min(shape.per_set, left) + 1):
            for rest in split(left - h, sets - 1):
                yield (h, *rest)

    for held in split(shape.hand, shape.sets):
        yield held, Fraction(prod(choose(shape.per_set, h) for h in held), total)


def named_set_distribution(asker: Asker, shape: Shape = FISH) -> tuple[Fraction, ...]:
    """At the first ask, averaged over deals: the chance the named set is one the asker holds
    h cards of, for h = 0 to per_set. Hands that cannot ask (every set held whole or not at all)
    are left out and the rest renormalised; Fish has none."""
    out = [Fraction(0)] * (shape.per_set + 1)
    able = Fraction(0)
    for held, chance in compositions(shape):
        if not any(0 < h < shape.per_set for h in held):
            continue
        able += chance
        for h, w in zip(held, set_weights(held, asker, shape), strict=True):
            out[h] += chance * w
    return tuple(x / able for x in out)


def named_set_holding(asker: Asker, shape: Shape = FISH) -> Fraction:
    """The expected number of cards the asker holds of the set it names at the first ask:
    1.402 for a uniform asker, 1.495 for a uniform choice of held set, 93/53 for the
    hand-count policy, in Fish (docs/baselines.md §3)."""
    return sum((h * p for h, p in enumerate(named_set_distribution(asker, shape))), Fraction(0))
