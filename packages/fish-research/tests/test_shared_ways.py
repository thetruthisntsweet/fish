"""The other ways of getting the standard error (fish_research.confirmatory.shared) and the
rule that chooses between them (fish_research.ss1x.ways; SS1 Shared Tables Plan, 4 and 5)."""

from dataclasses import replace
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest
from scipy import stats

from fish_research.confirmatory import shared as sh
from fish_research.confirmatory.family import FAMILY
from fish_research.confirmatory.procedure import from_ss1, two_way_test
from fish_research.ss1.corpus import generate
from fish_research.ss1.settings import TestSetName
from fish_research.ss1x import tables as st
from fish_research.ss1x import ways as wy
from fish_research.ss1x.grid import root

GAMES, PLAYERS = 9, 10
ZERO: dict[TestSetName, tuple[float, float]] = {"cohort": (0.0, 0.0), "thousand": (0.0, 0.0)}


def small(extra: int, seed: int = 1) -> sh.Tables:
    """Nine games of ten players, with an empty seat; ``extra`` = 1 adds the game's own score."""
    r = np.random.default_rng(seed)
    roster = np.array([r.permutation(PLAYERS)[:6] for _ in range(GAMES)])
    d = r.uniform(0.5, 3, (GAMES, 6 + extra))
    d[2, 3] = 0
    return sh.Tables(r.normal(size=d.shape) * d, d, roster)


class Dense:
    """The same quantities written out as whole matrices, from the model's words alone."""

    def __init__(self, t: sh.Tables) -> None:
        width = t.d.shape[1]
        n = t.d.size
        self.d, self.total = t.d.ravel(), t.d.sum()
        self.e = t.y.ravel() - t.y.sum() / self.total * self.d
        self.m = np.eye(n) - np.outer(self.d, np.ones(n)) / self.total
        own, other, self.member = (np.zeros((n, PLAYERS)) for _ in range(3))
        game = np.zeros((n, GAMES))
        for g in range(GAMES):
            for j in range(width):
                row = g * width + j
                game[row, g] = 1
                if j == 6:
                    continue  # the game's own score: no player, no influence
                own[row, t.roster[g, j]] = self.d[row]
                for i in range(6):
                    if i != j:
                        other[row, t.roster[g, i]] = self.d[row] / 5
        for g in range(GAMES):
            for i in range(6):
                self.member[g * width : (g + 1) * width, t.roster[g, i]] = 1
        self.game = game
        self.kernels = [
            own @ own.T, own @ other.T + other @ own.T, other @ other.T,
            (game @ game.T) * np.outer(self.d, self.d), np.diag(np.abs(self.d)),
        ]  # fmt: skip

    def of(self, form: sh.Form) -> np.ndarray:
        n, width = self.d.size, form.blocks.shape[1]
        out = form.u.reshape(n, -1) @ form.c @ form.u.reshape(n, -1).T
        for g in range(GAMES):
            at = slice(g * width, (g + 1) * width)
            out[at, at] += form.blocks[g]
        return out


