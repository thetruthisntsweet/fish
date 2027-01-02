"""Whole asks, and the orders they are put together in (fish_research.asking)."""

from dataclasses import replace

import numpy as np
import pytest
from scipy.optimize import approx_fprime

from fish_agents.layer2 import Deals, hands_now
from fish_agents.memory import FULL
from fish_research import asking as ak
from fish_research.leakage import actions_of
from fish_research.synthetic import Player, play
from fish_rules.cards import opponent_team, team_of, team_seats
from fish_rules.codec import action_from_data
from fish_rules.deduce.history import constraints
from fish_rules.engine import apply
from fish_rules.events import Ask, AskEvent, CallEvent, ChoiceEvent, Event
from fish_rules.rng import SplitMix64
from fish_rules.state import State, new_game
from fish_rules.view import latest_event, project

FIRST = 2_700_000


@pytest.fixture(scope="module")
def games() -> list[list[ak.Position]]:
    return [ak.positions(seed) for seed in range(FIRST, FIRST + 12)]


@pytest.fixture(scope="module")
def few(games: list[list[ak.Position]]) -> ak.Positions:
    return ak.Positions.of([games[0][::9]])


def test_some_games_of_many(games: list[list[ak.Position]]) -> None:
    whole, part = ak.Positions.of(games[:5]).games(2, 4), ak.Positions.of(games[2:4])
    for name in ("open_to", "there", "card", "of_set", "chance", "opponent", "best", "game"):
        assert np.array_equal(getattr(whole, name), getattr(part, name)), name


def way(name: str) -> ak.Way:
    return next(w for w in ak.PLAYERS if w.name == name)


# ---------------------------------------------------------------- the players


def test_every_player_s_chances_add_up_over_the_legal_asks(few: ak.Positions) -> None:
    assert len({w.name for w in ak.PLAYERS}) == len(ak.PLAYERS) == 36
    for player in ak.PLAYERS:
        chances = player.chances(few)
        assert np.allclose(chances.sum(axis=(1, 2, 3)), 1)
        assert (chances[~few.open_to] == 0).all()


