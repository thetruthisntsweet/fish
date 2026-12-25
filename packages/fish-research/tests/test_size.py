"""How big Fish is (``fish_research.size``; CC2; docs/size.md).

- **Small games, listed whole** by a second engine written here for any shape: the deals and hands;
  every position reached; every public history and information set over every deal; and, from the
  deal of one card of each set to every player, the histories in which every ask misses, whose
  number the lower bound claims exactly.
- **Fish itself**, in the real engine: at that deal every seat has 135 asks, 108 of which miss, and
  every call leaves the same shape; a game of nothing but misses runs to the ask limit; and in
  random games nobody ever has more asks than the upper bound allows.
"""

import itertools
import math
from collections.abc import Iterator
from dataclasses import replace

import pytest

from fish_research.size import (
    FISH,
    Bounds,
    Shape,
    deals,
    game_states,
    hands,
    histories,
    information_sets,
    misses,
    most_asks,
    positions,
    public_tree,
    unseen,
)
from fish_rules.cards import CARDS, HAND_SIZE, NUM_CARDS, SEATS, SETS, set_of, team_of
from fish_rules.engine import apply, legal_asks
from fish_rules.events import (
    Ask,
    Assign,
    Call,
    CloseWindow,
    OpenWindow,
    Pass,
    Vote,
)
from fish_rules.playout import random_game
from fish_rules.state import MAX_ASKS, SETS_TO_WIN, Outcome, Phase, State, new_game

type Place = tuple[int | None, ...]
"""For each card, its holder, or None once it has left play."""
type Position = tuple[Place, tuple[int | None, ...], int]
"""Who holds what, the team that scored each set (None in play), and whose turn it is."""
type Event = tuple[object, ...]

SMALL = [
    Shape(team=1, sets=2, set_size=2, to_win=2),
    Shape(team=1, sets=3, set_size=2, to_win=2),
    Shape(team=2, sets=2, set_size=2, to_win=2),
    Shape(team=2, sets=1, set_size=4, to_win=1),
    Shape(team=1, sets=2, set_size=3, to_win=2),
]


def dealt(g: Shape) -> Iterator[Place]:
    """Every deal, once."""
    cards = g.sets * g.set_size
    for place in itertools.product(range(g.seats), repeat=cards):
        if all(place.count(seat) == g.hand for seat in range(g.seats)):
            yield place


def moves(g: Shape, at: Position) -> Iterator[tuple[Event, Position | None, tuple[int, ...]]]:
    """Every public event that can come next: the event, the position after it (None if the game is
    over), and, after a call, the seats that may be given the turn."""
    place, scored, turn = at
    for card, holder in enumerate(place):
        first = card // g.set_size * g.set_size
        if holder is None or holder == turn or turn not in place[first : first + g.set_size]:
            continue
        for target in range(g.seats):
            if target // g.team == turn // g.team or target not in place:
                continue
            if hit := holder == target:
                now = ((*place[:card], turn, *place[card + 1 :]), scored, turn)
            else:
                now = (place, scored, target)
            yield ("ask", turn, target, card, hit), now, ()
    for set_id in range(g.sets):
        first = set_id * g.set_size
        holders = place[first : first + g.set_size]
        if None in holders:
            continue
        after = place[:first] + (None,) * g.set_size + place[first + g.set_size :]
        for caller in range(g.seats):
            side = caller // g.team
            mates = range(side * g.team, (side + 1) * g.team)
            for named in itertools.product(mates, repeat=g.set_size):
                won = side if named == holders else 1 - side
                new = (*scored[:set_id], won, *scored[set_id + 1 :])
                event = ("call", caller, set_id, named, holders)
                if new.count(won) >= g.to_win or None not in new:
                    yield event, None, ()
                    continue
                team = range(won * g.team, (won + 1) * g.team)
                yield event, (after, new, -1), tuple(s for s in team if s in after)


def follow(
    g: Shape, at: Position, asks: int, limit: int, only_misses: bool = False
) -> Iterator[tuple[int, tuple[Event, ...]]]:
    """Every public history from ``at`` with up to ``asks`` more asks, with how many it has. A game
    ends on its ``limit``-th ask."""
    yield 0, ()
    if limit == 0:
        return
    for event, now, may_choose in moves(g, at):
        ask = event[0] == "ask"
        if ask and (not asks or (only_misses and event[-1])):
            continue
        used = int(ask)
        if now is None:
            yield 0, (event,)
        elif ask:
            for n, rest in follow(g, now, asks - 1, limit - 1, only_misses):
                yield n + used, (event, *rest)
        else:
            yield 0, (event,)
            # A team that ran out gives the turn to nobody: the other side is run out (R.6.2),
            # which these bounds allow for as if it chose.
            for seat in may_choose or tuple(s for s in range(g.seats) if s in now[0]):
                for n, rest in follow(g, (now[0], now[1], seat), asks, limit, only_misses):
                    yield n, (event, ("choice", seat), *rest)


