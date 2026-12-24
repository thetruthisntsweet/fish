"""Tests for fish_research.features: B3's inputs against the engine, and that nothing hidden and
nothing later reaches them (docs/features.md; MMA13)."""

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

import pytest

from fish_agents.layer2 import Deals, layer2
from fish_research.features import (
    Inputs,
    Table,
    corpus_table,
    hide_waits,
    inputs,
    legal_asks,
    read,
    scored_cards,
    synthetic_table,
    with_waits,
    without_waits,
)
from fish_research.synthetic import Player, play, read_record
from fish_rules.cards import CARDS, SEATS, Hand, Seat
from fish_rules.corpus import (
    CorpusGame,
    PublicWait,
    corpus_record,
    public_waits,
    read_corpus_record,
)
from fish_rules.deduce.history import HistoryError
from fish_rules.deduce.solve import deduce
from fish_rules.engine import apply, legal_actions, replay
from fish_rules.events import (
    Action,
    Ask,
    AskEvent,
    CallEvent,
    ChoiceEvent,
    Declare,
    Event,
    OpenWindow,
    Record,
    WindowClosed,
    WindowOpened,
)
from fish_rules.playout import random_game, random_website_game
from fish_rules.rng import SplitMix64
from fish_rules.state import CallSource, Outcome, Phase, State, new_game
from fish_rules.view import project

DOCS = Path(__file__).parents[3] / "docs"
CONSENT: dict[str, object] = {
    "version": "v1.0", "us_resident_adult": True, "agrees": True, "no_outside_communication": True,
}  # fmt: skip
SEEDS = range(6)


def website(seed: int, **changes: object) -> dict[str, object]:
    """A random website game's record; ``changes`` to what is never an input."""
    actions, causes, times = random_website_game(seed, seed + 100)
    *_, (state, _) = replay(seed, actions)
    who = str(changes.get("who", "p"))
    seats = [
        {"person": f"{who}{s}", "cohort": bool(changes.get("cohort")), "agent": None,
         "memory": "human", "k": None, "note": changes.get("note", "no"), "consent": CONSENT}
        for s in SEATS
    ]  # fmt: skip
    game = {
        "id": changes.get("id", "g-1"), "month": changes.get("month", "2026-12"),
        "completion": str(state.outcome), "matchmaking": changes.get("matchmaking", "solo"),
        "cohort_table": bool(changes.get("cohort")),
        "server_commit": changes.get("commit", "abc1234"), "protocol_version": 1,
        "bot_delays": changes.get("delays", "uniform-1.5-4s-v1"),
    }  # fmt: skip
    log = [{"type": "rtt", "after": 0, "at_us": 5, "seat": 0, "rtt_us": 900}] * int(
        bool(changes.get("log"))
    )
    return corpus_record(
        seed, actions, state, game=game, seats=seats, times=times, causes=causes, log=log
    )


def corpus(seed: int) -> CorpusGame:
    return read_corpus_record(website(seed))


def moments(seed: int, actions: Sequence[Action]) -> list[tuple[State, Event | None]]:
    """The state after 0, 1, 2, … numbered events, with the latest event."""
    out: list[tuple[State, Event | None]] = [(new_game(seed), None)]
    for state, records in replay(seed, actions):
        out += [(state, r) for r in records if isinstance(r, AskEvent | CallEvent | ChoiceEvent)]
    return out


# ---------------------------------------------------------------- against the engine


