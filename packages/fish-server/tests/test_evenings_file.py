"""Which corpus games share an evening (fish_server.evenings; D192). Needs
FISH_TEST_DATABASE_URL."""

import importlib.util
import json
import re
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from types import ModuleType

import pytest
from sqlalchemy import Engine, create_engine, pool

from fish_rules.corpus import read_corpus_record
from fish_server.corpus_export import export
from fish_server.evenings import EveningsError, counts, evenings, main
from fish_server.settings import COLLECTION_VAR, database_url


def _games_writer() -> ModuleType:
    path = Path(__file__).with_name("test_corpus_export.py")
    spec = importlib.util.spec_from_file_location("corpus_games_for_evenings", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


written = _games_writer()
eastern = written.eastern


@pytest.fixture
def app(server_env: str) -> Iterator[Engine]:
    engine = create_engine(database_url(), poolclass=pool.NullPool)
    yield engine
    engine.dispose()


def _fill(app: Engine, starts: dict[int, datetime]) -> None:
    with app.begin() as conn:
        for seed, at in starts.items():
            written.add_game(conn, seed, written.table(conn), started=at)


STARTS = {
    21: eastern(12, 13, 20, 0),
    5: eastern(12, 13, 23, 59),
    40: eastern(12, 14, 0, 30),  # past midnight: still the 13th's evening
    7: eastern(12, 14, 5, 59),
    8: eastern(12, 14, 6, 0),  # the next day's
    30: eastern(12, 14, 21, 0),
    9: eastern(2, 15, 0, 30),  # after the last day: not in the corpus
    12: eastern(2, 14, 21, 0),
}


def test_games_are_put_together_by_days_from_6_am_to_6_am(app: Engine) -> None:
    _fill(app, STARTS)
    with app.connect() as conn:
        found = evenings(conn, written.STUDY_DAYS)
    assert list(found) == [5, 7, 8, 12, 21, 30, 40]  # by seed, not by time
    together = {frozenset(s for s in found if found[s] == n) for n in found.values()}
    assert together == {frozenset({21, 5, 40, 7}), frozenset({8, 30}), frozenset({12})}
    assert set(found.values()) == {1, 2, 3}


def test_it_has_exactly_the_exports_games(app: Engine) -> None:
    _fill(app, STARTS)
    with app.begin() as conn:
        gone = written.table(conn)
        written.add_game(conn, 50, gone, started=STARTS[21])
        written.add_game(conn, 51, written.table(conn), started=STARTS[21], ending="abandoned")
        written.withdraw(conn, gone[0])
    with app.connect() as conn:
        found = evenings(conn, written.STUDY_DAYS)
        records, _ = export(conn, written.STUDY_DAYS)
    assert set(found) == {read_corpus_record(r).seed for r in records}


def test_the_numbers_do_not_follow_time(app: Engine) -> None:
    _fill(app, {n: eastern(12, 14 + n, 20, 0) for n in range(5)})
    with app.connect() as conn:
        orders = {tuple(evenings(conn).values()) for _ in range(12)}
    assert len(orders) > 1
    assert all(sorted(order) == [1, 2, 3, 4, 5] for order in orders)


def test_two_games_with_one_seed_are_refused(app: Engine) -> None:
    _fill(app, {3: eastern(12, 14, 20, 0)})
    _fill(app, {3: eastern(12, 15, 20, 0)})
    with app.connect() as conn, pytest.raises(EveningsError, match="seed 3"):
        evenings(conn)


def test_the_command_writes_seeds_and_numbers_and_nothing_else(
    app: Engine,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _fill(app, STARTS)
    monkeypatch.setenv(COLLECTION_VAR, "2026-12-13/2027-02-14")
    out = tmp_path / "evenings.csv"
    assert main(["--out", str(out)]) == 0
    text = out.read_text()
    assert re.fullmatch(r"seed,evening\n(\d+,[123]\n){7}", text)
    assert out.stat().st_mode & 0o077 == 0  # for its owner alone
    printed = capsys.readouterr().out
    assert "games: 7\nevenings: 3\n" in printed
    assert "2026" not in printed
    with pytest.raises(SystemExit):
        main(["--out", str(out)])
    assert out.read_text() == text


def test_the_command_leaves_no_file_when_it_refuses(
    app: Engine, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _fill(app, {3: eastern(12, 14, 20, 0)})
    _fill(app, {3: eastern(12, 15, 20, 0)})
    assert main(["--out", str(tmp_path / "evenings.csv")]) == 1
    assert "FAIL" in capsys.readouterr().err
    assert not list(tmp_path.iterdir())


def _play(app: Engine) -> None:
    """Three evenings: both groups on the first two, the held-out group alone on the third. And
    games that do not count."""
    first, second, third = (eastern(12, n, 20, 0) for n in (20, 27, 30))
    with app.begin() as conn:
        ours = [written.add_person(conn, cohort=True) for _ in range(6)]
        rest = written.table(conn)
        seed = iter(range(100, 200))
        for start, held_out, others in ((first, 1, 4), (second, 2, 1), (third, 3, 0)):
            for _ in range(held_out):
                written.add_game(conn, next(seed), ours, started=start, cohort_table=True)
            for _ in range(others):
                written.add_game(conn, next(seed), rest, started=start)
        written.add_game(conn, next(seed), rest, started=first, notes={1: "yes"})
        written.add_game(conn, next(seed), rest, started=first, ending="abandoned")
        written.add_game(conn, next(seed), [*rest[:5], ours[0]], started=first, matchmaking="group")
        written.add_game(conn, next(seed), rest, started=eastern(12, 9, 20, 0))
        written.add_game(conn, next(seed), rest, started=eastern(12, 28, 2, 0))  # the second's


def test_the_counts_are_of_primary_games_by_group(app: Engine) -> None:
    _play(app)
    with app.connect() as conn:
        found = counts(conn, "v1.0", written.STUDY_DAYS)
    assert found == {"cohort": [2, 1, 3], "others": [2, 4], "shared": 2}


def test_the_command_prints_the_counts_alone(
    app: Engine, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _play(app)
    monkeypatch.setenv(COLLECTION_VAR, "2026-12-13/2027-02-14")
    assert main(["--counts"]) == 0
    printed = capsys.readouterr().out
    assert json.loads(printed) == {"cohort": [2, 1, 3], "others": [2, 4], "shared": 2}
    assert printed.count("\n") == 1
    with pytest.raises(SystemExit):
        main([])