@pytest.mark.parametrize("extra", [0, 1])
def test_the_short_formulas_are_the_whole_matrices(extra: int) -> None:
    t = small(extra)
    whole, layout = Dense(t), sh.Layout(t)
    m, kernels = whole.m, whole.kernels
    equations = np.array([[np.trace(a @ m @ b @ m.T) for b in kernels] for a in kernels])
    np.testing.assert_allclose(layout.equations, equations, rtol=1e-9, atol=1e-9)
    np.testing.assert_allclose(layout.adds, [k.sum() for k in kernels], rtol=1e-9)
    size = np.array([1.0, 0.3, 0.4, 0.2, 0.9])
    omega = sum(x * k for x, k in zip(size, kernels, strict=True))
    form = sh._of_sizes(layout.pieces, size)
    np.testing.assert_allclose(whole.of(form), omega, atol=1e-11)
    centred, w = sh._centred(layout.pieces, form), m @ omega @ m.T
    np.testing.assert_allclose(whole.of(centred), w, atol=1e-11)
    e = whole.e.reshape(t.d.shape)
    for way in ("members", "leave-out", "model"):
        q = layout.forms[way]
        dense = whole.of(q)
        assert sh.value(q, e) == pytest.approx(whole.e @ dense @ whole.e, rel=1e-8)
        assert sh.trace(q, centred) == pytest.approx(np.trace(dense @ w), rel=1e-8)
        assert sh.trace_squared(q, centred) == pytest.approx(
            np.trace(dense @ w @ dense @ w), rel=1e-8
        )
        # And by the shorter routes that the tests take.
        for found in (layout, sh.Layout(t, many=True)):
            first, second = found._traces(way, size, centred, sh._summed(centred))
            assert first == pytest.approx(np.trace(dense @ w), rel=1e-8)
            assert second == pytest.approx(np.trace(dense @ w @ dense @ w), rel=1e-8)


@pytest.mark.parametrize("extra", [0, 1])
def test_what_each_way_gets_right_on_average(extra: int) -> None:
    """The model's variance is exactly right on average for every size of its five parts, on
    their own or together. The members' is exactly right for scores that share nothing."""
    t = small(extra)
    whole, layout = Dense(t), sh.Layout(t)
    for part in range(5):
        k = whole.kernels[part]
        w = whole.m @ k @ whole.m.T
        model = whole.of(layout.forms["model"])
        assert np.trace(model @ w) == pytest.approx(k.sum(), rel=1e-8)
        if part == 4:
            members = whole.of(layout.forms["members"])
            assert np.trace(members @ w) == pytest.approx(k.sum(), rel=1e-8)


@pytest.mark.parametrize("extra", [0, 1])
def test_each_cluster_of_table_members_is_right_on_its_own(extra: int) -> None:
    """For independent scores each player's part is, on average, the variance of all the scores
    of the games they sat in, and each game's part its own."""
    t = small(extra)
    whole, layout = Dense(t), sh.Layout(t)
    noise = whole.m @ whole.kernels[4] @ whole.m.T
    form = layout.forms["members"]
    u = form.u.reshape(t.d.size, -1)
    for player in range(PLAYERS):
        theirs = np.abs(t.d)[(t.roster == player).any(axis=1)].sum()
        assert u[:, player] @ noise @ u[:, player] == pytest.approx(theirs)
    for g in range(GAMES):
        one = whole.game[:, g]
        assert -form.blocks[g, 0, 0] * (one @ noise @ one) == pytest.approx(
            5 * np.abs(t.d[g]).sum()
        )


def test_someone_at_every_table_leaves_no_cluster_to_measure() -> None:
    """What is left is 0 but for rounding, which falls either way from one example to another."""
    for seed in range(12):
        t = small(0, seed)
        roster = np.where(t.roster == 0, 99, t.roster)
        roster[:, 0] = 0
        assert set(sh.Layout(replace(t, roster=roster)).forms) == {"model"}


@pytest.mark.parametrize("extra", [0, 1])
def test_leaving_out_is_leaving_out(extra: int) -> None:
    """Each player's games dropped in turn, and each game, in exact fractions."""
    t = small(extra, seed=4)
    y = [[Fraction(x) for x in row] for row in t.y.tolist()]
    d = [[Fraction(x) for x in row] for row in t.d.tolist()]

    def ratio(keep: list[int]) -> Fraction:
        top = sum((v for g in keep for v in y[g]), Fraction(0))
        return top / sum((v for g in keep for v in d[g]), Fraction(0))

    whole = ratio(list(range(GAMES)))
    v = Fraction(0)
    for player in range(PLAYERS):
        kept = [g for g in range(GAMES) if player not in t.roster[g]]
        v += (ratio(kept) - whole) ** 2
    for game in range(GAMES):
        v -= 5 * (ratio([g for g in range(GAMES) if g != game]) - whole) ** 2
    layout = sh.Layout(t)
    e = t.y - t.y.sum() / t.d.sum() * t.d
    found = sh.value(layout.forms["leave-out"], e) / t.d.sum() ** 2
    assert found == pytest.approx(float(v), rel=1e-9)