@pytest.mark.parametrize("g", SMALL)
def test_deals_hands_and_positions(g: Shape) -> None:
    every = list(dealt(g))
    assert deals(g) == len(every)
    first = {tuple(c for c, s in enumerate(place) if s == 0) for place in every}
    assert hands(g) == len(first)
    assert unseen(g) * len(first) == len(every)
    seen: set[Position] = {
        (place, (None,) * g.sets, turn) for place in every for turn in range(g.seats)
    }
    bounds = positions(g)
    assert bounds.low == len(seen)
    todo = list(seen)
    while todo:
        for _, now, may_choose in moves(g, todo.pop()):
            if now is None:
                continue
            for turn in (now[2],) if now[2] >= 0 else may_choose:
                new = (now[0], now[1], turn)
                if new not in seen:
                    seen.add(new)
                    todo.append(new)
    assert bounds.low < len(seen) <= bounds.high


@pytest.mark.parametrize("g", SMALL)
def test_the_most_positions_are_every_way_to_fill_one_in(g: Shape) -> None:
    """Each set with one team or the other, or still in play with its cards anywhere."""
    in_play = g.seats**g.set_size
    ways = 0
    for scored in itertools.product((None, 0, 1), repeat=g.sets):
        if None in scored and max(scored.count(0), scored.count(1)) < g.to_win:
            ways += in_play ** scored.count(None)
    assert positions(g).high == g.seats * ways


@pytest.mark.parametrize(
    ("g", "asks"), [(SMALL[0], 3), (SMALL[1], 2), (SMALL[2], 1), (SMALL[4], 2)]
)
def test_every_history_and_information_set_of_a_small_game(g: Shape, asks: int) -> None:
    """Over every deal and first turn player, told apart only by what is public, and for the
    information sets by one seat's own hand too."""
    public: list[set[object]] = [set() for _ in range(asks + 1)]
    private: list[set[object]] = [set() for _ in range(asks + 1)]
    whole: set[object] = set()
    states = 0
    for place in dealt(g):
        own = [tuple(c for c, s in enumerate(place) if s == seat) for seat in range(g.seats)]
        for turn in range(g.seats):
            for n, events in follow(g, (place, (None,) * g.sets, turn), asks, asks + 1):
                public[n].add((turn, events))
                private[n].update((seat, own[seat], turn, events) for seat in range(g.seats))
            seen = {events for _, events in follow(g, (place, (None,) * g.sets, turn), asks, asks)}
            whole.update((turn, events) for events in seen)
            states += len(seen)
    for n in range(asks + 1):
        assert histories(n, g).low <= len(public[n]) <= histories(n, g).high
        assert information_sets(n, g).low <= len(private[n]) <= information_sets(n, g).high
    assert public_tree(asks, g).low <= len(whole) <= public_tree(asks, g).high
    assert game_states(asks, g).low <= states <= game_states(asks, g).high


@pytest.mark.parametrize(
    ("g", "asks"), [(Shape(2, 1, 4, 1), 3), (Shape(2, 2, 4, 2), 1), (Shape(2, 2, 4, 1), 2)]
)
def test_the_lower_bound_is_every_history_of_misses_from_one_deal(g: Shape, asks: int) -> None:
    even = tuple(card % g.set_size for card in range(g.sets * g.set_size))
    found = [0] * (asks + 1)
    for n, _ in follow(g, (even, (None,) * g.sets, 0), asks, asks + 1, only_misses=True):
        found[n] += 1
    assert [g.seats * x for x in found] == [histories(n, g).low for n in range(asks + 1)]
    capped = sum(1 for _ in follow(g, (even, (None,) * g.sets, 0), asks, asks, only_misses=True))
    assert g.seats * capped == public_tree(asks, g).low
    evens = sum(
        all(
            len(set(place[i : i + g.set_size])) == g.seats for i in range(0, len(place), g.set_size)
        )
        for place in dealt(g)
    )
    assert g.seats * evens * capped == game_states(asks, g).low


@pytest.mark.parametrize("g", SMALL)
def test_one_deal_leads_to_no_more_than_the_upper_bound(g: Shape) -> None:
    for place in itertools.islice(dealt(g), 0, None, 7):
        found = [0, 0]
        for n, _ in follow(g, (place, (None,) * g.sets, 0), 1, 2):
            found[n] += 1
        for n in (0, 1):
            assert found[n] * g.seats * deals(g) <= histories(n, g).high


def test_a_shape_that_cannot_be() -> None:
    with pytest.raises(ValueError, match="at least 1"):
        Shape(3, 0, 6, 5)
    with pytest.raises(ValueError, match="deal out"):
        Shape(3, 1, 4, 1)


# ---------------------------------------------------------------- Fish itself


def test_fish() -> None:
    assert (FISH.seats, FISH.sets, FISH.sets * FISH.set_size) == (len(SEATS), len(SETS), NUM_CARDS)
    assert FISH.hand == HAND_SIZE
    assert FISH.to_win == SETS_TO_WIN
    assert deals() == math.factorial(54) // math.factorial(9) ** 6
    assert hands() == math.comb(54, 9) == 5_317_936_260
    assert unseen() == math.factorial(45) // math.factorial(9) ** 5
    assert (most_asks(FISH, 9), misses(FISH, 9)) == (135, 108)
    # An ask multiplies a long game's histories by 108 to 135.
    a, b = histories(400), histories(401)
    assert b.low // a.low == 108
    assert b.high // a.high == 135


