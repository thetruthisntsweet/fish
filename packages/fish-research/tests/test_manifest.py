"""Tests for fish_research.manifest and scripts/check_manifest.py (D144, D146): a manifest
names its export and the deal seeds it used, survives JSON, and fails its check once any of
its games leaves the corpus or when it was not made from the frozen export."""

import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

from fish_research.manifest import (
    MANIFEST,
    ManifestError,
    check,
    make,
    missing,
    read,
    sha256,
    write,
)
from fish_research.splits import load
from fish_rules.corpus import corpus_record
from fish_rules.engine import replay
from fish_rules.playout import random_website_game

ROOT = Path(__file__).resolve().parents[3]
CONSENT = {"version": "v1.0", "us_resident_adult": True, "agrees": True,
           "no_outside_communication": True}  # fmt: skip
TRAIN_SEEDS = (1, 3, 5)  # all three are in train (fish_rules.partition golden vectors)
EXPORTED = date(2027, 2, 17)


def _record(seed: int, number: int) -> dict[str, object]:
    actions, causes, times = random_website_game(seed, 3, 200)
    *_, (state, _) = replay(seed, actions)
    seats = [{"person": f"p{seed}-{n}", "cohort": False, "agent": None, "memory": "human",
              "k": None, "note": "no", "consent": dict(CONSENT)} for n in range(6)]  # fmt: skip
    game = {"id": f"g-{number:06d}", "month": "2027-01",
            "completion": "abandoned" if state.outcome is None else str(state.outcome),
            "matchmaking": "solo", "cohort_table": False, "server_commit": "abc1234",
            "protocol_version": 1, "bot_delays": "uniform-1.5-4s-v1"}  # fmt: skip
    return corpus_record(seed, actions, state, game=game, seats=seats, times=times, causes=causes)


def _export(path: Path, seeds: tuple[int, ...]) -> Path:
    lines = [json.dumps(_record(s, n)) + "\n" for n, s in enumerate(seeds, start=1)]
    path.write_text("".join(lines), encoding="utf-8")
    return path


@pytest.fixture
def made(tmp_path: Path) -> tuple[Path, Path]:
    """A training export, and the manifest of its train games written beside it."""
    export = _export(tmp_path / "corpus-2027-02-17.jsonl", TRAIN_SEEDS)
    manifest = make(export, ["train"], load(export, ["train"]), EXPORTED)
    path = tmp_path / "b3.manifest.json"
    write(manifest, path)
    return export, path


def test_a_manifest_names_its_export_and_seeds(made: tuple[Path, Path]) -> None:
    export, path = made
    manifest = read(path)
    assert manifest.export_name == "corpus-2027-02-17.jsonl"
    assert manifest.export_sha256 == sha256(export)
    assert manifest.exported == EXPORTED
    assert manifest.partition == "fish-partition-v1"
    assert manifest.sets == ("train",)
    assert manifest.seeds == TRAIN_SEEDS
    assert (
        json.loads(path.read_text(encoding="utf-8"))["manifest"] == MANIFEST == "fish-manifest-v1"
    )


def test_a_manifest_is_never_overwritten(made: tuple[Path, Path]) -> None:
    _, path = made
    with pytest.raises(FileExistsError):
        write(read(path), path)


def test_it_passes_while_every_game_is_still_in_the_corpus(made: tuple[Path, Path]) -> None:
    export, path = made
    check(read(path), export)
    check(read(path), export, frozen=sha256(export))


def test_it_fails_once_a_game_is_withdrawn(made: tuple[Path, Path], tmp_path: Path) -> None:
    _, path = made
    later = _export(tmp_path / "corpus-2027-02-24.jsonl", (1, 5))
    assert missing(read(path), later) == (3,)
    with pytest.raises(ManifestError, match="1 of its 3 games"):
        check(read(path), later)


def test_it_fails_unless_made_from_the_frozen_export(made: tuple[Path, Path]) -> None:
    export, path = made
    with pytest.raises(ManifestError, match="development artifact"):
        check(read(path), export, frozen="0" * 64)


def test_it_fails_under_another_partition(made: tuple[Path, Path], tmp_path: Path) -> None:
    export, path = made
    data = json.loads(path.read_text(encoding="utf-8"))
    data["partition"] = "fish-partition-v0"
    other = tmp_path / "other.manifest.json"
    other.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ManifestError, match="partition-v0"):
        check(read(other), export)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("manifest", "fish-manifest-v0"),
        ("sets", ["training"]),
        ("sets", []),
        ("seeds", ["5", "1"]),
        ("seeds", ["1", "1"]),
        ("seeds", ["x"]),
    ],
)
def test_malformed_manifests_are_refused(
    made: tuple[Path, Path], tmp_path: Path, key: str, value: object
) -> None:
    _, path = made
    data = json.loads(path.read_text(encoding="utf-8"))
    data[key] = value
    bad = tmp_path / "bad.manifest.json"
    bad.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ManifestError):
        read(bad)


def test_one_game_one_entry(made: tuple[Path, Path]) -> None:
    export, _ = made
    games = load(export, ["train"])
    with pytest.raises(ManifestError, match="twice"):
        make(export, ["train"], [*games, games[0]], EXPORTED)


def _script(*args: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "check_manifest.py"), *map(str, args)],
        capture_output=True, text=True, check=False,
    )  # fmt: skip


def test_the_script_passes_and_fails(made: tuple[Path, Path], tmp_path: Path) -> None:
    export, path = made
    ok = _script(path, "--export", export, "--frozen", sha256(export))
    assert ok.returncode == 0
    assert ok.stdout.rstrip().endswith("PASS")
    later = _export(tmp_path / "corpus-2027-02-24.jsonl", (1, 5))
    bad = _script(path, "--export", later)
    assert bad.returncode == 1
    assert bad.stdout.startswith("FAIL")
