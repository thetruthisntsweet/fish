"""SS1's corpus generator (SS1 Simulation Plan, items 2, 4 and 6)."""

from dataclasses import fields, replace

import numpy as np
import pytest

from fish_research.ss1.corpus import TEST_SETS, Corpus, TestSet, generate, streams
from fish_research.ss1.model import lean, mean_sizes, previous_seat, scales, seat
from fish_research.ss1.settings import KIND_OF, PARTS, RATES, SEATS, Settings

ROOT = 20261208


def _arrays(corpus: Corpus) -> dict[str, np.ndarray]:
    out: dict[str, np.ndarray] = {
        f.name: getattr(corpus, f.name)
        for f in fields(corpus)
        if isinstance(getattr(corpus, f.name), np.ndarray)
    }
    out.update(
        {f"players.{f.name}": getattr(corpus.players, f.name) for f in fields(corpus.players)}
    )
    return out


def _same(a: Corpus, b: Corpus, *, skip: tuple[str, ...] = ()) -> None:
    left, right = _arrays(a), _arrays(b)
    for name in left:
        if name not in skip:
            np.testing.assert_array_equal(left[name], right[name], err_msg=name)


def _scores(test: TestSet, fallback: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """Player and game-level scores, G - r * share, unscaled."""
    shares = test.obs_share_fallback if fallback else test.obs_share
    r = test.ratio_rq1
    return test.obs_gain - r * shares, test.game_gain - r * test.game_share(fallback)


# ---------------------------------------------------------------- streams and pairing


def test_streams_are_fixed_by_root_and_corpus() -> None:
    first = [g.random(3) for g in streams(ROOT, 4)]
    again = [g.random(3) for g in streams(ROOT, 4)]
    other = [g.random(3) for g in streams(ROOT, 5)]
    assert len(first) == PARTS
    for a, b, c in zip(first, again, other, strict=True):
        np.testing.assert_array_equal(a, b)
        assert not np.array_equal(a, c)
    assert not np.array_equal(first[0], first[1])


def test_a_corpus_is_reproducible() -> None:
    _same(generate(Settings(), ROOT, 3), generate(Settings(), ROOT, 3))


def test_corpora_differ() -> None:
    a, b = generate(Settings(), ROOT, 0), generate(Settings(), ROOT, 1)
    assert not np.array_equal(a.tables, b.tables)


def test_pairing_with_the_shift_at_zero() -> None:
    """Item 4: with the shift at zero, the proportional and by-kind settings are identical."""
    proportional = Settings(cohort_shift=0.0, shift_by_kind=False)
    by_kind = Settings(cohort_shift=0.0, shift_by_kind=True)
    _same(generate(proportional, ROOT, 2), generate(by_kind, ROOT, 2))


def test_a_shift_changes_only_the_cohorts_gains() -> None:
    plain = generate(Settings(rho=0.05), ROOT, 2)
    shifted = generate(Settings(rho=0.05, cohort_shift=1 / 3, shift_by_kind=True), ROOT, 2)
    _same(plain, shifted, skip=("obs_gain", "game_gain", "exposure", "r_val", "r_val_se"))
    cohort_obs = plain.players.cohort[plain.tables.ravel()]
    np.testing.assert_array_equal(plain.obs_gain[~cohort_obs], shifted.obs_gain[~cohort_obs])
    assert not np.array_equal(plain.obs_gain[cohort_obs], shifted.obs_gain[cohort_obs])
    # The validation split has no cohort games, so its estimates don't move.
    np.testing.assert_array_equal(plain.exposure, shifted.exposure)


def test_rho_changes_only_the_scale_of_traits() -> None:
    low, high = generate(Settings(rho=0.02), ROOT, 6), generate(Settings(rho=0.2), ROOT, 6)
    for name in ("tables", "counts", "game_cards", "game_split"):
        np.testing.assert_array_equal(getattr(low, name), getattr(high, name))
    ratio = high.players.u / low.players.u
    np.testing.assert_allclose(ratio, ratio[0])


# ---------------------------------------------------------------- tables


def test_seat_draws_six_distinct_players() -> None:
    tables = seat(np.linspace(0.5, 3, 20), 500, np.random.default_rng(1))
    assert tables.shape == (500, SEATS)
    assert all(len(set(row)) == SEATS for row in tables.tolist())


def test_seat_matches_drawing_one_at_a_time() -> None:
    """Efraimidis and Spirakis's keys give the same inclusion chances as drawing in
    proportion to the weights without replacement."""
    weights = np.arange(1.0, 11.0)
    rng = np.random.default_rng(2)
    keys = np.bincount(seat(weights, 40_000, rng).ravel(), minlength=10) / 40_000
    one_at_a_time = np.zeros(10)
    for _ in range(20_000):
        one_at_a_time[rng.choice(10, SEATS, replace=False, p=weights / weights.sum())] += 1
    np.testing.assert_allclose(keys, one_at_a_time / 20_000, atol=0.015)


def test_seat_needs_six_players() -> None:
    with pytest.raises(ValueError, match="six"):
        seat(np.ones(5), 1, np.random.default_rng(0))


def test_previous_seat() -> None:
    np.testing.assert_array_equal(
        previous_seat(np.array([[1, 2, 3, 4, 5, 6]])), [[6, 1, 2, 3, 4, 5]]
    )


def test_fresh_players_play_once() -> None:
    corpus = generate(Settings(fresh_players=True), ROOT, 0)
    assert np.bincount(corpus.tables.ravel()).max() == 1
    test = corpus.test_set("cohort")
    assert test.players == SEATS * test.games


def test_test_sets_have_their_sizes() -> None:
    settings = Settings()
    corpus = generate(settings, ROOT, 0)
    cohort, in_population, thousand = (corpus.test_set(name) for name in TEST_SETS)
    assert cohort.games == settings.cohort_games
    train, validation = (round(settings.other_games * share) for share in settings.split[:2])
    assert in_population.games == settings.other_games - train - validation
    assert thousand.games == settings.thousand_games
    assert cohort.players <= settings.cohort_players < in_population.players
    # The cohort plays only among itself.
    cohort_games = corpus.tables[corpus.game_split == 3]
    assert corpus.players.cohort[cohort_games].all()
    assert not corpus.players.cohort[corpus.tables[corpus.game_split != 3]].any()


# ---------------------------------------------------------------- the model's scales


@pytest.mark.parametrize("settings", [Settings(rho=0.1), Settings(rho=0.05, trait_kinds=("ask",))])
def test_rho_is_the_trait_share_at_an_average_size(settings: Settings) -> None:
    scale = scales(settings)
    size, trait_size, actions, trait_actions = mean_sizes(settings)
    trait = (scale.trait_rq1 * trait_size) ** 2
    rest = (scale.game_rq1 * size) ** 2 + scale.noise_rq1**2 * size
    assert trait / (trait + rest) == pytest.approx(settings.rho)
    game = (scale.game_rq1 * size) ** 2
    assert game / rest == pytest.approx(settings.game_share)
    trait2 = (scale.trait_rq2 * trait_actions) ** 2
    rest2 = (scale.game_rq2 * actions) ** 2 + scale.noise_rq2**2 * actions
    assert trait2 / (trait2 + rest2) == pytest.approx(settings.rho)


def test_a_lean_keeps_the_expected_rates() -> None:
    rng = np.random.default_rng(3)
    rates = lean(
        Settings(mix=0.5, action_tilt=0.3),
        rng.standard_normal(200_000),
        rng.standard_normal(200_000),
    )
    np.testing.assert_allclose(rates.mean(axis=0), RATES, rtol=0.02)
    asks = rates[:, KIND_OF == 0].sum(axis=1)
    calls = rates[:, KIND_OF == 1].sum(axis=1)
    assert np.corrcoef(asks, calls)[0, 1] < 0  # a lean toward asks is a lean away from calls


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"rho": 1.0}, "rho"),
        ({"informative": 2.0}, "informative"),
        ({"split": (0.5, 0.5, 0.5)}, "split"),
        ({"trait_kinds": ("bid",)}, "trait_kinds"),
        ({"trait_kinds": ()}, "trait_kinds"),
    ],
)
def test_settings_are_checked(change: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        Settings().with_(**change)


# ---------------------------------------------------------------- shares and scores


@pytest.mark.parametrize("fallback", [False, True])
@pytest.mark.parametrize("name", TEST_SETS)
def test_each_games_shares_sum_to_its_card_decisions(name: str, fallback: bool) -> None:
    test = generate(Settings(rho=0.1, mix=0.4), ROOT, 1).test_set(name)  # type: ignore[arg-type]
    shares = test.obs_share_fallback if fallback else test.obs_share
    totals = np.bincount(test.obs_game, shares, minlength=test.games) + test.game_share(fallback)
    np.testing.assert_allclose(totals, test.game_cards)


@pytest.mark.parametrize("fallback", [False, True])
def test_the_scores_sum_to_zero(fallback: bool) -> None:
    test = generate(Settings(rho=0.1), ROOT, 1).test_set("cohort")
    player, game = _scores(test, fallback)
    assert player.sum() + game.sum() == pytest.approx(0, abs=1e-6 * test.game_cards.sum())


def test_the_fallback_shares_scale_to_the_test_sets_card_decisions() -> None:
    test = generate(Settings(), ROOT, 1).test_set("thousand")
    assert test.obs_share_fallback.sum() == pytest.approx(test.game_cards.sum())


def test_the_validation_split_recovers_the_truth_without_noise() -> None:
    settings = Settings(noise=False)
    corpus = generate(settings, ROOT, 0)
    np.testing.assert_allclose(corpus.exposure, settings.mu * settings.gain_weights())
    assert corpus.r_val == pytest.approx(settings.mu)


@pytest.mark.parametrize("name", TEST_SETS)
def test_scores_are_centred_without_traits(name: str) -> None:
    """Item 6: with nothing random but the counts, every player's score is exactly zero."""
    test = generate(Settings(noise=False, mix=0.5), ROOT, 0).test_set(name)  # type: ignore[arg-type]
    player, _ = _scores(test)
    np.testing.assert_allclose(player, 0, atol=1e-6 * test.game_cards.mean())


def test_a_proportional_shift_keeps_the_cohorts_scores_centred() -> None:
    settings = Settings(noise=False, mix=0.5, cohort_shift=1 / 3)
    test = generate(settings, ROOT, 0).test_set("cohort")
    assert test.ratio_rq1 == pytest.approx(settings.mu * 4 / 3)
    player, _ = _scores(test)
    np.testing.assert_allclose(player, 0, atol=1e-6 * test.game_cards.mean())


def test_a_shift_by_kind_moves_ask_heavy_scores_up() -> None:
    """Item 2: when only asks shift, the validation split's exposures no longer scale together,
    and a cohort player's score follows their share of asks."""
    settings = Settings(noise=False, mix=0.5, cohort_shift=1 / 3, shift_by_kind=True)
    corpus = generate(settings, ROOT, 0)
    test = corpus.test_set("cohort")
    player, _ = _scores(test)
    rows = np.flatnonzero(corpus.game_split == 3)[:, None] * SEATS + np.arange(SEATS)
    counts = corpus.counts[rows.ravel()]
    exposure = counts * settings.gain_weights()[None, :]
    ask_share = exposure[:, KIND_OF == 0].sum(axis=1) / exposure.sum(axis=1)
    assert np.corrcoef(player / exposure.sum(axis=1), ask_share)[0, 1] > 0.99
    # Far beyond the rounding that the centred cases allow.
    assert np.abs(player).max() > 100 * 1e-6 * test.game_cards.mean()


def test_uses_fallback_when_r_val_is_unsure() -> None:
    corpus = generate(Settings(), ROOT, 0)
    assert not replace(corpus, r_val=0.02, r_val_se=0.005).uses_fallback
    assert replace(corpus, r_val=0.005, r_val_se=0.005).uses_fallback


def test_widths_are_near_the_pilots() -> None:
    """Item 6: the default scales put a 150-game test set's standard error near docs/mde.md's
    (RQ1 about 0.005 bits a card, RQ2 about 0.0022 a ask), well within an order of magnitude."""
    errors = []
    for k in range(20):
        test = generate(Settings(), ROOT, k).test_set("cohort")
        errors.append((test.ratio_rq1, test.ratio_rq2))
    sd1, sd2 = np.std(errors, axis=0)
    assert 0.0025 < sd1 < 0.01
    assert 0.0011 < sd2 < 0.0044