def by_hand() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Two opponents with cards. One card of set 0 may be asked for, and two of set 1. The first
    opponent is favoured for set 0, 4 to 1."""
    there = np.array([[True, True, False]])
    open_to = np.zeros((1, *ak.SHAPE), dtype=bool)
    open_to[0, :2, 0, 0] = open_to[0, :2, 1, :2] = True
    weight = np.ones((1, *ak.SHAPE))
    weight[:, 0, 0] = 4
    return weight, open_to, there


@pytest.mark.parametrize(
    ("order", "first", "second"),
    [
        # of the first opponent: the one card of set 0, and each of the two of set 1
        ("all at once", 4 / 9, 1 / 9),
        # the opponents weigh 12/9 and 1 before the hand is looked at
        ("opponent first", 4 / 7 * 4 / 6, 4 / 7 * 1 / 6),
        ("opponent, set, card", 4 / 7 * 4 / 5, 4 / 7 * 1 / 5 / 2),
        # set 0 weighs (4 + 1) / 2, and set 1 weighs 1
        ("set first", 5 / 7 * 4 / 5, 2 / 7 * 1 / 4),
        ("set, opponent, card", 5 / 7 * 4 / 5, 2 / 7 * 1 / 2 / 2),
        ("card first", 2.5 / 4.5 * 4 / 5, 1 / 4.5 * 1 / 2),
    ],
)
def test_the_orders_by_hand(order: ak.Order, first: float, second: float) -> None:
    chance = ak.in_order(*by_hand(), order)
    assert chance.sum() == pytest.approx(1)
    assert chance[0, 0, 0, 0] == pytest.approx(first)
    assert chance[0, 0, 1, 1] == pytest.approx(second)


def test_an_opponent_is_not_picked_for_the_cards_that_may_be_asked_for(few: ak.Positions) -> None:
    """Somebody who ignores their hand picks the opponent alike whatever it makes legal."""
    for name in ("opponent first", "opponent, set, card"):
        chances = way(f"{name}, sets by opponent x10").chances(few).sum(axis=(2, 3))
        everyone = few.there.all(axis=1)
        assert everyone.any()
        assert np.allclose(chances[everyone], 1 / 3)


def test_the_blind_players_use_the_hand_only_for_what_is_legal(few: ak.Positions) -> None:
    """Their chances stay as they are when all else that is known of the hand changes."""
    r = np.random.default_rng(0)
    of_set, chance = few.of_set.copy(), few.chance.copy()
    of_set[:, :, len(ak.SET) :] = r.random(of_set[:, :, len(ak.SET) :].shape)
    chance[..., len(ak.CHANCE) :] = r.random(chance[..., len(ak.CHANCE) :].shape)
    other = replace(few, of_set=of_set, chance=chance, best=few.open_to)
    for player in ak.HAND_BLIND:
        assert not player.uses_hand
        assert np.array_equal(player.chances(few), player.chances(other)), player.name
    for player in ak.HAND_READING:
        assert player.uses_hand
        assert not np.allclose(player.chances(few), player.chances(other)), player.name


def test_samples_come_as_often_as_their_chances(few: ak.Positions) -> None:
    chances = np.repeat(way("opponent first, sets by opponent x3").chances(few)[:1], 40_000, axis=0)
    drawn = ak.sample(chances, np.random.default_rng(1))
    often = np.bincount(drawn, minlength=162) / len(drawn)
    assert np.abs(often - chances[0].ravel()).max() < 0.01
    assert (often[chances[0].ravel() == 0] == 0).all()


# ---------------------------------------------------------------- the models


@pytest.mark.parametrize("first", ["opponent", "set"])
@pytest.mark.parametrize("merged", [True, False])
@pytest.mark.parametrize("hand", [True, False])
def test_a_tree_s_chances_and_slope(few: ak.Positions, first, merged: bool, hand: bool) -> None:
    r = np.random.default_rng(2)
    tree = ak.Tree(ak.Seen.of(few, hand=hand), first, merged=merged)
    w = 0.4 * r.standard_normal(tree.size)
    w[-2:] = 0.3, 0.6
    y = ak.sample(way("all at once, evenly").chances(few), r)
    logs, parts = tree.log_chances(w, y)
    table = tree.table(w)
    assert np.allclose(np.exp(table).sum(axis=(1, 2, 3)), 1)
    assert np.array_equal(np.isfinite(table), few.open_to)
    assert np.allclose(table.reshape(len(y), -1)[np.arange(len(y)), y], logs)
    share = r.random(len(y))
    slope = tree.slope(w, y, parts, share)
    near = np.asarray(approx_fprime(w, lambda x: float(tree.log_chances(x, y)[0] @ share), 1e-6))
    assert np.allclose(slope, near, atol=1e-4)


def test_the_wide_model_holds_every_order_exactly(few: ak.Positions) -> None:
    """Weights written down for each order, without any fitting."""
    seen = ak.Seen.of(few, hand=False)
    favour = np.zeros((3, 9))
    for o in range(3):
        favour[o, 3 * o : 3 * o + 3] = np.log(10)
    level = np.log(np.exp(favour).mean(axis=0))  # a set's weight over opponents, if all are there
    everyone = few.there.all(axis=1)
    for order, first, low, high in (
        ("opponent first", "opponent", 1.0, 0.0),
        ("opponent, set, card", "opponent", 0.0, 0.0),
        ("set, opponent, card", "set", 0.0, 0.0),
        ("set first", "set", 1.0, 0.0),
        ("all at once", "set", 1.0, 1.0),
        ("all at once", "opponent", 1.0, 1.0),
    ):
        tree = ak.Tree(seen, first, merged=False)  # type: ignore[arg-type]
        w = np.zeros(tree.size)
        w[tree.at["pair" if low else "pair2"]] = favour.ravel()
        if first == "set" and not high:
            w[tree.at["first"]][:9] = level
        w[-2:] = low, high
        want = way(f"{order}, sets by opponent x10").chances(few)
        assert np.allclose(np.exp(tree.table(w))[everyone], want[everyone]), order


def middle(asks: int) -> tuple[State, Event | None, list[Event]]:
    """A game of six B1s after ``asks`` asks."""
    state, last = new_game(FIRST), None
    events: list[Event] = []
    for data in actions_of(play((Player("b1-v1", FULL),) * 6, FIRST)):
        action = action_from_data(data)
        if isinstance(action, Ask) and sum(isinstance(e, AskEvent) for e in events) == asks:
            break
        state, records = apply(state, action)
        last = latest_event(records, last)
        events += [r for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]
    return state, last, events


@pytest.mark.parametrize("asks", [0, 20, 45, 70, 90])
def test_what_the_hand_blind_model_sees_does_not_change_with_the_hand(asks: int) -> None:
    """The same history with every hand dealt again among the deals that fit it."""
    state, last, events = middle(asks)
    c = constraints(project(state, 0, last), events, use_hand=False)
    other = replace(state, hands=hands_now(c, Deals(c).draw(SplitMix64(1))))
    one, two = (ak.Positions.of([[ak.position(s, last, events)]]) for s in (state, other))
    blind = [ak.Seen.of(p, hand=False) for p in (one, two)]
    sees = [ak.Seen.of(p, hand=True) for p in (one, two)]
    for name in ("card", "of_set", "chance", "opponent", "mean"):
        assert np.array_equal(getattr(blind[0], name), getattr(blind[1], name)), name
    assert blind[0].reach is None
    assert blind[1].reach is None
    assert not np.array_equal(sees[0].reach, sees[1].reach)  # type: ignore[arg-type]
    assert not np.array_equal(sees[0].of_set, sees[1].of_set)
    assert not np.array_equal(blind[0].open_to, blind[1].open_to)  # only the list of legal asks
    if asks:
        assert not np.array_equal(sees[0].chance, sees[1].chance)


def test_opponents_are_in_the_order_of_their_seats() -> None:
    state, last, events = middle(45)
    assert state.current is not None
    sizes = [len(state.hands[t]) / 9 for t in team_seats(opponent_team(team_of(state.current)))]
    assert len(set(sizes)) == 3
    assert ak.position(state, last, events).opponent[:, 0].tolist() == sizes


def test_picking_an_opponent_first_looks_like_the_hand_to_the_narrow_model(
    games: list[list[ak.Position]],
) -> None:
    train, test = ak.Positions.of(games[:8]), ak.Positions.of(games[8:])
    player = way("opponent first, sets by opponent x10")
    narrow, wide = (ak.compare(train, test, player, model, 0) for model in ak.MODELS)
    assert narrow.gain.mean() > 0.04
    assert narrow.most.mean() > 0.1
    assert wide.gain.mean() < 0.01  # below 0 with so few games, as the hand is only more to learn
    assert wide.most.mean() < 0.05
    assert narrow.most.mean() > narrow.gain.mean()


def test_somebody_who_uses_the_hand_still_shows(games: list[list[ak.Position]]) -> None:
    train, test = ak.Positions.of(games[:8]), ak.Positions.of(games[8:])
    found = ak.compare(train, test, way("likeliest ask"), "wide", 0)
    assert found.gain.mean() > 0.2
    assert found.most.mean() > found.gain.mean()


def test_what_is_certain_in_public_and_to_the_asker(games: list[list[ak.Position]]) -> None:
    """Each from its own chance. They differ where the asker's own cards settle who has a card."""
    chance = ak.Positions.of(games).chance
    for at in (0, 3):
        assert np.array_equal(chance[..., at + 1], chance[..., at] ** 2)
        assert np.array_equal(chance[..., at + 2], chance[..., at] >= 1)
    assert (chance[..., 2] < chance[..., 5]).any()
