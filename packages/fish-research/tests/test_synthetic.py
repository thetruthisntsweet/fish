"""Tests for fish_research.synthetic: the synthetic set's record and files (docs/synthetic.md)."""

import copy
import gzip
import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from fish_agents import b0
from fish_agents.b1 import b1
from fish_agents.b2 import b2
from fish_agents.memory import FULL, NONE, MemorySetting, Remembering
from fish_agents.play import play_game
from fish_research.synthetic import (
    SYNTHETIC,
    Player,
    SyntheticError,
    as_line,
    content_digest,
    play,
    read_games,
    read_record,
    remake,
    write_games,
)
from fish_rules.engine import replay
from fish_rules.events import OpenWindow
from fish_rules.playout import random_website_game
from fish_rules.record import game_record, replay_record

B0 = Player("b0-v1")
LAST_8 = MemorySetting.last_k(8)
MIXED = (B0, Player("b1-v1", FULL), Player("b2-v1", LAST_8),
         B0, Player("b1-v1", LAST_8), Player("b2-v1", FULL))  # fmt: skip
SEED = 63

type Record = dict[str, Any]


@pytest.fixture(scope="module")
def made() -> Record:
    return play(MIXED, SEED)


def test_a_mixed_game_reads_back(made: Record) -> None:
    game = read_record(json.loads(as_line(made)))
    assert (game.seed, game.players) == (SEED, MIXED)
    assert game.finished
    assert len(game.actions) == len(made["actions"])
    assert isinstance(game.actions[0], OpenWindow)
    assert game.final == replay_record(made)


def test_each_name_is_played_by_its_own_agent(made: Record) -> None:
    """The record against the agents seated by hand."""
    agents = [b0.B0(), b1(FULL), b2(LAST_8), b0.B0(), b1(LAST_8), b2(FULL)]
    assert play_game(agents, SEED)["actions"] == made["actions"]
    for player, agent in zip(MIXED, agents, strict=True):
        built = player.build()
        assert type(built) is type(agent)
        if isinstance(built, Remembering) and isinstance(agent, Remembering):
            assert type(built.agent) is type(agent.agent)
            assert built.setting == agent.setting


def test_the_seats_are_written_as_the_corpus_writes_a_bots(made: Record) -> None:
    assert made["synthetic"] == SYNTHETIC == "fish-synthetic-v1"
    assert made["seats"][0] == {"agent": "b0-v1", "memory": "none", "k": None}
    assert made["seats"][2] == {"agent": "b2-v1", "memory": "last-k", "k": 8}
    assert made["seats"][5] == {"agent": "b2-v1", "memory": "full", "k": None}


def test_the_bytes_of_a_record_never_change() -> None:
    """Frozen: if this changes, the format, B0 or the rules changed."""
    assert (
        hashlib.sha256(as_line(play([B0] * 6, SEED))).hexdigest()
        == "bbe0a9ecbb1a05c7d554440e7f878d7cd5548de83531da7a0683d797fc8b71a5"
    )


def test_an_unfinished_game_is_kept_and_says_so() -> None:
    game = read_record(play([Player("b1-v1", NONE)] * 6, 0))
    assert not game.finished


def test_the_bots_play_the_record_again(made: Record) -> None:
    remake(read_record(made))


def test_a_legal_game_its_bots_would_not_play_is_caught(made: Record) -> None:
    """It replays, so reading accepts it: only playing it again tells."""
    other = {**made, "seats": [B0.as_data()] * 6}
    game = read_record(other)
    with pytest.raises(SyntheticError, match="play it differently"):
        remake(game)


