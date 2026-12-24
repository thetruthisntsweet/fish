"""Every stored game at the one step where it leaves the analysis (fish_server.left_out; MMA9,
docs/selection.md): each game once, the export's and the records' own counts, by game set. The
database tests are skipped without FISH_TEST_DATABASE_URL."""

import importlib.util
import json
import uuid
from collections import Counter
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from types import ModuleType

import pytest
from sqlalchemy import Engine, create_engine, insert, pool

from fish_rules.corpus import analysis_flags, read_corpus_record
from fish_rules.partition import GAME_SETS, game_set, split_of
from fish_server import db
from fish_server.corpus_export import Standing, export
from fish_server.left_out import (
    AFTER_CORPUS,
    BEFORE_CORPUS,
    STEPS,
    LeftOut,
    PlayerCounts,
    as_json,
    count,
    lines,
    main,
    step_of,
)
from fish_server.settings import COLLECTION_VAR, CONSENT_VERSION_VAR, database_url
from fish_server.stats import LEFT_OUT, Game


def _games_writer() -> ModuleType:
    path = Path(__file__).with_name("test_corpus_export.py")
    spec = importlib.util.spec_from_file_location("corpus_games", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


written = _games_writer()


def game(
    standing: Standing = "exported",
    *,
    finished: bool = True,
    solo: bool = True,
    bot: bool = False,
    note_yes: bool = False,
) -> Game:
    return Game(uuid.uuid4(), date(2026, 12, 13), standing, False, bot, None,
                finished=finished, solo=solo, note_yes=note_yes)  # fmt: skip


def test_every_reason_the_export_has_is_a_step() -> None:
    renamed = {"abandoned": {"everyone_left", "server_stopped"}}
    expected = {"not_ended"}.union(*(renamed.get(reason, {reason}) for reason in LEFT_OUT))
    assert set(BEFORE_CORPUS) == expected


def test_a_game_is_counted_at_the_first_step_it_fails() -> None:
    everything = game(finished=False, solo=False, bot=True, note_yes=True)
    assert step_of(everything, everyone_left=False) == "unfinished"
    assert step_of(game(solo=False, bot=True, note_yes=True), everyone_left=False) == "room"
    assert step_of(game(bot=True, note_yes=True), everyone_left=False) == "bot"
    assert step_of(game(note_yes=True), everyone_left=False) == "note_yes"
    assert step_of(game(), everyone_left=False) == "primary"
    assert step_of(game("withdrawn", bot=True), everyone_left=True) == "withdrawn"
    assert step_of(game("abandoned"), everyone_left=True) == "everyone_left"
    assert step_of(game("abandoned"), everyone_left=False) == "server_stopped"


def test_the_primary_step_is_the_primary_set() -> None:
    for bits in range(16):
        g = game(finished=bool(bits & 1), solo=bool(bits & 2), bot=bool(bits & 4),
                 note_yes=bool(bits & 8))  # fmt: skip
        assert (step_of(g, everyone_left=False) == "primary") == g.primary


def test_the_table_adds_up_and_hides_reasons_that_never_happened() -> None:
    games = {name: Counter[str]() for name in GAME_SETS}
    games["train"].update(primary=7, bot=2, everyone_left=1)
    games["cohort-test"].update(primary=3, withdrawn=2)
    people = {"group 1": PlayerCounts(50, 40, 38, 30, 1), "group 2": PlayerCounts(9, 8, 7, 6, 2)}
    found = LeftOut(games, Counter({"train": 4}), people)  # type: ignore[arg-type]
    text = lines(found)
    assert text[0].split() == ["Games", *GAME_SETS, "all"]
    assert text[1].split() == ["stored", "10", "0", "0", "5", "0", "15"]
    assert text[2].split()[-6:] == ["1", "0", "0", "0", "0", "1"]
    assert "everyone left" in text[2]
    assert text[3].split()[-6:] == ["0", "0", "0", "2", "0", "2"]
    assert text[4].split() == ["in", "the", "corpus", "9", "0", "0", "3", "0", "12"]
    assert text[9].split() == ["primary", "set", "7", "0", "0", "3", "0", "10"]
    assert text[10].split()[-6:] == ["4", "0", "0", "0", "0", "4"]
    assert text[-1].split() == ["withdrew", "1", "2", "3"]
    assert "ruleset" not in "\n".join(text)


@pytest.fixture
def app(server_env: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    monkeypatch.delenv(CONSENT_VERSION_VAR, raising=False)
    engine = create_engine(database_url(), poolclass=pool.NullPool)
    yield engine
    engine.dispose()


def _handover(seat: int) -> dict[str, object]:
    return {"type": "handover", "after": 3, "at_us": 1, "seat": seat, "reason": "disconnect",
            "agent": "b1-v1", "memory": "last-k", "k": 8}  # fmt: skip


def _fill(app: Engine) -> None:
    """Games at every step the website can reach, in several game sets."""
    days = written.STUDY_DAYS[0]
    assert days == date(2026, 12, 13)
    start = written.eastern(12, 13, 21, 0)
    with app.begin() as conn:

        def add(seed: int, seats: object, **options: object) -> uuid.UUID:
            options.setdefault("started", start)
            game_id, _ = written.add_game(conn, seed, seats, **options)
            return game_id

        regulars = written.table(conn)
        ours = [written.add_person(conn, cohort=True) for _ in range(6)]
        add(1, regulars, notes=dict.fromkeys(range(6), "no"))  # train, primary, all answered
        add(0, regulars)  # validation, primary, nobody answered
        add(10, written.table(conn))  # test, primary
        add(18, ours, cohort_table=True)  # group 2, primary
        add(19, ours, cohort_table=True, log=[_handover(2)])  # group 2, a bot
        add(2, [*written.table(conn)[:5], ours[0]], matchmaking="group")  # mixed room
        add(3, written.table(conn), notes={1: "yes"})
        add(5, regulars, ending=None)
        add(6, regulars, ending="abandoned", log=[_handover(n) for n in range(6)])
        add(7, regulars, ending="abandoned", log=[_handover(1)] * 6)
        add(8, regulars, started=written.eastern(12, 9, 20, 0))
        faulty = add(9, regulars)
        conn.execute(
            insert(db.game_exclusions).values(game_id=faulty, reason="a fault, for the test")
        )
        gone = written.table(conn)
        add(11, gone)
        add(12, gone, ending="abandoned")  # fails earlier than the withdrawal
        written.withdraw(conn, gone[0])
        late = written.add_person(conn, consented=False)
        add(13, [*written.table(conn)[:5], late])
        written.add_person(conn)  # signed up, never played


def test_the_counts_are_the_exports_and_the_records_own(app: Engine) -> None:
    _fill(app)
    with app.connect() as conn:
        found = count(conn, "v1.0", written.STUDY_DAYS)
        records, summary = export(conn, written.STUDY_DAYS)
    assert found.total(*STEPS) == summary.games == 15
    assert found.total(*AFTER_CORPUS, "primary") == summary.exported
    assert found.total("everyone_left", "server_stopped") == summary.abandoned == 3
    for reason in ("not_ended", "other_ruleset", "outside_collection", "excluded", "no_person",
                   "withdrawn", "unconsented"):  # fmt: skip
        assert found.total(reason) == getattr(summary, reason), reason
    assert (found.total("everyone_left"), found.total("server_stopped")) == (1, 2)
    # by game set, as the records give them
    games = [read_corpus_record(r) for r in records]
    for name in GAME_SETS:
        mine = [analysis_flags(g) for g in games if game_set(g) == name]
        assert sum(found.games[name][s] for s in (*AFTER_CORPUS, "primary")) == len(mine)
        assert found.games[name]["primary"] == sum(f.primary for f in mine)
        assert found.note_missing[name] == sum(f.primary and f.note_missing for f in mine)
    assert found.games["mixed"]["room"] == 1
    assert found.games["cohort-test"] == Counter(primary=1, bot=1)
    assert found.games[split_of(3)]["note_yes"] == 1
    assert found.games[split_of(11)]["withdrawn"] == 1  # left-out games are split too
    assert found.note_missing["train"] == found.games["train"]["primary"] - 1


def test_a_game_stopped_at_1000_asks_is_in_the_corpus_but_not_primary(app: Engine) -> None:
    with app.begin() as conn:  # only its ending says so: the game itself was a short one
        written.add_game(conn, 4, written.table(conn), ending="unfinished")
    with app.connect() as conn:
        found = count(conn, "v1.0")
    assert found.games[split_of(4)] == Counter(unfinished=1)
    assert found.people["group 1"] == PlayerCounts(6, 6, 6, 0, 0)


def test_people_are_counted_by_how_far_their_games_got(app: Engine) -> None:
    _fill(app)
    with app.connect() as conn:
        found = count(conn, "v1.0", written.STUDY_DAYS)
    # group 1: regulars 6, test 6, room 6 made (5 seated), note 6, withdrew 6, unconsented 6
    # made (5 seated) and the late one, one who never played
    assert found.people["group 1"] == PlayerCounts(
        signed_up=38, played=35, in_corpus=23, in_primary=12, withdrawn=1
    )
    assert found.people["group 2"] == PlayerCounts(6, 6, 6, 6, 0)


def test_the_command_prints_counts_and_writes_them(
    app: Engine,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _fill(app)
    monkeypatch.setenv(COLLECTION_VAR, "2026-12-13/2027-02-14")
    out = tmp_path / "left-out.json"
    engine = create_engine(database_url(), poolclass=pool.NullPool)
    assert main(["--json", str(out)], engine) == 0
    printed = capsys.readouterr().out
    assert "- abandoned: everyone left" in printed
    assert "@" not in printed
    with app.connect() as conn:
        assert json.loads(out.read_text()) == as_json(count(conn, "v1.0", written.STUDY_DAYS))
    assert "- outside collection" in printed
