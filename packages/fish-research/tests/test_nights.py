"""Simulated games played on evenings (fish_research.ss1x.nights)."""

from dataclasses import replace

import numpy as np
import pytest

from fish_research.confirmatory import evenings as ev
from fish_research.confirmatory.shared import Tables
from fish_research.ss1.corpus import (
    COHORT,
    THOUSAND,
    TRAIN,
    VALIDATION,
    Corpus,
    generate,
    streams,
)
from fish_research.ss1.model import scales, seat
from fish_research.ss1.settings import PARTICIPATION, SEATS, Settings, TestSetName
from fish_research.ss1x import nights as ni
from fish_research.ss1x.agreement import Case, under
from fish_research.ss1x.ways import base_settings_of

ZERO: dict[TestSetName, tuple[float, float]] = {"cohort": (0.0, 0.0), "thousand": (0.0, 0.0)}
CALENDAR = ni.Calendar((30, 10, 15, 5, 20), (40, 60, 20, 90, 50, 40), 3)


def setting(calendar: ni.Calendar = CALENDAR, **changes: object) -> Settings:
    return base_settings_of((29, 1.0, 0.05)).with_(
        cohort_games=sum(calendar.cohort), other_games=sum(calendar.others), thousand_games=12,
        split=(0.7, 0.15, 0.15), **changes,
    )  # fmt: skip


def made(k: int = 0, turnout: ni.Turnout | None = None, **changes: object
         ) -> tuple[Corpus, ni.Played]:  # fmt: skip
    s = setting(**changes)  # type: ignore[arg-type]
    played = ni.play(s, 7, k, CALENDAR, turnout or ni.Turnout())
    return generate(s, 7, k, ZERO, played.tables), played


def test_each_pool_plays_its_calendar() -> None:
    corpus, played = made()
    cohort = corpus.game_split == COHORT
    extra = corpus.game_split == THOUSAND
    others = ~cohort & ~extra
    assert np.bincount(played.evening[cohort]).tolist() == [30, 10, 15, 5, 20]
    assert np.bincount(played.evening[others]).tolist() == [40, 60, 20, 0, 0, 90, 50, 40]
    assert (played.evening[extra] == ni.NO_EVENING).all()
    assert CALENDAR.evenings == 8
    assert corpus.players.cohort[corpus.tables[cohort]].all()
    assert not corpus.players.cohort[corpus.tables[~cohort]].any()
    assert (np.diff(np.sort(corpus.tables, axis=1), axis=1) > 0).all()
    assert np.count_nonzero(corpus.game_split == TRAIN) == 210


def test_people_come_to_some_evenings_and_not_to_others() -> None:
    rng = np.random.default_rng(3)
    z = rng.standard_normal(400)
    even = ni.coming(z, 300, ni.Turnout(0.3), rng)
    assert even.mean() == pytest.approx(0.3, abs=0.01)
    assert abs(np.corrcoef(even.mean(axis=0), z)[0, 1]) < 0.15
    uneven = ni.coming(z, 300, ni.Turnout(0.3, uneven=1.0), rng)
    assert uneven.mean() == pytest.approx(0.3, abs=0.04)
    assert np.corrcoef(uneven.mean(axis=0), z)[0, 1] > 0.9


def test_partners_come_together() -> None:
    def closest(together: float) -> np.ndarray:
        """How alike each person's evenings are to those of whoever is most like them."""
        rng = np.random.default_rng(4)
        came = ni.coming(np.zeros(20), 2000, ni.Turnout(0.5, together=together), rng)
        alike = np.corrcoef(came.T.astype(float)) - np.eye(20)
        return alike.max(axis=0)

    assert closest(0.0).max() < 0.15
    assert closest(0.8).min() > 0.5
    assert closest(1.0).min() == pytest.approx(1.0)


def test_there_are_always_six() -> None:
    came = ni.coming(np.zeros(8), 500, ni.Turnout(0.1), np.random.default_rng(5))
    assert came.sum(axis=1).min() == SEATS


def test_people_of_one_evening_meet_more_often() -> None:
    """A table on an evening comes from those who came."""
    _, played = made(turnout=ni.Turnout(0.3))
    for n in range(5):
        assert len(np.unique(played.tables[:80][played.evening[:80] == n])) <= 16


def test_those_who_play_much_sit_more_often() -> None:
    corpus, played = made()
    ours = np.flatnonzero(corpus.players.cohort)
    sat = np.bincount(played.tables[:80].ravel(), minlength=len(corpus.players.z))[ours]
    assert np.corrcoef(sat, corpus.players.z[ours])[0, 1] > 0.5


