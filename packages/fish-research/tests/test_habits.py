"""Players with lasting habits in whole games (fish_research.habits)."""

from dataclasses import fields, replace

import numpy as np
import pytest

from fish_agents.layer2 import Deals, hands_now
from fish_agents.memory import FULL
from fish_research import asking as ak
from fish_research import habits as hb
from fish_research.leakage import actions_of
from fish_research.synthetic import Player, play
from fish_rules.codec import action_from_data
from fish_rules.deduce.history import constraints
from fish_rules.engine import apply
from fish_rules.events import Ask, AskEvent, CallEvent, ChoiceEvent, Event
from fish_rules.rng import SplitMix64
from fish_rules.state import State, new_game
from fish_rules.view import latest_event, project

SEED = 2_800_000


def crowd(name: str) -> hb.Crowd:
    return next(c for c in hb.CROWDS if c.name == name)


STRONG = "own sets x10, all at once"


@pytest.fixture(scope="module")
def game() -> hb.Played:
    return hb.play(crowd(STRONG), SEED)


def test_the_kinds_of_table() -> None:
    assert len({c.name for c in hb.CROWDS}) == len(hb.CROWDS) == 23
    for one in hb.CROWDS:
        weights, chance = one.kinds()
        assert chance.sum() == pytest.approx(1)
        assert len({w.tobytes() for w in weights}) == len(weights)
    assert len(crowd(STRONG).kinds()[0]) == 84
    assert len(crowd("own sets by opponent x3, opponent first").kinds()[0]) == 1680
    assert len(crowd("own any x3, mixed orders").kinds()[0]) == 84 + 1680 + 3


def test_players_differ_and_come_back_from_the_seed() -> None:
    drawn = [crowd(STRONG).draw(np.random.default_rng(s)) for s in (1, 1, 2)]
    weights = [np.array([p.weight for p in people]) for people in drawn]
    assert np.array_equal(weights[0], weights[1])
    assert not np.array_equal(weights[0], weights[2])
    assert len({w.tobytes() for w in weights[0]}) > 1
    assert ((weights[0] == 10).sum(axis=(1, 2)) == 9).all()  # three sets, whoever is asked


def test_a_game_s_asks_are_legal_and_follow_the_favourites(game: hb.Played) -> None:
    asks = np.arange(len(game.made))
    assert game.at.open_to.reshape(len(asks), -1)[asks, game.made].all()
    people = crowd(STRONG).draw(np.random.default_rng(SEED))
    _, s, _ = np.unravel_index(game.made, ak.SHAPE)
    could = game.at.open_to.any(axis=(1, 3))
    mine = np.array([people[k].weight[0] == 10 for k in game.record.seat])
    both = (could & mine).any(axis=1) & (could & ~mine).any(axis=1)
    assert mine[both, s[both]].mean() > 0.75


def test_the_record_counts_the_player_s_own_earlier_asks(game: hb.Played) -> None:
    r = game.record
    o, s, _ = np.unravel_index(game.made, ak.SHAPE)
    for i in (0, 10, 60, len(game.made) - 1):
        before = [j for j in range(i) if r.seat[j] == r.seat[i]]
        want = np.zeros((3, 9))
        np.add.at(want, (o[before], s[before]), 1)
        assert np.array_equal(r.asked[i], want)
        assert r.number[i] == len(before)
        for even in (r.even, r.even_public):
            assert even[i].sum() == pytest.approx(len(before))


def middle(asks: int) -> tuple[State, Event | None, list[Event]]:
    """A game of six B1s after ``asks`` asks."""
    state, last = new_game(SEED), None
    events: list[Event] = []
    for data in actions_of(play((Player("b1-v1", FULL),) * 6, SEED)):
        action = action_from_data(data)
        if isinstance(action, Ask) and sum(isinstance(e, AskEvent) for e in events) == asks:
            break
        state, records = apply(state, action)
        last = latest_event(records, last)
        events += [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]
    return state, last, events


def test_the_public_record_does_not_change_with_the_hands() -> None:
    """What the hand-blind model sees of the record, when the hands are dealt again among the deals
    that fit what everybody has seen."""
    state, last, events = middle(60)
    c = constraints(project(state, 0, last), events, use_hand=False)
    other = replace(state, hands=hands_now(c, Deals(c).draw(SplitMix64(1))))
    assert other.hands != state.hands
    seat = state.current
    assert seat is not None
    opens = [np.ones(3) / 3] * sum(isinstance(e, AskEvent) and e.asker == seat for e in events)
    one, two = (hb.even_public(s, seat, last, events, opens) for s in (state, other))
    assert one.sum() == pytest.approx(len(opens))
    assert np.array_equal(one, two)


