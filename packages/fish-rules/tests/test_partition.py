"""Tests for fish_rules.partition: the game sets of docs/corpus.md §6 (D141, D145). The split
is frozen (golden vectors below, computed once when the seed was drawn), 70/15/15 in
expectation, depends on a game's own seed only, and cohort flags decide the cohort test set
and the mixed games before the seed is looked at."""

import hashlib
from collections.abc import Sequence
from dataclasses import replace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from fish_rules.corpus import CorpusGame, corpus_record, read_corpus_record
from fish_rules.engine import replay
from fish_rules.partition import (
    GAME_SETS,
    LOCKED,
    PARTITION,
    PARTITION_SEED,
    SPLITS,
    TRAIN_BELOW,
    VALIDATION_BELOW,
    game_set,
    split_of,
    split_point,
)
from fish_rules.playout import random_website_game

U64 = st.integers(min_value=0, max_value=2**64 - 1)

GOLDEN = [
    (0, 15609223725750237625, "validation"),
    (1, 12450118426577239336, "train"),
    (2, 13165886572870623478, "validation"),
    (3, 2524426159829570982, "train"),
    (10, 16525673194622697576, "test"),
    (14, 17324435717837862627, "test"),
    (2**63, 6537218169041778395, "train"),
    (2**64 - 1, 13918839113718834916, "validation"),
]


def test_the_partition_is_the_registered_one() -> None:
    assert PARTITION == "fish-partition-v1"
    assert PARTITION_SEED == 4550962349483549771
    assert (
        int.from_bytes(hashlib.sha256(b"fish-partition-v1").digest()[:8], "big") == PARTITION_SEED
    )
    assert TRAIN_BELOW == 12912720851596686131 == (70 << 64) // 100
    assert VALIDATION_BELOW == 15679732462653118873 == (85 << 64) // 100
    assert SPLITS == ("train", "validation", "test")
    assert {"test", "cohort-test"} == LOCKED
    assert set(GAME_SETS) == {*SPLITS, "cohort-test", "mixed"}


@pytest.mark.parametrize(("seed", "point", "split"), GOLDEN, ids=lambda v: str(v))
def test_golden_vectors(seed: int, point: int, split: str) -> None:
    assert split_point(seed) == point
    assert split_of(seed) == split


@given(U64)
def test_the_point_is_the_documented_hash(seed: int) -> None:
    """docs/corpus.md §6, written out independently of the module."""
    message = b"fish-partition-v1" + PARTITION_SEED.to_bytes(8, "big") + seed.to_bytes(8, "big")
    assert split_point(seed) == int.from_bytes(hashlib.sha256(message).digest()[:8], "big")


@given(U64)
def test_the_split_follows_the_thresholds(seed: int) -> None:
    u = split_point(seed)
    expected = "train" if u < TRAIN_BELOW else "validation" if u < VALIDATION_BELOW else "test"
    assert split_of(seed) == expected


def test_the_shares_are_70_15_15() -> None:
    """Over 200,000 consecutive seeds each share is within 0.5 points of its target (the
    standard error is at most 0.1 points)."""
    n = 200_000
    counts = dict.fromkeys(SPLITS, 0)
    for seed in range(n):
        counts[split_of(seed)] += 1
    assert abs(counts["train"] / n - 0.70) < 0.005
    assert abs(counts["validation"] / n - 0.15) < 0.005
    assert abs(counts["test"] / n - 0.15) < 0.005


@pytest.mark.parametrize("bad", [-1, 2**64, True, 1.0, "3"])
def test_seeds_out_of_range_are_refused(bad: object) -> None:
    with pytest.raises((TypeError, ValueError)):
        split_of(bad)  # type: ignore[arg-type]


# ---------------------------------------------------------------- game sets


def _game(seed: int, cohorts: Sequence[bool | None]) -> CorpusGame:
    """A corpus game from ``seed`` whose seats have these cohort flags (None: a bot)."""
    actions, causes, times = random_website_game(seed, 7, 300)
    *_, (state, _) = replay(seed, actions)
    seats: list[dict[str, object]] = []
    for n, cohort in enumerate(cohorts):
        if cohort is None:
            seats.append({"person": None, "cohort": None, "agent": "b1-v1", "memory": "full",
                          "k": None, "note": None, "consent": None})  # fmt: skip
        else:
            seats.append({"person": f"p{n}", "cohort": cohort, "agent": None, "memory": "human",
                          "k": None, "note": "no", "consent": {"version": "v1.0",
                          "us_resident_adult": True, "agrees": True,
                          "no_outside_communication": True}})  # fmt: skip
    game = {"id": "g-000001", "month": "2026-12",
            "completion": "abandoned" if state.outcome is None else str(state.outcome),
            "matchmaking": "group" if any(c is True for c in cohorts) and any(
                c is False for c in cohorts) else "solo",
            "cohort_table": all(c is not False for c in cohorts) and any(
                c is True for c in cohorts),
            "server_commit": "abc1234", "protocol_version": 1,
            "bot_delays": "uniform-1.5-4s-v1"}  # fmt: skip
    return read_corpus_record(
        corpus_record(seed, actions, state, game=game, seats=seats, times=times, causes=causes)
    )


def test_people_not_in_the_cohort_are_split_by_seed() -> None:
    for seed in (0, 1, 10):
        assert game_set(_game(seed, [False] * 6)) == split_of(seed)
        assert game_set(_game(seed, [False] * 5 + [None])) == split_of(seed)


def test_a_game_of_cohort_people_is_in_the_cohort_test_set_whatever_its_seed() -> None:
    for seed in (0, 1, 10):
        assert game_set(_game(seed, [True] * 6)) == "cohort-test"
        assert game_set(_game(seed, [True] * 5 + [None])) == "cohort-test"


def test_a_game_mixing_cohort_and_other_people_is_in_no_set() -> None:
    for seed in (0, 1, 10):
        assert game_set(_game(seed, [True] + [False] * 5)) == "mixed"


def test_a_game_s_set_ignores_everything_but_its_seed_and_people() -> None:
    game = _game(10, [False] * 6)
    other = replace(game, game=replace(game.game, id="g-999999", month="2027-02"))
    seats = tuple(replace(s, person=f"q{n}") for n, s in enumerate(game.seats))
    assert game_set(other) == game_set(replace(game, seats=seats)) == game_set(game)


def test_a_game_with_cohort_and_other_people_and_a_bot_is_mixed() -> None:
    assert game_set(_game(1, [True, False, None, False, False, False])) == "mixed"


def test_a_game_with_no_person_is_in_no_set() -> None:
    game = _game(1, [False] * 5 + [None])
    bots = tuple(game.seats[5] for _ in game.seats)
    with pytest.raises(ValueError, match="no person"):
        game_set(replace(game, seats=bots))