def test_given_tables_change_nothing_else() -> None:
    """Tables drawn as ``generate`` draws them give its corpus, up to the split of the others."""
    s = setting()
    plain = generate(s, 7, 1, ZERO)
    again = generate(s, 7, 1, ZERO, plain.tables)
    for name in ("tables", "counts", "obs_gain", "obs_leak", "game_gain", "obs_b2"):
        assert np.array_equal(getattr(plain, name), getattr(again, name)), name
    assert np.array_equal(plain.players.cohort, again.players.cohort)
    with pytest.raises(ValueError, match="not this setting's games"):
        generate(s, 7, 1, ZERO, plain.tables[:-1])


def test_without_an_effect_nothing_moves() -> None:
    corpus, played = made()
    same = ni.moved(corpus, played, 7, 0, ni.Size(), ni.Size())
    for name in ("obs_gain", "game_gain", "obs_leak", "obs_b2", "exposure"):
        assert np.allclose(getattr(same, name), getattr(corpus, name), rtol=1e-12), name
    assert same.r_val == pytest.approx(corpus.r_val)
    assert same.r_val_se == pytest.approx(corpus.r_val_se)


def effects(corpus: Corpus, moved: Corpus) -> dict[str, np.ndarray]:
    """Each game's effect, worked out from what was added to its scores."""
    s = corpus.settings
    size = (corpus.counts @ np.abs(s.gain_weights())).reshape(-1, SEATS)
    actions = corpus.obs_actions.reshape(-1, SEATS)
    assert corpus.obs_b2 is not None
    assert moved.obs_b2 is not None
    found = {
        "gain": (moved.obs_gain - corpus.obs_gain).reshape(-1, SEATS) / size,
        "leak": (moved.obs_leak - corpus.obs_leak).reshape(-1, SEATS) / actions,
        "b2": (moved.obs_b2 - corpus.obs_b2).reshape(-1, SEATS) / actions,
    }
    assert all(np.allclose(x, x[:, :1], atol=1e-12) for x in found.values())
    return {name: x[:, 0] for name, x in found.items()}


def test_an_evening_moves_all_its_scores_alike() -> None:
    corpus, played = made()
    big = ni.Size(1.0, 1.0, 1.0)
    found = effects(corpus, ni.moved(corpus, played, 7, 0, big, big))
    for values in found.values():
        for n in range(8):
            assert np.ptp(values[played.evening == n]) < 1e-12  # both pools, if they share it
        assert len(np.unique(values[played.evening >= 0].round(9))) == 8
        assert (values[played.evening == ni.NO_EVENING] == 0).all()
    assert not np.allclose(found["leak"], found["b2"])  # people's own, and the positions'


def test_pools_can_have_effects_of_their_own() -> None:
    corpus, played = made()
    found = effects(corpus, ni.moved(corpus, played, 7, 0, ni.Size(1.0), ni.Size(4.0),
                                     one_effect=False))["gain"]  # fmt: skip
    one = effects(corpus, ni.moved(corpus, played, 7, 0, ni.Size(1.0), ni.Size(4.0)))["gain"]
    cohort = corpus.game_split == COHORT
    for n in range(3):
        here = played.evening == n
        assert one[here & ~cohort][0] == pytest.approx(2 * one[here & cohort][0])
        assert found[here & ~cohort][0] != pytest.approx(2 * found[here & cohort][0])
    assert np.allclose(found[~cohort], one[~cohort])  # the training games are the same in both


def test_the_size_is_a_multiple_of_the_games_variance() -> None:
    corpus, played = made()
    sd = scales(corpus.settings)
    squares = {"gain": [], "leak": [], "b2": []}
    for k in range(400):
        # The effects' draws alone: the same corpus under many numbers.
        found = effects(corpus, ni.moved(corpus, played, 7, k, ni.Size(0.5, 0.25, 2.0), ni.Size()))
        for name, values in found.items():
            squares[name] += [values[played.evening == n][0] ** 2 for n in range(5)]
            assert (values[corpus.game_split == TRAIN] == 0).all()
    assert np.mean(squares["gain"]) == pytest.approx(0.5 * sd.game_rq1**2, rel=0.1)
    assert np.mean(squares["leak"]) == pytest.approx(2.25 * sd.game_rq2**2, rel=0.1)
    assert np.mean(squares["b2"]) == pytest.approx(2.0 * sd.game_rq2**2, rel=0.1)