@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("site", [True, False])
def test_inputs_are_what_the_engine_shows(seed: int, site: bool) -> None:
    """Hand sizes, scores, the turn, the hand and Layer 1 from the table alone equal the ones
    from the real state, and so do the scored cards."""
    if site:
        actions = random_website_game(seed, seed + 100)[0]
        table, hands = corpus_table(corpus(seed))
    else:
        actions = random_game(seed, seed + 100)
        table, hands = read(new_game(seed), replay(seed, actions))
    real = moments(seed, actions)
    assert len(real) == len(hands) == len(table.shown) + 1
    events = [e for _, e in real if e is not None]
    for seen in range(0, len(real), 7):
        state, last = real[seen]
        assert hands[seen] == state.hands
        outside = deduce(project(state, 0, last), events[:seen], use_hand=False)
        for seat in SEATS:
            got = inputs(table, seen, seat, hands[seen][seat])
            assert got.own is not None
            view = project(state, seat, last)
            assert got.public.hand_sizes == view.hand_sizes
            assert got.public.scored_by == view.scored_by
            assert got.public.turn == view.current
            if state.phase in (Phase.CHOOSE, Phase.VOTE, Phase.OVER):
                assert got.public.turn is None
            assert got.public.holders == outside.holders
            assert got.own.holders == deduce(view, events[:seen]).holders
            hidden = [
                card
                for card in CARDS
                if any(card in hand for hand in state.hands) and outside.known(card) is None
            ]
            assert scored_cards(got.public, view.hand) == tuple(
                card for card in hidden if card not in view.hand
            )