@pytest.fixture(scope="module")
def table_group():
    s = wy.base_settings_of((29, 1.0, 0.1)).with_(influence=0.5)
    return generate(s, 5, 0, ZERO).test_set("cohort")


def test_a_result_differs_only_in_its_standard_error(table_group) -> None:
    test = table_group
    registered = two_way_test(from_ss1(test, "rq2"), "H2a")
    t = sh.Tables(
        test.obs_leak.reshape(-1, 6), test.obs_actions.reshape(-1, 6),
        test.obs_player.reshape(-1, 6),
    )  # fmt: skip
    layout = sh.Layout(t)
    found = layout.tests(t, "H2a", registered)
    assert found["registered"] is registered
    assert {r.estimate for r in found.values()} == {registered.estimate}
    assert len({r.se for r in found.values()}) == 4
    assert all(r.testable and 0 <= r.p <= 1 for r in found.values())
    # Players' names do not matter, nor the order of games.
    swap = np.random.default_rng(0).permutation(29)
    order = np.random.default_rng(1).permutation(len(t.y))
    again = sh.Tables(t.y[order], t.d[order], swap[t.roster[order]])
    moved = sh.Layout(again).tests(again, "H2a", registered)
    for way, r in found.items():
        assert moved[way].se == pytest.approx(r.se, rel=1e-8)
        assert moved[way].df == pytest.approx(r.df, rel=1e-8)
    with pytest.raises(ValueError, match="denominators"):
        layout.tests(replace(t, d=t.d + 1), "H2a", registered)
    with pytest.raises(ValueError, match="rosters"):
        layout.tests(replace(t, roster=t.roster[:, ::-1]), "H2a", registered)


def test_an_unusable_variance_is_replaced_by_the_registered_one(table_group) -> None:
    """Scores that are all exactly the rate leave nothing to estimate from."""
    test = table_group
    registered = two_way_test(from_ss1(test, "rq2"), "H2a")
    d = test.obs_actions.reshape(-1, 6)
    t = sh.Tables(0.0 * d, d, test.obs_player.reshape(-1, 6))
    for way, r in sh.Layout(t).tests(t, "H2a", registered).items():
        assert r.p == registered.p
        assert r.se == registered.se
        assert r.fallback == (way != "registered" or registered.fallback)


# ---------------------------------------------------------------- the batches


@pytest.mark.parametrize("kind", st.KINDS)
def test_influence_added_afterwards_is_influence_simulated(kind) -> None:
    base = wy.base_settings_of((45, 1.5, 0.2))
    added = wy.influenced(generate(base, 9, 4, ZERO), 9, 4, kind, 0.25)
    whole = generate(base.with_(influence=0.25, influence_kind=kind), 9, 4, ZERO)
    a, b = added.test_set("cohort"), whole.test_set("cohort")
    for name in ("obs_gain", "obs_leak", "obs_share", "game_gain", "obs_b2"):
        if getattr(b, name) is None:
            assert getattr(a, name) is None
            continue
        np.testing.assert_allclose(getattr(a, name), getattr(b, name), rtol=1e-9, atol=1e-9)
    assert (added.r_val, added.r_val_se) == pytest.approx((whole.r_val, whole.r_val_se))
    assert added.uses_fallback == whole.uses_fallback


def test_the_batches_and_their_cases() -> None:
    assert len(wy.DESIGNS) == 24
    assert {d[0] for d in wy.DESIGNS} == {29, 45}
    assert len(wy.CASES) == 21
    assert [c for _, c in wy.CASES].count(0.0) == 1
    assert len({root(b) for b in (*wy.BATCHES, st.BATCH)}) == 6


