"""The evening check in the confirmatory procedure (fish_research.confirmatory.evenings; D191)."""

import json
from collections.abc import Hashable
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from fish_research.confirmatory import evenings as ev
from fish_research.confirmatory import procedure
from fish_research.confirmatory.family import FAMILY, Hypothesis
from fish_research.confirmatory.observations import Observations, ObservationsError
from fish_research.confirmatory.procedure import Seating, analyse, from_ss1
from fish_research.ss1.corpus import COHORT, IN_POPULATION, TRAIN, Corpus, generate
from fish_research.ss1.settings import SEATS, TestSetName
from fish_research.ss1x import tolerated as to
from fish_research.ss1x.measuring import MEASURES, training
from fish_research.ss1x.nights import Calendar, Played, Size, Turnout, moved, play
from fish_research.ss1x.ways import base_settings_of

ZERO: dict[TestSetName, tuple[float, float]] = {"cohort": (0.0, 0.0), "thousand": (0.0, 0.0)}
CALENDAR = Calendar((20, 25, 15, 30), (24, 16) * 8, 3)
ROOMY: dict[Hypothesis, float] = {"H1a": 0.9, "H2a": 0.9, "H2c": 0.9}
GROUP = 2
"""A study in which both standard errors can be had for all three."""
type Family = dict[Hypothesis, Observations]
type Names = dict[Hashable, list[Hashable]]


def family(corpus: Corpus, part: int, label: str) -> tuple[Family, Names, list[int]]:
    """One part's observations with names of their own, who sat where, and the places of its
    games."""
    chosen = corpus.game_split == part
    test = replace(corpus, game_split=np.where(chosen, IN_POPULATION, -1)).test_set("in_population")
    found: Family = {}
    for h, question in zip(FAMILY, ("rq1", "rq2", "h2c"), strict=True):
        obs = from_ss1(test, question, fallback=corpus.uses_fallback)  # type: ignore[arg-type]
        found[h] = Observations.of(
            obs.y.tolist(), obs.d.tolist(),
            [f"{label}{obs.game_ids[g]}" for g in obs.game],
            [f"{label}p{obs.player_ids[p]}" for p in obs.player],
            [(f"{label}{obs.game_ids[g]}", float(y), float(d))
             for g, y, d in zip(obs.game_level_game, obs.game_y, obs.game_d, strict=True)],
        )  # fmt: skip
    seats = test.obs_player.reshape(-1, SEATS).tolist()
    names: Names = {f"{label}{g}": [f"{label}p{p}" for p in row] for g, row in enumerate(seats)}
    return found, names, np.flatnonzero(chosen).tolist()


@pytest.fixture(scope="module")
def made() -> tuple[Corpus, Played]:
    return group(GROUP)


def group(k: int) -> tuple[Corpus, Played]:
    settings = base_settings_of((45, 0.5, 0.05)).with_(
        cohort_games=90, other_games=320, thousand_games=1
    )
    played = play(settings, 11, k, CALENDAR, Turnout())
    return generate(settings, 11, k, ZERO, played.tables), played


@pytest.fixture(scope="module")
def study(made: tuple[Corpus, Played]) -> dict[str, object]:
    return studied(made)


def studied(made: tuple[Corpus, Played]) -> dict[str, object]:
    corpus, played = made
    tested, seats, _ = family(corpus, COHORT, "c")
    strong = {
        h: Observations.of(
            (one.y + 9.0 * np.abs(one.d)).tolist(), np.abs(one.d).tolist(),
            [one.game_ids[g] for g in one.game], [one.player_ids[p] for p in one.player],
        )
        for h, one in tested.items()
    }  # fmt: skip
    trained, sat, places = family(corpus, TRAIN, "t")
    evening = {f"t{i}": int(played.evening[g]) for i, g in enumerate(places)}
    return {"strong": strong, "seats": seats, "trained": trained, "sat": sat, "evening": evening}


def checked(study: dict, settled: ev.Settled) -> ev.Evenings:
    return ev.measure_evenings(study["trained"], study["sat"], study["evening"], settled)


def verdicts(study: dict, evenings: ev.Evenings | None) -> procedure.Report:
    return analyse(
        study["strong"], seed=1, h2a_checks=None, seating=Seating(study["seats"]),
        evenings=evenings, se150=1e9, resamples=50,
    )  # fmt: skip


