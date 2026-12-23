"""Tests for fish_research.mix: who plays which synthetic game (D159; docs/synthetic.md)."""

import hashlib
import math
from collections import Counter

import pytest

from fish_agents.memory import FULL, MemorySetting
from fish_research.mix import MIX, PARTS, POOL, ROOM, Part, check, part_of
from fish_research.synthetic import Player, SyntheticError, play, read_record

BY_NAME = {part.name: part for part in PARTS}
B0 = Player("b0-v1")


def test_the_parts() -> None:
    """D159's table."""
    assert MIX == "fish-mix-v1"
    assert [(p.name, p.first_seed, p.games) for p in PARTS] == [
        ("mixed-train", 10_000_000_000, 100_000),
        ("mixed-validation", 11_000_000_000, 5_000),
        ("placebo-train", 12_000_000_000, 100_000),
        ("placebo-validation", 13_000_000_000, 5_000),
        ("placebo-test", 14_000_000_000, 5_000),
        ("b1-self", 15_000_000_000, 5_000),
        ("b2-self", 16_000_000_000, 5_000),
    ]


def test_every_seed_is_in_one_part() -> None:
    for part in PARTS:
        last = part.first_seed + ROOM - 1
        assert part.games <= ROOM
        for seed in (part.seeds[0], part.seeds[-1], last):
            assert part_of(seed) is part
        for seed in (part.first_seed - 1, last + 1):
            with pytest.raises(SyntheticError, match="is not in"):
                part.players(seed)
    for seed in (0, 7_000_000, PARTS[0].first_seed - 1, PARTS[-1].first_seed + ROOM, 2**64 - 1):
        with pytest.raises(SyntheticError, match="in no part"):
            part_of(seed)


def test_the_unmixed_parts_seat_six_of_one_bot() -> None:
    for name, player in {
        "placebo-train": B0,
        "placebo-validation": B0,
        "placebo-test": B0,
        "b1-self": Player("b1-v1", FULL),
        "b2-self": Player("b2-v1", FULL),
    }.items():
        assert BY_NAME[name].players(BY_NAME[name].seeds[-1]) == (player,) * 6


def test_the_pool() -> None:
    assert set(POOL) == {
        Player(agent, memory)
        for agent in ("b1-v1", "b2-v1")
        for memory in (FULL, MemorySetting.last_k(24), MemorySetting.last_k(8))
    }
    assert len(POOL) == 6


@pytest.mark.parametrize("name", ["mixed-train", "mixed-validation"])
def test_mixed_seats_are_drawn_as_often_as_d159_says(name: str) -> None:
    """Every seat on its own: each bot within five standard errors of its share, and each pair
    of seats both B0 as often as two separate draws are."""
    part, n = BY_NAME[name], 5_000
    tables = [part.players(seed) for seed in part.seeds[:n]]
    shares = {B0: 0.1} | dict.fromkeys(POOL, 0.15)
    for seat in range(6):
        seen = Counter(table[seat] for table in tables)
        assert set(seen) == set(shares)
        for player, share in shares.items():
            assert abs(seen[player] - n * share) < 5 * math.sqrt(n * share * (1 - share))
    for a in range(6):
        for b in range(a):
            both = sum(table[a] == table[b] == B0 for table in tables)
            assert abs(both - n * 0.01) < 5 * math.sqrt(n * 0.01 * 0.99)


def test_the_mixed_draw_never_changes() -> None:
    """Frozen: if this changes, the mix changed and needs a new name."""
    text = "".join(
        f"{seed} {[(p.agent, str(p.memory)) for p in part.players(seed)]}\n"
        for part in PARTS[:2]
        for seed in part.seeds[:1_000]
    )
    assert (
        hashlib.sha256(text.encode("ascii")).hexdigest()
        == "a70b829d076bc1deaaadf049ce56de8e624b6f414d27be042588c6c6c608f6be"
    )


def test_more_games_leave_the_others_as_they_were() -> None:
    part = PARTS[0]
    longer = Part(part.name, part.place, part.games + 1, part.seat)
    assert longer.seeds[: part.games] == part.seeds
    assert longer.players(longer.seeds[-1]) == part.players(longer.seeds[-1])


def test_a_game_is_checked_against_the_mix() -> None:
    part = BY_NAME["placebo-test"]
    seed = part.seeds[0]
    assert check(read_record(play(part.players(seed), seed))) is part
    mixed = BY_NAME["mixed-train"]
    seed = next(s for s in mixed.seeds if mixed.players(s) != (B0,) * 6)
    with pytest.raises(SyntheticError, match="seats other bots in mixed-train"):
        check(read_record(play([B0] * 6, seed)))