def test_a_group_and_a_chunk(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(wy, "DESIGNS", wy.DESIGNS[:1])
    monkeypatch.setattr(wy, "CASES", wy.CASES[:3])
    monkeypatch.setitem(wy.BATCHES, "tables-try", 2)
    assert list(wy.tasks("tables-try", tmp_path)) == [(0, 0, 2)]
    wy.run_chunk("tables-try", 0, 0, 2, sh.WAYS, tmp_path)
    assert list(wy.tasks("tables-try", tmp_path)) == []
    found = wy.load(tmp_path, "tables-try", 0)
    assert found.ways == sh.WAYS
    assert found.p.shape == (2, 3, 4, 3)
    alone = wy.replicate(wy.DESIGNS[0], root("tables-try"), 1, ("registered",))
    np.testing.assert_array_equal(found.p[1, :, 0], alone.p[:, 0])
    # p with no added effect is p; with an effect on the scores, it is p with the scores moved.
    same = wy.shifted_p(found.base, np.zeros(3))
    np.testing.assert_allclose(same, found.p[:, 0], rtol=1e-9)


@pytest.mark.parametrize(("question", "h"), [("rq2", "H2a"), ("rq1", "H1a")])
def test_a_moved_effect_moves_the_estimate_alone(question, h, table_group) -> None:
    """What lets power and false equivalence be worked out without corpora of their own."""
    obs = from_ss1(table_group, question)
    y, level = obs.y + 0.03 * obs.d, obs.game_y + 0.03 * obs.game_d
    plain, moved = two_way_test(obs, h), two_way_test(replace(obs, y=y, game_y=level), h)
    assert moved.estimate == pytest.approx(plain.estimate + 0.03)
    assert moved.se == pytest.approx(plain.se)
    assert moved.df == pytest.approx(plain.df)
    base = np.array([[[plain.estimate, plain.se, plain.df]] * 3])
    m = FAMILY.index(h)
    assert wy.shifted_p(base, np.full(3, 0.03))[0, m] == pytest.approx(moved.p)


def test_the_valid_test_keeps_nothing_of_the_error_rates() -> None:
    """A test that rejects far too often and one that never does give the same five checks."""
    rng = np.random.default_rng(2)
    p = rng.random((4000, 3))
    checks = wy.valid_test(p, np.random.default_rng(0))
    assert checks.shape == (4000, 5)
    assert checks[:, :4].mean(axis=0) == pytest.approx([0.05] * 4)
    assert not (checks[:, 0] & checks[:, 3]).any()
    for bent in (p**3, np.sqrt(p) / 2 + 0.5):
        np.testing.assert_array_equal(wy.valid_test(bent, np.random.default_rng(0)), checks)


def test_errors_and_coverage_by_hand() -> None:
    p = np.array([[0.01, 0.5, 0.5], [0.98, 0.5, 0.04], [0.5, 0.03, 0.9], [0.5, 0.5, 0.5]])
    assert wy.errors(p) == {
        "error H1a": 0.25, "error H2a": 0.25, "error H2c": 0.25,
        "lower tail H1a": 0.25, "family-wise error": 0.25,
    }  # fmt: skip
    # Two-sided: 0.01 -> 0.02 is out, 0.98 -> 0.04 is out, 0.03 -> 0.06 is in.
    assert wy.coverages(p) == {"coverage H1a": 0.5, "coverage H2a": 1.0, "coverage H2c": 0.75}


def judged(way: str, upto: float | None, power: float, worst: float) -> wy.Judged:
    errors = {"0": 0.05, "0.1": 0.05, "0.25": 0.05, "0.5": worst, "1": 0.9}
    return wy.Judged(way, upto, errors, {}, power, 0.0, 0.0)


def test_the_choice_follows_the_rule() -> None:
    model, members = judged("model", 0.5, 0.70, 0.052), judged("members", 1.0, 0.695, 0.051)
    short = judged("leave-out", 0.25, 0.9, 0.05)
    assert wy.choose([judged("registered", 0.5, 0.1, 0.05), model, members]) == "registered"
    failing = judged("registered", 0.0, 0.9, 0.2)
    assert wy.choose([failing, model, members, short]) == "members"  # tied, lower worst error
    assert wy.choose([failing, model, replace(members, power=0.68), short]) == "model"
    assert wy.choose([failing, short, judged("model", None, 0.9, 0.2)]) == "registered"
    assert wy.used("model", [failing, model]) == "model"
    assert wy.used("model", [failing, replace(model, passes_up_to=0.25)]) == "registered"
    assert wy.proven_range(members, model) == 0.5
    assert wy.proven_range(members, replace(model, passes_up_to=None)) is None


def loaded(p: np.ndarray, se: float = 1.0) -> wy.Loaded:
    """A batch of one way whose p is ``p`` in every case."""
    n = len(p)
    z = stats.t.isf(p, 1e6)
    # H2c's p is two-sided, so its estimates fall on either side.
    z[:, 2] = stats.t.isf(p[:, 2] / 2, 1e6) * np.random.default_rng(1).choice([-1, 1], n)
    base = np.stack([z * se, np.full_like(z, se), np.full_like(z, 1e6)], axis=-1)
    sums = np.zeros((6, len(wy.CASES), 1, 3))
    sums[0] = n
    each = np.broadcast_to(p[:, None, None, :], (n, len(wy.CASES), 1, 3)).copy()
    return wy.Loaded(("registered",), each, base[:, None], sums)


def test_judging_a_valid_test_and_one_that_breaks_at_a_quarter() -> None:
    p = np.random.default_rng(8).random((8000, 3))
    (found,) = wy.judge([loaded(p, se=0.2)] * 2, 0.0625)
    assert found.passes_up_to == 1.0
    # A valid test with effects of 2.49 and 2.80 standard errors has power 0.80 by design.
    assert found.power == pytest.approx(0.80, abs=0.015)
    broken = loaded(p)
    at = wy.CASES.index(("pairs", 0.25))
    broken.p[:, at, 0] = p**2
    (found,) = wy.judge([loaded(p), broken], 0.0625)
    assert found.passes_up_to == 0.1
    assert found.worst_error["0.5"] <= 0.0625
    low = loaded(p)
    low.p[: 8000 // 10, 0, 0, 2] = 0.04  # coverage below 0.93 without influence
    (found,) = wy.judge([low], 0.5)
    assert found.passes_up_to is None


def test_the_limit_from_the_registered_way_alone(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(wy, "DESIGNS", wy.DESIGNS[:2])
    monkeypatch.setitem(wy.BATCHES, "tables-limit", 400)
    p = np.random.default_rng(3).random((400, len(wy.CASES), 1, 3)) ** 2  # rejects too often
    for design in range(2):
        path = wy.chunk_path(tmp_path, "tables-limit", design, 0)
        path.parent.mkdir(parents=True)
        base = np.zeros((400, 1, 3, 3))
        sums = np.zeros((6, 21, 1, 3))
        np.savez(path, code=wy.code(), ways=np.array(["registered"]), p=p, base=base, sums=sums)
    limit = wy.derive_limit(tmp_path)
    assert limit.checks == 2 * 21 * 5
    assert limit.replications == 8000
    assert 0.055 < limit.limit < limit.bonferroni < 0.07
    monkeypatch.setitem(wy.BATCHES, "tables-limit", 500)
    with pytest.raises(ValueError, match="not all of them"):
        wy.derive_limit(tmp_path)


def test_parts_from_other_code_are_not_mixed_in(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(wy, "DESIGNS", wy.DESIGNS[:1])
    monkeypatch.setattr(wy, "CASES", wy.CASES[:2])
    monkeypatch.setattr(wy, "CHUNK", 1)
    monkeypatch.setitem(wy.BATCHES, "tables-try", 4)
    name, now = "tables-try", wy.code()
    paths = [wy.run_chunk(name, 0, i, 1, sh.WAYS, tmp_path, now) for i in range(3)]
    assert wy.parts(tmp_path, name) == paths
    assert wy.strangers(tmp_path, name) == []

    def change(path: Path, **new: np.ndarray | None) -> None:
        with np.load(path) as data:
            saved = {k: data[k] for k in data.files}
        np.savez(path, **{k: v for k, v in {**saved, **new}.items() if v is not None})

    with np.load(paths[2]) as data:
        p = data["p"].copy()
    p[0, 1, 3, 2] += 1e-6  # one case, one way, one test
    change(paths[0], code=np.array("another"))
    change(paths[1], code=None)  # made before parts were stamped
    change(paths[2], code=np.array("another"), p=p)
    assert wy.stamp(paths[1]) is None
    assert wy.strangers(tmp_path, name) == paths
    with pytest.raises(wy.MixedCodeError, match="3 of 3 parts"):
        wy.run(name, sh.WAYS, tmp_path, workers=1)
    with pytest.raises(wy.MixedCodeError, match="other code"):
        wy.load(tmp_path, name, 0)
    # The first two are what this code makes, and are taken over. The third is not.
    assert [wy.recheck(path, name) for path in paths] == [True, True, False]
    assert [wy.stamp(path) for path in paths] == [now, now, "another"]
    with pytest.raises(wy.MixedCodeError, match="1 of 3 parts"):
        wy.refuse_strangers(tmp_path, name)
    with pytest.raises(wy.MixedCodeError, match="changed while"):
        wy.run_chunk(name, 0, 3, 1, sh.WAYS, tmp_path, "another")
    assert not wy.chunk_path(tmp_path, name, 0, 3).exists()


def test_the_batch_of_pairs(tmp_path: Path, monkeypatch) -> None:
    """Its own cases, and the same groups' figures as the other batches' code gives for them."""
    assert wy.cases_of("tables-pairs") == (
        ("table", 0.0), ("pairs", 1.0), ("pairs", 1.5), ("pairs", 2.0), ("pairs", 3.0),
    )  # fmt: skip
    assert wy.cases_of("tables-try") == wy.CASES
    monkeypatch.setattr(wy, "DESIGNS", wy.DESIGNS[:1])
    path = wy.run_chunk("tables-pairs", 0, 0, 1, ("registered", "model"), tmp_path)
    found = wy.load(tmp_path, "tables-pairs", 0)
    assert found.p.shape == (1, 5, 2, 3)
    both = wy.replicate(wy.DESIGNS[0], root("tables-pairs"), 0, ("registered", "model"))
    for mine, theirs in ((0, ("table", 0.0)), (1, ("pairs", 1.0))):
        np.testing.assert_array_equal(found.p[0, mine], both.p[wy.CASES.index(theirs)])
    assert len(np.unique(found.p[0, :, 1, 0])) == 5
    with np.load(path) as data:
        saved = {k: data[k] for k in data.files}
    np.savez(path, **{**saved, "code": np.array("another")})
    assert wy.recheck(path, "tables-pairs")


def test_judging_the_batch_of_pairs() -> None:
    p = np.random.default_rng(8).random((8000, 3))
    whole = loaded(p)
    cases = wy.PAIR_CASES
    five = replace(whole, p=whole.p[:, :5].copy(), sums=whole.sums[:, :5].copy())
    five.p[:, 3, 0] = p**2  # pairs at 2
    (found,) = wy.judge([five], 0.0625, cases)
    assert list(found.worst_error) == ["0", "1", "1.5", "2", "3"]
    assert found.passes_up_to == 1.5