def test_the_blind_model_s_view_has_no_own_features(game: hb.Played) -> None:
    for record in (False, True):
        blind, sees = (hb.seen(game, hand=h, record=record) for h in (False, True))
        assert blind.reach is None
        for name in ("of_set", "chance", "opponent", "of_pair"):
            a, b = getattr(blind, name), getattr(sees, name)
            if a is not None:
                assert a.shape[-1] <= b.shape[-1]
    # the last of a set's and a pair's features are the ones that need the player's own hand
    blind, sees = (hb.seen(game, hand=h, record=True) for h in (False, True))
    assert blind.of_pair is not None
    assert sees.of_pair is not None
    assert np.array_equal(blind.of_pair, sees.of_pair[..., :2])
    assert not np.array_equal(sees.of_pair[..., 1], sees.of_pair[..., 2])


@pytest.mark.parametrize("order", ak.ORDERS)
def test_quick_chances_are_in_order_s(order: ak.Order) -> None:
    r = np.random.default_rng(0)
    weights = np.exp(r.normal(size=(4, 3, 9)))
    for there in ([True, True, True], [True, False, True]):
        number = r.integers(0, 6, 9)
        number[4] = 2
        open_to = np.zeros((4, *ak.SHAPE), dtype=bool)
        for s, k in enumerate(number):
            open_to[:, there, s, :k] = True
        want = ak.in_order(
            np.broadcast_to(weights[..., None], open_to.shape),
            open_to,
            np.broadcast_to(there, (4, 3)),
            order,
        ).max(axis=3)
        found = hb.pair_chances(weights, number, np.array(there), order)
        assert np.allclose(found, want)
        for ask in ((0, 4), (2, int(number.argmin()))):
            one = hb.one_chance(weights, np.array([number, number]), np.array(there), order, ask)
            assert np.allclose(one, want[:, *ask])


def test_the_best_guess(game: hb.Played) -> None:
    guess = hb.best_guess(crowd(STRONG), game)
    assert np.allclose(guess.sum(axis=(1, 2, 3)), 1)
    assert (guess[~game.at.open_to] == 0).all()
    first = np.flatnonzero(game.record.number == 0)
    some = game.at.open_to[first[0]]
    assert np.allclose(guess[first[0]][some], 1 / some.sum(), atol=0.02)  # nothing known yet
    # by the end it knows the favourites better than an even guess does
    late = game.record.number >= 15
    made = guess.reshape(len(game.made), -1)[np.arange(len(game.made)), game.made]
    even = 1 / game.at.open_to.sum(axis=(1, 2, 3))
    assert np.log2(made / even)[late].mean() > 0.3


def test_the_unavoidable_part() -> None:
    """Nothing where the hand says nothing of the habit, and something where it does."""
    none = [
        u.apart
        for s in range(2)
        for u in hb.unavoidable(
            crowd("own opponent x10, all at once"), SEED + s, every=10, deals=20
        )
    ]
    some = [
        u.apart
        for s in range(3)
        for u in hb.unavoidable(crowd(STRONG), SEED + s, every=10, deals=60)
    ]
    assert np.abs(none).max() < 1e-9
    assert min(some) > -1e-9
    assert np.mean(some) > 0.005


def test_games_put_together_and_taken_apart(game: hb.Played) -> None:
    other = hb.play(crowd("likeliest ask"), SEED)
    part = hb.Played.of([other, game]).games(1, 2)
    assert np.array_equal(part.made, game.made)
    for f in fields(ak.Positions):
        assert np.array_equal(getattr(part.at, f.name), getattr(game.at, f.name)), f.name
    for f in fields(hb.Record):
        assert np.array_equal(getattr(part.record, f.name), getattr(game.record, f.name)), f.name


def test_gains_of_players_who_use_their_hand() -> None:
    games = [hb.play(crowd("likeliest ask"), SEED + s) for s in range(8)]
    train, test = hb.Played.of(games[:6]), hb.Played.of(games[6:])
    found = hb.compare(crowd("likeliest ask"), train, test, "narrow", record=True)
    assert found.gain.mean() > 0.2
    assert found.most is None