def test_the_part_no_player_carries_moves_as_the_games_effect_moves_it() -> None:
    """Without noise a game's own gain is the rate times its size, which gives that size."""
    still, played = made(noise=False)
    corpus = replace(still, settings=setting())
    moved = ni.moved(corpus, played, 7, 0, ni.Size(1.0), ni.Size(1.0))
    others = (corpus.game_split == TRAIN) | (corpus.game_split == VALIDATION)
    size = np.abs(still.game_gain[others] / still.settings.mu)
    by_game = (moved.game_gain - corpus.game_gain)[others] / size
    assert np.allclose(by_game, effects(corpus, moved)["gain"][others])


def test_the_validation_estimates_are_those_of_the_moved_scores() -> None:
    corpus, played = made()
    moved = ni.moved(corpus, played, 7, 0, ni.Size(), ni.Size(3.0))
    chosen = corpus.game_split == VALIDATION
    rows = np.repeat(chosen, SEATS)
    total = moved.obs_gain[rows].sum() + moved.game_gain[chosen].sum()
    assert moved.r_val == pytest.approx(total / corpus.game_cards[chosen].sum())
    by_kind = (moved.counts[rows] @ moved.exposure).sum()
    assert by_kind == pytest.approx(moved.obs_gain[rows].sum())
    assert moved.r_val != pytest.approx(corpus.r_val)


def test_it_goes_with_players_who_influence_each_other() -> None:
    """Influence first and the evening after gives both additions."""
    corpus, played = made(turnout=ni.Turnout(together=0.8))
    case = Case((("pairs", 3.0), ("teammates", 2.0)))
    size = ni.Size(1.0, 1.0)
    alone = ni.moved(corpus, played, 7, 0, size, size)
    influenced = under(corpus, 7, 0, case)
    both = ni.moved(influenced, played, 7, 0, size, size)
    for name in ("obs_gain", "obs_leak", "exposure"):
        apart = getattr(alone, name) + getattr(influenced, name) - getattr(corpus, name)
        assert np.allclose(getattr(both, name), apart), name


@pytest.mark.statistical
def test_the_measurement_finds_the_evening_of_leakage() -> None:
    """Many evenings: the share is near what the setting makes it at an average size."""
    calendar = ni.Calendar((20,), (5,) * 200, 0)
    s = setting(calendar)
    expected = 0.2 / (1 / 0.95 + 0.2)  # the game's share 0.2, habits 0.05 of the rest
    found = []
    for k in range(3):
        played = ni.play(s, 9, k, calendar, ni.Turnout())
        corpus = generate(s, 9, k, ZERO, played.tables)
        corpus = ni.moved(corpus, played, 9, k, ni.Size(), ni.Size(leak=1.0))
        chosen = corpus.game_split == TRAIN
        rows = np.repeat(chosen, SEATS)
        t = Tables(corpus.obs_leak[rows].reshape(-1, SEATS),
                   corpus.obs_actions[rows].reshape(-1, SEATS), corpus.tables[chosen])  # fmt: skip
        found.append(ev.measure(t, played.evening[chosen]).estimate)
    assert np.mean(found) == pytest.approx(expected, abs=0.03)


def test_faults_are_refused() -> None:
    corpus, played = made()
    with pytest.raises(ValueError, match="not the setting's"):
        ni.play(corpus.settings, 7, 0, ni.Calendar((5,), (300,), 0), ni.Turnout())
    with pytest.raises(ValueError, match="more evenings"):
        ni.Calendar((5,), (3, 4), 2)
    with pytest.raises(ValueError, match="each evening a game"):
        ni.Calendar((5, 0), (3, 4), 1)
    with pytest.raises(ValueError, match="between 0 and 1"):
        ni.Turnout(1.0)
    with pytest.raises(ValueError, match="not negative"):
        ni.Size(-0.1)
    other = replace(played, tables=played.tables[::-1])
    with pytest.raises(ValueError, match="not made from these tables"):
        ni.moved(corpus, other, 7, 0, ni.Size(), ni.Size())


def test_a_group_is_the_same_each_time() -> None:
    first, second = made(k=4), made(k=4)
    assert np.array_equal(first[1].tables, second[1].tables)
    assert np.array_equal(first[0].obs_gain, second[0].obs_gain)
    assert not np.array_equal(first[1].tables, made(k=5)[1].tables)
    cohort = first[0].players.cohort
    drawn = streams(7, 4)[PARTICIPATION].permutation(len(cohort))[: cohort.sum()]
    assert set(np.flatnonzero(cohort)) == set(drawn)
    assert seat(np.ones(6), 1, np.random.default_rng(0)).shape == (1, SEATS)
