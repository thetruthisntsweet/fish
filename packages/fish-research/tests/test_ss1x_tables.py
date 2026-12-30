"""Players who affect the others at their table (fish_research.ss1x.tables, ss1.model.others)."""

import itertools
from dataclasses import fields
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

from fish_research.confirmatory.family import FAMILY
from fish_research.ss1.corpus import generate
from fish_research.ss1.model import draw_pairs, draw_teams, others
from fish_research.ss1.settings import Settings
from fish_research.ss1.truth import population_truths
from fish_research.ss1x import tables as st
from fish_research.ss1x.grid import root

ROOT = 20261229


def by_hand(kind: str, u: list, table: list[int], team: list[int], pairs: list) -> list:
    """``others`` for one table, from its words, seat by seat."""

    def mean(seats: list[int]):
        return sum(u[table[j]] for j in seats) / len(seats)

    found = []
    for i in range(6):
        mates = [j for j in range(6) if j != i and team[j] == team[i]]
        against = [j for j in range(6) if team[j] != team[i]]
        if kind == "table":
            found.append(mean(mates + against))
        elif kind == "teammates":
            found.append(mean(mates))
        elif kind == "opponents":
            found.append(mean(against))
        elif kind == "opposite":
            found.append(mean(mates) - mean(against))
        else:
            found.append(sum(pairs[table[i]][table[j]] for j in range(6) if j != i) / 5)
    return found


@pytest.mark.parametrize("kind", st.KINDS)
def test_what_the_others_add(kind) -> None:
    rng = np.random.default_rng(3)
    u = rng.standard_normal(9)
    seats = np.array([rng.permutation(9)[:6] for _ in range(20)])
    teams = draw_teams(20, rng)
    pairs = draw_pairs(9, np.ones(9), rng)
    found = others(kind, u, seats, teams, pairs)
    for g in range(20):
        expected = by_hand(kind, u.tolist(), seats[g].tolist(), teams[g].tolist(), pairs.tolist())
        np.testing.assert_allclose(found[g], expected, atol=1e-12)


def test_teams_are_three_and_three_and_do_not_follow_the_order_drawn() -> None:
    teams = draw_teams(20_000, np.random.default_rng(1))
    assert set(np.unique(teams)) == {0, 1}
    assert (teams.sum(axis=1) == 3).all()
    # seats 0, 1 and 2 are the first drawn, so the most active: together 1 time in 10
    first = teams[:, :3]
    together = (first.sum(axis=1) % 3 == 0).mean()
    assert together == pytest.approx(0.1, abs=0.01)


def test_pairs_are_symmetric_and_sized_like_a_trait() -> None:
    pairs = draw_pairs(400, np.full(400, 2.0), np.random.default_rng(1))
    np.testing.assert_array_equal(pairs, pairs.T)
    assert not np.diag(pairs).any()
    assert pairs[np.triu_indices(400, 1)].std() == pytest.approx(2.0, rel=0.02)
    with pytest.raises(ValueError, match="pairs"):
        others("pairs", np.ones(6), np.arange(6)[None], np.zeros((1, 6), np.int64), None)


def _arrays(settings: Settings) -> dict[str, np.ndarray]:
    corpus = generate(settings, ROOT, 2)
    return {
        f.name: getattr(corpus, f.name) for f in fields(corpus)
        if isinstance(getattr(corpus, f.name), np.ndarray)
    }  # fmt: skip


@pytest.mark.parametrize("kind", st.KINDS)
def test_only_gains_and_leakage_move(kind) -> None:
    base = Settings(rho=0.1, b2_leak=0.2)
    plain = _arrays(base)
    same = _arrays(base.with_(influence_kind=kind))
    moved = _arrays(base.with_(influence_kind=kind, influence=0.5))
    for name, value in plain.items():
        np.testing.assert_array_equal(value, same[name], err_msg=name)
        if name in ("obs_gain", "obs_leak"):
            assert not np.array_equal(value, moved[name])
        elif name not in ("exposure",):
            np.testing.assert_array_equal(value, moved[name], err_msg=name)


def test_the_whole_table_adds_what_its_words_say_to_the_leakage() -> None:
    """The leakage gained is the coefficient, times the others' mean trait, times the actions."""
    base = Settings(rho=0.1, b2_leak=0.2)
    plain = generate(base, ROOT, 2)
    moved = generate(base.with_(influence=0.5), ROOT, 2)
    at = plain.players.u2[plain.tables]
    mean = (at.sum(axis=1, keepdims=True) - at) / 5
    np.testing.assert_allclose(
        moved.obs_leak - plain.obs_leak, 0.5 * mean.ravel() * plain.obs_actions, atol=1e-9
    )