def even_deal() -> State:
    state = new_game(3)
    return replace(state, hands=tuple(tuple(c for c in CARDS if c % 6 == s) for s in SEATS))


def quiet(state: State) -> State:
    """The state once a window has opened and closed with nobody declaring."""
    state, _ = apply(state, OpenWindow())
    for seat in SEATS:
        state, _ = apply(state, Pass(seat))
    return apply(state, CloseWindow())[0]


def test_every_player_with_one_card_of_each_set() -> None:
    """135 asks and 108 misses with nine sets in play; and after each call, all of them wrong, every
    player still has one card of each set left, 15 asks and 12 misses for each."""
    state = even_deal()
    in_play = 9
    while True:
        sizes = tuple(len(hand) for hand in state.hands)
        assert sizes == (in_play,) * 6
        for seat in SEATS:
            asks = legal_asks(seat, state.hands[seat], sizes)
            assert len(asks) == most_asks(FISH, in_play)
            missed = [ask for ask in asks if ask.card not in state.hands[ask.target]]
            assert len(missed) == misses(FISH, in_play)
        state = quiet(state)
        caller = state.current
        assert caller is not None
        set_id = set_of(state.hands[caller][0])
        state, _ = apply(state, Call(caller, set_id))
        team = tuple(s for s in SEATS if team_of(s) == team_of(caller))
        state, _ = apply(state, Assign(caller, team * 2))
        if state.outcome is not None:
            break
        assert state.phase is Phase.VOTE
        others = [s for s in SEATS if s not in team]
        for seat in others:  # the other side takes the turn, so the calls alternate
            state, _ = apply(state, Vote(seat, others[0]))
        in_play -= 1
    assert state.outcome is Outcome.FINISHED
    assert in_play == 1  # nine calls: four to one side, five to the other


def test_misses_can_go_on_to_the_ask_limit() -> None:
    state = even_deal()
    dealt_hands = state.hands
    for n in range(MAX_ASKS):
        assert state.outcome is None
        state = quiet(state)
        seat = state.current
        assert seat is not None
        asks = legal_asks(seat, state.hands[seat], (9,) * 6)
        missed = [ask for ask in asks if ask.card not in state.hands[ask.target]]
        state, _ = apply(state, missed[n % 108])
        assert state.hands == dealt_hands
    assert state.outcome is Outcome.UNFINISHED


@pytest.mark.parametrize("seed", range(4))
def test_nobody_has_more_asks_than_the_upper_bound(seed: int) -> None:
    state = new_game(seed)
    for action in random_game(seed, seed):
        if isinstance(action, Ask):
            sizes = tuple(len(hand) for hand in state.hands)
            in_play = sum(team is None for team in state.scored_by)
            asks = legal_asks(action.seat, state.hands[action.seat], sizes)
            assert len(asks) <= most_asks(FISH, in_play)
        state, _ = apply(state, action)


# ---------------------------------------------------------------- the figures in docs/size.md


def auctions() -> int:
    """Every bridge auction, by the bid on the table, how often doubled, and the passes since."""
    states = {(0, 0, 0): 1}  # no bid yet, so four passes end it
    ended = 0
    while states:
        after: dict[tuple[int, int, int], int] = {}
        for (bid, doubled, passes), ways in states.items():
            for new in range(bid + 1, 36):
                after[new, 0, 0] = after.get((new, 0, 0), 0) + ways
            if passes == (2 if bid else 3):
                ended += ways
            else:
                after[bid, doubled, passes + 1] = after.get((bid, doubled, passes + 1), 0) + ways
            # The side that did not bid doubles, and the side that was doubled redoubles: the next
            # player or the one two after.
            if bid and doubled < 2 and passes in (0, 2):
                after[bid, doubled + 1, 0] = after.get((bid, doubled + 1, 0), 0) + ways
        states = after
    return ended


def digits(b: Bounds) -> tuple[int, int]:
    """The powers of ten either side: the low one rounded down and the high one up."""
    return math.floor(math.log10(b.low)), math.ceil(math.log10(b.high))


def test_the_figures_in_the_table() -> None:
    assert auctions() == (4 * 22**35 - 1) // 3
    assert (digits(public_tree()), digits(game_states())) == ((2076, 2213), (2102, 2213))
    assert [digits(histories(n)) for n in (38, 104, 128)] == [(122, 166), (256, 307), (305, 358)]
    seen = [digits(information_sets(n)) for n in (38, 104, 128)]
    assert seen == [(130, 167), (264, 307), (313, 359)]
    tree = public_tree()
    per_seat = 6 * 6**9
    assert digits(Bounds(per_seat * tree.low, 6 * tree.high)) == (2084, 2214)