def test_an_effect_beyond_doubt_is_confirmed_only_if_evenings_matter_little(study: dict) -> None:
    fine = verdicts(study, checked(study, ev.Settled(ROOMY, 0.95, True)))
    assert [d.verdict for d in fine.decisions.values()] == ["supported"] * 3
    assert fine.cohort_equivalence is not None
    assert fine.cohort_equivalence.shown
    strict = checked(study, ev.Settled(dict.fromkeys(FAMILY, 1e-6), 0.95, True))
    report = verdicts(study, strict)
    assert report.evenings is strict
    for h in FAMILY:
        decision = report.decisions[h]
        assert (decision.verdict, decision.holm) == ("not confirmed", 1.0)
        assert decision.outside is not None
        assert "of the variance of H1a's score, and at most 0.00%" in decision.outside
        assert decision.result.p < 0.05  # still reported
        assert decision.result.interval95 == fine.decisions[h].result.interval95
    assert report.cohort_equivalence is not None
    assert not report.cohort_equivalence.shown


@pytest.mark.parametrize("h", FAMILY)
def test_any_one_score_blocks_all_three(study: dict, h: Hypothesis) -> None:
    measured = checked(study, ev.Settled(ROOMY, 0.95, True))
    upper = measured.shares[h]
    assert upper is not None
    for most, allowed in ((2.001 * upper.upper, True), (1.999 * upper.upper, False)):
        evenings = replace(measured, settled=ev.Settled({**ROOMY, h: most}, 0.95, True))
        found = {d.verdict for d in verdicts(study, evenings).decisions.values()}
        assert found == ({"supported"} if allowed else {"not confirmed"})
        why = evenings.refusal()
        assert (why is None) == allowed
        assert why is None or f"{h}'s score" in why


@pytest.mark.parametrize(
    ("settled", "why"),
    [
        (ev.Settled(None, 0.95, True), "stand any evening effect"),
        (ev.Settled(ROOMY, None, True), "no interval"),
        (ev.Settled(ROOMY, 0.95, False), "did not keep its errors"),
    ],
)
def test_if_a_simulation_failed_nothing_is_confirmed(
    study: dict, settled: ev.Settled, why: str
) -> None:
    evenings = checked(study, settled)
    assert set(evenings.shares.values()) == {None}  # and nothing is measured
    report = verdicts(study, evenings)
    assert {d.verdict for d in report.decisions.values()} == {"not confirmed"}
    assert why in (report.decisions["H1a"].outside or "")


def test_the_level_of_the_interval_is_the_one_settled(study: dict) -> None:
    low, high = (checked(study, ev.Settled(ROOMY, x, True)).shares for x in (0.95, 0.995))
    for h in FAMILY:
        first, second = low[h], high[h]
        assert first is not None
        assert second is not None
        assert first.upper < second.upper


def test_a_share_that_cannot_be_worked_out_confirms_nothing(study: dict) -> None:
    flat = study["trained"]["H2a"]
    still = Observations.of(  # every score the rate times its denominator: no noise
        flat.d.tolist(), flat.d.tolist(),
        [flat.game_ids[g] for g in flat.game], [flat.player_ids[p] for p in flat.player],
    )  # fmt: skip
    evenings = ev.measure_evenings(
        {**study["trained"], "H2a": still}, study["sat"], study["evening"],
        ev.Settled(ROOMY, 0.95, True),
    )  # fmt: skip
    assert evenings.shares["H2a"] is None
    assert evenings.refusal() == "the evening's share of H2a's score cannot be worked out"
    assert {d.verdict for d in verdicts(study, evenings).decisions.values()} == {"not confirmed"}