def _set(*path: str | int, to: object) -> Callable[[Record], None]:
    def change(record: Record) -> None:
        at: Any = record
        for key in path[:-1]:
            at = at[key]
        at[path[-1]] = to

    return change


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (_set("synthetic", to="fish-synthetic-v2"), "synthetic is"),
        (_set("times", to=[]), "has keys"),
        (lambda r: r.pop("synthetic"), "has keys"),
        (_set("seats", to={}), "seats is a list"),
        (lambda r: r["seats"].pop(), "seats is a list"),
        (_set("seats", 1, to="b1-v1"), "seat 1 is an object"),
        (_set("seats", 1, "person", to=None), "seat 1 has keys"),
        (_set("seats", 1, "agent", to=1), "seat 1: agent is a string"),
        (_set("seats", 1, "agent", to="b1-v2"), "seat 1: agent is one of"),
        (_set("seats", 1, "memory", to="human"), "seat 1: memory is one of"),
        (_set("seats", 1, "k", to=8), "seat 1: only last-k"),
        (_set("seats", 2, "k", to=None), "seat 2: last-k memory needs k"),
        (_set("seats", 0, "memory", to="full"), "seat 0: b0-v1 has memory none"),
        (_set("ruleset", to="1.1"), "recorded with ruleset"),
        (_set("winner", to=None), "winner"),
        (lambda r: r["actions"].pop(), "outcome"),
        (_set("actions", 1, "seat", to=9), "seat must be in"),
    ],
)
def test_malformed_records_are_refused(
    made: Record, change: Callable[[Record], object], message: str
) -> None:
    record = copy.deepcopy(made)
    change(record)
    with pytest.raises(ValueError, match=message):
        read_record(record)


def test_a_game_that_stopped_early_is_refused(made: Record) -> None:
    record = {**made, "actions": made["actions"][:40], "outcome": None, "winner": None}
    with pytest.raises(SyntheticError, match="not over"):
        read_record(record)
    with pytest.raises(SyntheticError, match="is an object"):
        read_record([made])


def test_a_game_with_a_timeout_is_not_an_environment_game() -> None:
    for seed in range(200):
        actions, _, _ = random_website_game(seed, 3, 2_000)
        names = {type(action).__name__ for action in actions}
        *_, (state, _) = replay(seed, actions)
        record = game_record(seed, actions, state)
        if record["outcome"] is not None and names & {"AssignTimeout", "ChoiceTimeout"}:
            break
    else:
        pytest.fail("no finished game with a timeout to test on")
    whole = {"synthetic": SYNTHETIC, "seats": [B0.as_data()] * 6, **record}
    with pytest.raises(SyntheticError, match="out of time"):
        read_record(whole)


def test_six_players() -> None:
    with pytest.raises(SyntheticError, match="6 players, got 5"):
        play([B0] * 5, 0)


def test_files(made: Record, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    records = [made, play([B0] * 6, 1), play([B0] * 6, 0)]
    path = tmp_path / "games.jsonl.gz"
    digest = write_games(path, records)
    assert [game.seed for game in read_games(path)] == [SEED, 1, 0]
    assert digest == content_digest(path)
    assert digest == hashlib.sha256(b"".join(map(as_line, records))).hexdigest()
    again = tmp_path / "again.jsonl.gz"
    monkeypatch.setattr("time.time", lambda: 2_000_000_000.0)  # the same file at any time
    assert write_games(again, iter(records)) == digest
    assert again.read_bytes() == path.read_bytes()
    assert write_games(again, records[::-1]) != digest
    assert sorted(p.name for p in tmp_path.iterdir()) == ["again.jsonl.gz", "games.jsonl.gz"]


def test_a_stopped_run_leaves_no_file(made: Record, tmp_path: Path) -> None:
    def stops() -> Any:
        yield made
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        write_games(tmp_path / "games.jsonl.gz", stops())
    assert not (tmp_path / "games.jsonl.gz").exists()


@pytest.mark.parametrize("bad", [b"{", b"\n", b'{"synthetic":"fish-synthetic-v1"}\n'])
def test_a_bad_line_is_named(made: Record, tmp_path: Path, bad: bytes) -> None:
    path = tmp_path / "games.jsonl.gz"
    path.write_bytes(gzip.compress(as_line(made) + bad))
    games = read_games(path)
    assert next(games).seed == SEED
    with pytest.raises(SyntheticError, match=r"games.jsonl.gz line 2"):
        next(games)