def test_legal_asks_are_the_engines() -> None:
    """At every ask of the games, some with an opponent who has run out of cards."""
    empty = 0
    for seed in SEEDS:
        table, hands = corpus_table(corpus(seed))
        state, seen = new_game(seed), 0
        for action in random_website_game(seed, seed + 100)[0]:
            if isinstance(action, Ask):
                seat = action.seat
                real = {(a.target, a.card) for a in legal_actions(state, seat)
                        if isinstance(a, Ask)}  # fmt: skip
                public = inputs(table, seen, seat, None).public
                assert public.turn == seat
                assert set(legal_asks(public, seat, hands[seen][seat])) == real
                empty += any(not state.hands[t] for t in SEATS if t // 3 != seat // 3)
            state, records = apply(state, action)
            seen += sum(isinstance(r, AskEvent | CallEvent | ChoiceEvent) for r in records)
    assert empty


def test_layer_2_is_the_exact_count() -> None:
    actions = random_website_game(3, 103)[0]
    table, hands = corpus_table(corpus(3))
    real = moments(3, actions)
    state, last = real[20]
    events = [e for _, e in real[1:21] if e is not None]
    got = inputs(table, 20, 2, hands[20][2], chances=True)
    assert got.own is not None
    assert got.own.chances is not None
    assert got.public.chances is not None
    for use_hand, chances in ((True, got.own.chances), (False, got.public.chances)):
        exact = layer2(project(state, 2, last), events, use_hand=use_hand)
        assert all(chances[c][s] == exact.p(c, s) for c in CARDS for s in SEATS)
    assert inputs(table, 20, 2, hands[20][2]).public.chances is None


# ---------------------------------------------------------------- nothing later


def _calls(table: Table) -> list[int]:
    return [n for n, s in enumerate(table.shown) if isinstance(s.event, CallEvent)]


@pytest.mark.parametrize("seed", SEEDS)
def test_nothing_later_changes_the_inputs(seed: int) -> None:
    """Stopping the game there, or following it with another game's events, changes nothing."""
    table, hands = corpus_table(corpus(seed))
    other, _ = corpus_table(corpus(seed + 50))
    for seen in range(0, len(table.shown), 11):
        for seat in (0, 4):
            full = inputs(table, seen, seat, hands[seen][seat])
            for later in ((), other.shown):
                cut = Table(table.first, table.shown[:seen] + later)
                assert inputs(cut, seen, seat, hands[seen][seat]) == full


@pytest.mark.parametrize("seed", SEEDS)
def test_an_assignment_is_predicted_without_seeing_it(seed: int) -> None:
    """Before an assignment the inputs hold the caller, the set and the wait before the call. How
    it was assigned, who held the cards, how long that took and what followed change nothing."""
    table, hands = corpus_table(corpus(seed))
    for n in _calls(table):
        event, wait = table.shown[n].event, table.shown[n].wait
        assert isinstance(event, CallEvent)
        assert wait is not None
        hand = hands[n][event.caller]
        got = inputs(table, n, event.caller, hand, assigning=True)
        assert got.public.naming is not None
        assert (got.public.naming.caller, got.public.naming.set_id) == (event.caller, event.set_id)
        assert got.public.naming.waited_ms == wait.waited_ms
        changed = replace(
            table.shown[n],
            event=replace(event, assignment=None, holders=(0,) * 6, correct=not event.correct,
                          scored_by=1 - event.scored_by),
            turn=None,
            wait=replace(wait, assigned_ms=1, timed_out=not wait.timed_out),
        )  # fmt: skip
        after = Table(table.first, (*table.shown[:n], changed))
        assert inputs(after, n, event.caller, hand, assigning=True) == got
        assert inputs(table, n, event.caller, hand).public.naming is None


# ---------------------------------------------------------------- nothing hidden


def _replayed(start: State, actions: Sequence[Action]) -> list[tuple[State, tuple[Record, ...]]]:
    out: list[tuple[State, tuple[Record, ...]]] = []
    state = start
    for action in actions:
        state, records = apply(state, action)
        out.append((state, records))
    return out


@pytest.mark.parametrize("seed", SEEDS)
def test_other_hands_never_reach_the_inputs(seed: int) -> None:
    """Another deal in which this seat sees the same: the game is played again from it, and
    everything the seat is given stays the same while the others' hands differ. Then a deal in
    which only the table sees the same: the hand-blind inputs stay the same, and the inputs of
    the hand swapped in are those of a game where it was real."""
    actions = random_website_game(seed, seed + 100)[0]
    real = moments(seed, actions)
    table, hands = corpus_table(corpus(seed))
    seen = min(40, len(real) - 1)
    # the actions up to and including the one that made event seen - 1
    made, stop = 0, 0
    for stop, (_, records) in enumerate(replay(seed, actions)):  # noqa: B007
        made += sum(isinstance(r, AskEvent | CallEvent | ChoiceEvent) for r in records)
        if made == seen:
            break
    state, last = real[seen]
    events = [e for _, e in real[1 : seen + 1] if e is not None]
    seat: Seat = seed % 6
    rng = SplitMix64(seed)
    for use_hand in (True, False):
        c = deduce(project(state, seat, last), events, use_hand=use_hand).constraints
        deal = Deals(c).draw(rng)
        start = replace(new_game(seed), hands=deal)
        same, swapped = read(start, _replayed(start, actions[: stop + 1]))
        assert same.shown == without_waits(table).shown[:seen]
        assert swapped[seen] != hands[seen]
        plain = without_waits(table)
        mine = swapped[seen][seat]
        assert inputs(plain, seen, seat, None) == inputs(same, seen, seat, None)
        assert inputs(plain, seen, seat, mine) == inputs(same, seen, seat, mine)
        assert (mine == hands[seen][seat]) or not use_hand


def test_who_plays_and_everything_kept_about_the_game_never_reach_the_inputs() -> None:
    table = corpus_table(corpus(1))
    record = website(
        1, who="q", cohort=True, note="yes", id="g-9", month="2027-01", matchmaking="group",
        commit="fff0000", delays="pilot-2026-12-v1", log=True,
    )  # fmt: skip
    assert corpus_table(read_corpus_record(record)) == table


@pytest.mark.parametrize("seed", SEEDS)
def test_presses_that_lost_never_reach_the_inputs(seed: int) -> None:
    """Each window is remade as if only the caller shown had pressed, when it opened."""
    game = corpus(seed)
    rows = [(s.action, {"seat": s.seat} if s.timer is None else {"timer": s.timer},
             (s.received_us, s.sent_us)) for s in game.steps]  # fmt: skip
    windows: list[tuple[int, int, Seat]] = []
    opened = 0
    for n, (_, records) in enumerate(replay(seed, [a for a, *_ in rows])):
        for record in records:
            if isinstance(record, WindowOpened):
                opened = n
            elif isinstance(record, WindowClosed) and record.caller is not None:
                windows.append((opened, n, record.caller))
    lost = 0
    for start, end, caller in reversed(windows):
        lost += end - start - 2
        won = next(a for a, *_ in rows[start:end] if isinstance(a, Declare) and a.seat == caller)
        when = rows[start][2]
        rows[start:end] = [(OpenWindow(), {"seat": caller}, when), (won, {"seat": caller}, when)]
    assert lost
    record = website(seed)
    changed = corpus_record(
        seed, [a for a, *_ in rows], game.final, game=record["game"], seats=record["seats"],  # type: ignore[arg-type]
        times=[t for *_, t in rows], causes=[c for _, c, _ in rows], log=[],
    )  # fmt: skip
    assert corpus_table(read_corpus_record(changed)) == corpus_table(game)


def test_a_synthetic_game_does_not_say_its_bots_or_mechanics() -> None:
    players = [Player("b1-v1")] * 6
    game = read_record(play(players, 10_500_000_000))
    table, _ = synthetic_table(game)
    assert synthetic_table(replace(game, players=(Player("b2-v1"),) * 6))[0] == table
    assert all(s.wait is None for s in table.shown)
    sources = {s.event.source for s in table.shown if isinstance(s.event, CallEvent)}
    assert sources <= {CallSource.WINDOW, CallSource.RUNOUT}
    direct, _ = read(new_game(2), replay(2, random_game(2, 5)))
    assert not any(
        isinstance(s.event, CallEvent) and s.event.source is CallSource.TURN for s in direct.shown
    )


def test_the_page_lists_every_field_of_a_record() -> None:
    """A field added to either record must be allowed or refused in docs/features.md."""
    page = (DOCS / "features.md").read_text()
    record = website(0, log=True)
    synthetic = play([Player("b0-v1")] * 6, 3)
    names = {*record, *synthetic}
    for part in (record["game"], *record["seats"], *synthetic["seats"]):  # type: ignore[misc]
        names |= set(part)  # type: ignore[arg-type]
    names |= {"rtt", "rejected", "connection", "bot_delay", "handover"}
    assert {name for name in names if f"`{name}`" not in page} == set()


# ---------------------------------------------------------------- waits and refusals


def test_waits_can_be_taken_out_and_put_in() -> None:
    game = corpus(2)
    table, hands = corpus_table(game)
    waits = public_waits(game)
    assert [s.wait for s in table.shown] == list(waits)
    plain = without_waits(table)
    assert all(s.wait is None for s in plain.shown)
    assert with_waits(plain, waits) == table
    n = _calls(table)[0]
    one = hide_waits(table, {n})
    assert [s.wait for s in one.shown] == [None if i == n else w for i, w in enumerate(waits)]
    call = table.shown[n].event
    assert isinstance(call, CallEvent)
    naming = inputs(one, n, call.caller, hands[n][call.caller], assigning=True).public.naming
    assert naming is not None
    assert naming.waited_ms is None
    with pytest.raises(ValueError, match="zip"):
        with_waits(table, [PublicWait(1, None, timed_out=False)])


def test_what_is_refused() -> None:
    table, hands = corpus_table(corpus(2))
    end = len(table.shown)
    with pytest.raises(ValueError, match="not"):
        inputs(table, end + 1, 0, None)
    n = next(i for i, s in enumerate(table.shown) if isinstance(s.event, AskEvent))
    for seen in (n, end):
        with pytest.raises(ValueError, match="is not a call"):
            inputs(table, seen, 0, hands[seen][0], assigning=True)
    call = table.shown[_calls(table)[0]].event
    assert isinstance(call, CallEvent)
    with pytest.raises(ValueError, match="is not a call"):
        inputs(table, _calls(table)[0], (call.caller + 1) % 6, None, assigning=True)
    wrong: Hand = hands[0][1]
    with pytest.raises(HistoryError):
        inputs(table, end - 1, 0, wrong)


def test_an_inputs_with_no_hand_has_nothing_of_the_seats() -> None:
    table, hands = corpus_table(corpus(4))
    blind = inputs(table, 30, 3, None)
    assert blind.own is None
    assert blind == Inputs(3, inputs(table, 30, 3, hands[30][3]).public, None)
    assert corpus(4).final.outcome is Outcome.FINISHED