def test_the_nulls_are_null() -> None:
    chosen = st.cases()
    assert len(chosen) == 756
    assert len({c.name for c in chosen}) == 756
    for case in chosen[::7]:
        assert set(st.truths(case.settings).values()) == {0.0}
        exact = population_truths(case.settings, ROOT)["cohort"]
        assert exact == (0.0, 0.0)
        assert case.settings.cohort_players == case.players
        assert case.settings.cohort_games == 150
    with pytest.raises(ValueError, match="independent"):
        st.truths(chosen[0].settings.with_(informative=0.3))


def _variances(kind: str, c: Fraction, seats: list[list[int]], team: list[int], n: int):
    """For scores that are habits alone (one's own plus ``c`` times the others'), each of variance
    1, and denominators of 1: the exact variance of their mean, and what clustering by the actor
    and the game expects of it, before small-sample factors and centring."""
    rows = [(g, i) for g in range(len(seats)) for i in range(6)]
    weights = []
    for p in range(n):
        unit = [Fraction(int(q == p)) for q in range(n)]
        added = [by_hand(kind, unit, seat, team, []) for seat in seats]
        weights.append([unit[seats[g][i]] + c * added[g][i] for g, i in rows])
    size = Fraction(len(rows)) ** 2
    true = sum(sum(w) ** 2 for w in weights) / size

    def related(a: tuple[int, int], b: tuple[int, int]) -> bool:
        return a[0] == b[0] or seats[a[0]][a[1]] == seats[b[0]][b[1]]

    seen = sum(
        w[a] * w[b] for w in weights
        for a, b in itertools.product(range(len(rows)), repeat=2) if related(rows[a], rows[b])
    ) / size  # fmt: skip
    return true, seen


def test_exactly_what_the_registered_clusters_miss() -> None:
    """Three games among seven people, in fractions. With no influence the clusters see every
    relation there is. With influence the true variance grows by (1 + c)² and they miss part."""
    seats = [[0, 1, 2, 3, 4, 5], [6, 0, 1, 2, 3, 4], [5, 6, 0, 1, 2, 3]]
    team = [0, 0, 0, 1, 1, 1]
    none, seen = _variances("table", Fraction(0), seats, team, 7)
    assert none == seen
    half = Fraction(1, 2)
    for kind in ("table", "teammates", "opponents"):
        true, seen = _variances(kind, half, seats, team, 7)
        assert true == none * (1 + half) ** 2
        assert seen < true
    # Teammates raise it and opponents lower it by as much: the total does not move at all.
    true, _ = _variances("opposite", half, seats, team, 7)
    assert true == none


def test_a_run_saves_resumes_and_sums_up(tmp_path: Path) -> None:
    chosen = [st.Case(29, 1.0, 0.1, "table", 0.0), st.Case(29, 1.0, 0.1, "table", 1.0)]
    first = st.run_chunk(chosen[1], 1, 0, 3, tmp_path)
    data = np.load(first)
    assert data.shape == (3, 3, len(st.COLUMNS))
    again = np.stack([st.replicate(chosen[1].settings, root(st.BATCH), k) for k in range(3)])
    np.testing.assert_array_equal(data, again)
    assert list(st.tasks(chosen, 3, tmp_path)) == [(0, 0, 3)]
    found = st.summary(st.load(tmp_path, 1))
    assert found["replications"] == 3
    assert set(found) >= {f"spread {h}" for h in FAMILY}
    assert len(st.load(tmp_path, 0)) == 0


def test_the_summary_by_hand() -> None:
    data = np.zeros((4, 3, len(st.COLUMNS)))
    data[:, :, 2] = 1  # covered
    data[:, :, 3] = np.array([-1.0, 1.0, -1.0, 1.0])[:, None]
    data[:, :, 4] = 1.0
    data[0, 0, 0] = data[0, 0, 1] = 1  # one rejection, supported, of H1a
    data[1, 2, 2] = 0
    found = st.summary(data)
    assert found["error H1a"] == found["family-wise error"] == 0.25
    assert found["spread H2a"] == pytest.approx(np.sqrt(4 / 3))
    assert st.worst(found) == (0.25, 0.75)