def test_faults_stop_the_analysis(study: dict) -> None:
    settled = ev.Settled(ROOMY, 0.95, True)
    fewer = dict(study["evening"])
    fewer.pop("t3")
    with pytest.raises(ObservationsError, match="1 training games have no evening: t3"):
        ev.measure_evenings(study["trained"], study["sat"], fewer, settled)
    unseated = dict(study["sat"])
    unseated.pop("t3")
    with pytest.raises(ObservationsError, match="roster"):
        ev.measure_evenings(study["trained"], unseated, study["evening"], settled)
    with pytest.raises(ValueError, match="need observations for"):
        ev.measure_evenings({"H1a": study["trained"]["H1a"]}, study["sat"], study["evening"],
                            settled)  # fmt: skip
    evenings = checked(study, settled)
    with pytest.raises(ValueError, match="need the seating"):
        analyse(study["strong"], seed=1, h2a_checks=None, seating=None, evenings=evenings)
    with pytest.raises(ValueError, match="games that are tested"):
        analyse(study["trained"], seed=1, h2a_checks=None, seating=Seating(study["sat"]),
                evenings=evenings)  # fmt: skip


def test_it_is_the_condition_that_was_simulated(made: tuple[Corpus, Played]) -> None:
    """The same study by the batch's way and by the procedure's."""
    plain, played = made
    seen = set()
    for size in (0.5,):
        corpus = moved(plain, played, 11, GROUP, Size(size, size), Size(size, size))
        scores, evening = training(corpus, played.evening)
        trained, sat, places = family(corpus, TRAIN, "t")
        when: dict[Hashable, int] = {f"t{i}": int(played.evening[g]) for i, g in enumerate(places)}
        for share in (0.04, 0.6):
            batch = all(ev.small_enough(scores[m], evening, share / 2, 0.975) for m in MEASURES)
            settled = ev.Settled(dict.fromkeys(FAMILY, share), 0.975, True)
            mine = ev.measure_evenings(trained, sat, when, settled).refusal() is None
            assert mine == batch
            seen.add(mine)
    assert seen == {True, False}


def results(folder: Path, **changes: object) -> tuple[Path, Path, Path]:
    """The three results as the scripts write them, with ``changes``."""
    at_one = np.full((12, 3), 0.2) * [0.7, 1.0, 0.95]
    judged = [to.Judged(s, 0.05, 0.95, {}, s <= 0.25) for s in to.SIZES]
    first = to.report(CALENDAR, 0.0588, judged, at_one, at_one)
    shares = first["tolerated share"]
    data = {
        "tolerated": first,
        "interval": {"level": 0.975},
        "whole": {"tolerated share": shares, "level": 0.975, "passes": True},
    }
    for name, change in changes.items():
        data[name] = {**data[name], **change}  # type: ignore[dict-item]
    paths = tuple(folder / f"{name}.json" for name in data)
    for path, one in zip(paths, data.values(), strict=True):
        path.write_text(json.dumps(one))
    return paths  # type: ignore[return-value]


def test_the_rule_is_read_from_the_three_results(tmp_path: Path) -> None:
    found = ev.Settled.read(*results(tmp_path))
    assert found.level == 0.975
    assert found.passed
    assert found.refusal() is None
    assert found.tolerated is not None
    assert found.tolerated["H2a"] == pytest.approx(0.05 / 1.05, abs=1e-5)
    assert found.tolerated["H1a"] < found.tolerated["H2c"] < found.tolerated["H2a"]
    assert not ev.Settled.read(*results(tmp_path, whole={"passes": False})).passed
    with pytest.raises(ValueError, match="another rule"):
        ev.Settled.read(*results(tmp_path, whole={"level": 0.95}))
    paths = results(tmp_path, interval={"level": None})
    paths[2].unlink()  # nothing was left to run
    assert "no interval" in (ev.Settled.read(*paths).refusal() or "")
    paths = results(tmp_path, tolerated={"tolerated size": 0.0})
    paths[2].unlink()
    assert "stand any" in (ev.Settled.read(*paths).refusal() or "")


def test_the_names_of_the_scores_are_the_batches() -> None:
    assert tuple(ev.SCORE_OF[h] for h in FAMILY) == MEASURES


def test_the_private_file_is_read(tmp_path: Path) -> None:
    path = tmp_path / "evenings.csv"
    path.write_text("seed,evening\n5,2\n18446744073709551615,1\n")
    assert ev.read_evenings(path) == {5: 2, 2**64 - 1: 1}
    path.write_text("seed,evening\n5,2\n5,1\n")
    with pytest.raises(ValueError, match="twice"):
        ev.read_evenings(path)
    path.write_text("5,2\n")
    with pytest.raises(ValueError, match="not a file of evenings"):
        ev.read_evenings(path)
