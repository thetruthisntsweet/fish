"""Tests for fish_research.synthetic_set and scripts/make_synthetic.py: the synthetic set on disk
(docs/synthetic.md §4)."""

import fcntl
import hashlib
import importlib
import json
import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from fish_research import synthetic_set
from fish_research.mix import PARTS
from fish_research.synthetic import SyntheticError, play, write_games
from fish_research.synthetic_set import (
    MANIFEST,
    SET_SHA256,
    SHARD,
    Shard,
    check_shard,
    load,
    make_shard,
    read_manifest,
    require_set,
    shards,
    write_manifest,
)

PART = {part.name: part for part in PARTS}
PLACEBO = PART["placebo-train"]
MIXED = PART["mixed-train"]
SMALL = ["--games", "4", "--shard", "2", "--parts", "placebo-train", "placebo-test"]


@pytest.fixture
def script(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """The script by name, as its worker processes import it."""
    monkeypatch.syspath_prepend(Path(__file__).parents[3] / "scripts")
    return importlib.import_module("make_synthetic")


def _set(directory: Path) -> str:
    """Two shards of two placebo games, and one mixed game, with their manifest."""
    every = [*shards(PLACEBO, 4, 2), Shard(MIXED, 0, 1)]
    for shard in every:
        make_shard(directory, shard)
    return write_manifest(directory, [check_shard(directory, s) for s in every])


@pytest.mark.parametrize("part", PARTS, ids=lambda p: p.name)
def test_the_shards_of_a_part_are_its_games_once_each_in_order(part: Any) -> None:
    every = shards(part)
    assert [seed for shard in every for seed in shard.seeds] == list(part.seeds)
    assert {len(shard.seeds) for shard in every} == {SHARD}
    assert len({shard.file for shard in every}) == len(every)
    assert every[1].file == f"{part.name}-00001.jsonl.gz"


def test_shards_must_be_full() -> None:
    assert len(shards(PLACEBO, 10**9)) == len(shards(PLACEBO))  # no more than there are
    with pytest.raises(ValueError, match="do not fill"):
        shards(PLACEBO, 5, 2)


def test_what_is_made_is_what_is_loaded(tmp_path: Path) -> None:
    digest = _set(tmp_path)
    checked, named = read_manifest(tmp_path)
    assert digest == named == hashlib.sha256((tmp_path / MANIFEST).read_bytes()).hexdigest()
    assert [(c.file, c.games) for c in checked] == [
        ("placebo-train-00000.jsonl.gz", 2),
        ("placebo-train-00001.jsonl.gz", 2),
        ("mixed-train-00000.jsonl.gz", 1),
    ]
    assert all(c.finished == c.games and c.asks > 0 for c in checked)
    assert [g.seed for g in load(tmp_path, PLACEBO)] == list(PLACEBO.seeds[:4])
    assert [g.seed for g in load(tmp_path, PLACEBO, 3)] == list(PLACEBO.seeds[:3])
    (mixed,) = load(tmp_path, MIXED, 1)
    assert mixed.players == MIXED.players(MIXED.first_seed)
    with pytest.raises(SyntheticError, match="1 fewer games of placebo-train"):
        list(load(tmp_path, PLACEBO, 5))


def test_the_set_in_the_repository_is_the_whole_mix(tmp_path: Path) -> None:
    """docs/synthetic-manifest.json is the manifest ``SET_SHA256`` names, and lists every shard
    of the mix once, in order."""
    docs = Path(__file__).parents[3] / "docs" / "synthetic-manifest.json"
    (tmp_path / MANIFEST).write_bytes(docs.read_bytes())
    checked, named = read_manifest(tmp_path)
    assert named == SET_SHA256
    require_set(tmp_path)
    assert [(c.file, c.part, c.first_seed, c.games) for c in checked] == [
        (s.file, s.part.name, s.seeds[0], len(s.seeds)) for part in PARTS for s in shards(part)
    ]
    assert sum(c.games for c in checked) == 225_000


def test_the_sets_first_placebo_shard_is_made_again_the_same(tmp_path: Path) -> None:
    """The bots, the engine and the mix still make the set: one shard of it, against its
    digest."""
    docs = Path(__file__).parents[3] / "docs" / "synthetic-manifest.json"
    recorded = {c["file"]: c for c in json.loads(docs.read_bytes())["shards"]}
    shard = shards(PLACEBO)[0]
    make_shard(tmp_path, shard)
    assert asdict(check_shard(tmp_path, shard, 250)) == recorded[shard.file]


def test_another_set_is_refused(tmp_path: Path) -> None:
    digest = _set(tmp_path)
    with pytest.raises(SyntheticError, match=f"holds set {digest}, not {SET_SHA256}"):
        require_set(tmp_path)


def test_a_shard_that_is_not_the_manifests_is_not_loaded(tmp_path: Path) -> None:
    _set(tmp_path)
    first, second = (tmp_path / s.file for s in shards(PLACEBO, 4, 2))
    first.write_bytes(second.read_bytes())
    with pytest.raises(SyntheticError, match="not the file the manifest names"):
        next(load(tmp_path, PLACEBO))


def test_another_codes_manifest_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _set(tmp_path)
    monkeypatch.setattr(synthetic_set, "MIX", "fish-mix-v2")
    with pytest.raises(SyntheticError, match="not one this code writes"):
        read_manifest(tmp_path)


def _games(*seeds: int, seats: int | None = None) -> list[dict[str, object]]:
    return [play(PLACEBO.players(seats or seed), seed) for seed in seeds]


@pytest.mark.parametrize(
    ("games", "message"),
    [
        (lambda a, b: _games(b, a), "where 12000000000 belongs"),
        (lambda a, _: _games(a), "1 games, not 2"),
        (lambda a, b: _games(a, b, b + 1), "where None belongs"),
        (lambda a, _: _games(a, a), "where 12000000001 belongs"),
        (lambda a, b: [*_games(a), {**_games(b)[0], "seats": _six_b1()}], "seats other bots"),
        (lambda a, b: [_relabelled(a), *_games(b)], "play it differently"),
    ],
)
def test_a_wrong_shard_is_refused(
    tmp_path: Path, games: Callable[[int, int], list[dict[str, object]]], message: str
) -> None:
    (shard,) = shards(PLACEBO, 2, 2)
    write_games(tmp_path / shard.file, games(*shard.seeds))
    with pytest.raises(SyntheticError, match=message):
        check_shard(tmp_path, shard)


def _six_b1() -> list[dict[str, object]]:
    return [{"agent": "b1-v1", "memory": "full", "k": None}] * 6


def _relabelled(seed: int) -> dict[str, object]:
    """A game six B1s played, said to be six B0s'."""
    b1s = PART["b1-self"].players(PART["b1-self"].first_seed)
    return {**play(b1s, seed), "seats": _games(seed)[0]["seats"]}


def _files(directory: Path) -> dict[str, bytes]:
    own = {"times.jsonl", ".lock"}
    return {p.name: p.read_bytes() for p in directory.iterdir() if p.name not in own}


def test_the_set_is_the_same_for_any_workers_and_after_a_stop(
    script: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    one, two = tmp_path / "one", tmp_path / "two"
    assert script.main(["--out", str(one), "--workers", "1", *SMALL]) == 0
    printed = capsys.readouterr()
    assert "| placebo-train | 4 | 100.00% |" in printed.out
    digest = hashlib.sha256((one / MANIFEST).read_bytes()).hexdigest()
    assert f"8 games; manifest SHA-256 {digest}" in printed.out
    assert "played: 8 of 8 games" in printed.err
    assert "checked: 8 of 8 games" in printed.err

    # Stopped after one shard, with another half written.
    two.mkdir()
    make_shard(two, shards(PLACEBO, 4, 2)[1])
    (two / "placebo-train-00000.jsonl.gz.partial").write_bytes(b"half")
    kept = (two / "placebo-train-00001.jsonl.gz").stat().st_mtime_ns
    assert script.main(["--out", str(two), "--workers", "3", *SMALL]) == 0
    assert "1 of 4 files already made" in capsys.readouterr().err
    assert (two / "placebo-train-00001.jsonl.gz").stat().st_mtime_ns == kept
    assert _files(one) == _files(two)
    assert len((two / "times.jsonl").read_text(encoding="utf-8").splitlines()) == 3


def test_a_bad_file_fails_the_run_and_leaves_no_manifest(
    script: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    args = ["--out", str(tmp_path), "--workers", "2", *SMALL]
    assert script.main(args) == 0
    (tmp_path / "placebo-test-00001.jsonl.gz").write_bytes(b"not gzip")
    assert script.main(args) == 1
    assert "FAILED placebo-test-00001.jsonl.gz: BadGzipFile" in capsys.readouterr().err
    assert not (tmp_path / MANIFEST).exists()


def test_two_runs_cannot_share_a_folder(
    script: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with (tmp_path / ".lock").open("w") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        assert script.main(["--out", str(tmp_path), *SMALL]) == 1
    assert "another run is already making" in capsys.readouterr().err
    assert [p.name for p in tmp_path.iterdir()] == [".lock"]


def test_ctrl_c_stops_it_at_once_and_it_goes_on_from_there(tmp_path: Path) -> None:
    """The real script, interrupted as a terminal does it, with files of a minute or more each
    under way: it must not wait for them."""
    done = shards(PLACEBO, 4, 2)[0]
    make_shard(tmp_path, done)
    script = Path(__file__).parents[3] / "scripts" / "make_synthetic.py"
    args = ["--out", str(tmp_path), "--workers", "2", "--parts", "b2-self"]
    run = subprocess.Popen(
        [sys.executable, str(script), *args],
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    try:
        deadline = time.monotonic() + 60
        while len(list(tmp_path.glob("*.partial"))) < 2:  # both workers are playing
            assert run.poll() is None
            assert time.monotonic() < deadline
            time.sleep(0.1)
        os.killpg(run.pid, signal.SIGINT)
        _, said = run.communicate(timeout=20)
    finally:
        if run.poll() is None:
            os.killpg(run.pid, signal.SIGKILL)
    assert run.returncode == 130
    assert said.splitlines()[-1] == "stopped; run the same command again to go on"
    assert not list(tmp_path.glob("b2-self-*.gz"))
    assert (tmp_path / done.file).exists()


def test_stopping_says_how_to_go_on(
    script: ModuleType,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def stop(*_: object) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(script, "as_completed", stop)
    assert script.main(["--out", str(tmp_path), "--workers", "1", *SMALL]) == 130
    assert "run the same command again" in capsys.readouterr().err
    assert not (tmp_path / MANIFEST).exists()


def test_the_manifest_says_what_made_it(tmp_path: Path) -> None:
    _set(tmp_path)
    data = json.loads((tmp_path / MANIFEST).read_bytes())
    assert {key: data[key] for key in ("synthetic", "mix", "ruleset", "action_encoding")} == {
        "synthetic": "fish-synthetic-v1",
        "mix": "fish-mix-v1",
        "ruleset": "1.2",
        "action_encoding": "fish-actions-v1",
    }
