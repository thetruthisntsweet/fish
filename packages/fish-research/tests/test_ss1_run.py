"""SS1's runner and report (SS1 Simulation Plan, items 4-7), and scripts/ss1_simulate.py."""

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest

from fish_research.ss1 import evidence
from fish_research.ss1.corpus import TEST_SETS
from fish_research.ss1.model import mean_sizes
from fish_research.ss1.run import (
    CELLS,
    NOT_RUN,
    PIGEONHOLE_CELLS,
    SHIFT_PAIRS,
    STRESS_KIND_FACTOR,
    STRESS_MIX,
    Coverage,
    Paired,
    Rows,
    cell_coverage,
    chosen,
    column,
    decision,
    grid,
    load,
    markdown,
    matches,
    merge,
    negative_share,
    run_corpus,
    run_setting,
    save,
    settings_hash,
    shift_decision,
    summarize,
)
from fish_research.ss1.settings import RATES, SEATS, Settings
from fish_research.ss1.truth import population_truths

ROOT = 20261208
SCRIPT = Path(__file__).parents[3] / "scripts" / "ss1_simulate.py"


def _rows(corpora: int, covered: dict[int, list[bool]] | None = None) -> Rows:
    """Rows of ``corpora`` corpora, everything covered unless ``covered`` says otherwise."""
    cells = len(CELLS)
    hits = np.ones((corpora, cells), dtype=np.bool_)
    for index, values in (covered or {}).items():
        hits[:, index] = values
    return Rows(
        covered=hits,
        width=np.ones((corpora, cells)),
        se=np.ones((corpora, cells)),
        negative=np.zeros((corpora, cells), dtype=np.bool_),
        estimate=np.zeros((corpora, cells)),
        truth=np.zeros((corpora, cells)),
        uses_fallback=np.zeros(corpora, dtype=np.bool_),
        players=np.full((corpora, len(TEST_SETS)), 40.0),
        cancelled=np.full((corpora, cells), np.nan),
    )


# ---------------------------------------------------------------- the grid


def test_the_grid() -> None:
    settings = grid()
    assert len(settings) == 39
    central = [name for name in settings if name.startswith("central/")]
    assert len(central) == 20
    assert settings["central/p2.5/rho0.2"] == Settings(participation=2.5, rho=0.2)
    assert settings["shift-by-kind/rho0.0"].shift_by_kind
    assert settings["fresh/rho0.2"].fresh_players
    assert [settings[f"carry{c}/rho0.1"].carry for c in ("-0.1", "-0.2", "")] == [0.1, 0.2, 0.5]
    for name in ("stress/mix/rho0.0", *SHIFT_PAIRS["stress"][:2]):
        assert settings[name].kind_factor == STRESS_KIND_FACTOR
        assert settings[name].mix == STRESS_MIX
    for name in SHIFT_PAIRS["plausible"][:2]:
        assert settings[name].kind_factor == Settings().kind_factor


def test_the_stress_shifts_are_stress_cases() -> None:
    """Every stress calibration's by-kind truth is at least 5% from its proportional truth, so
    the comparison can tell the shares apart. The plausible pair is not checked: its truths are
    0.3% apart, and that gap is reported as a finding."""
    settings = grid()
    stress = [pair for name, pair in SHIFT_PAIRS.items() if name.startswith("stress")]
    assert stress
    for proportional_name, by_kind_name, _ in stress:
        proportional = settings[proportional_name].cohort_mu()
        by_kind = settings[by_kind_name].cohort_mu()
        assert abs(by_kind - proportional) / proportional >= 0.05


def test_the_stress_calibration_changes_only_the_kinds() -> None:
    """Point 2 of the 9 December review: the stress kind factors keep the plausible total gain
    and observation size within 5%, so the game's remainder stays positive and r_val about as
    precise, and a change in coverage is not a change in how often the fallback applies."""
    plausible, stress = Settings(), Settings(kind_factor=STRESS_KIND_FACTOR)
    assert stress.asks_share() == pytest.approx(0.5, abs=0.01)
    for sizes in (lambda s: float(RATES @ s.gain_weights()), lambda s: mean_sizes(s)[0]):
        assert sizes(stress) == pytest.approx(sizes(plausible), rel=0.05)
    assert stress.game_length - SEATS * float(RATES @ stress.gain_weights()) > 0


# ---------------------------------------------------------------- one corpus


def test_a_corpus_row_is_reproducible_and_complete() -> None:
    settings = Settings(rho=0.05)
    population = population_truths(settings, ROOT)
    first = run_corpus(settings, ROOT, 3, population, 99)
    again = run_corpus(settings, ROOT, 3, population, 99)
    for key, value in first.items():
        np.testing.assert_array_equal(value, again[key])
    empty = np.isnan(first["width"])
    assert list(np.flatnonzero(empty)) == list(NOT_RUN)  # RQ1's pigeonhole: fallback shares only
    assert set(first["players"]) <= set(range(1, 2000))


def test_each_cell_has_its_own_stream() -> None:
    """A cell's draws don't depend on which other cells ran, so pairing survives a partial
    run."""
    settings = Settings(rho=0.05)
    population = population_truths(settings, ROOT)
    full = run_corpus(settings, ROOT, 1, population, 99)
    cohort = run_corpus(settings, ROOT, 1, population, 99, ("cohort",))
    on = np.array([cell[0] == "cohort" for cell in CELLS])
    np.testing.assert_array_equal(full["width"][on], cohort["width"][on])
    assert np.isnan(cohort["width"][~on]).all()
    assert not cohort["covered"][~on].any()


def test_workers_do_not_change_the_rows() -> None:
    settings = Settings(rho=0.1)
    one = run_setting(settings, ROOT, 6, 49, workers=1, test_sets=("cohort",))
    two = run_setting(settings, ROOT, 6, 49, workers=2, test_sets=("cohort",))
    for name in Rows.__slots__:
        np.testing.assert_array_equal(getattr(one, name), getattr(two, name))
    assert one.corpora == 6
    cells = cell_coverage(one)
    assert "cohort/rq1/two_way:chosen" in cells
    assert not any(cell.startswith("in_population") for cell in cells)


# ---------------------------------------------------------------- summaries


def test_coverage_and_its_monte_carlo_error() -> None:
    c = Coverage.of([True] * 19 + [False], np.full(20, 2.0), np.full(20, 3.0))
    assert c.coverage == pytest.approx(0.95)
    assert c.mc_se == pytest.approx(np.sqrt(0.95 * 0.05 / 20))
    assert (c.width, c.se2, c.corpora) == (2.0, 9.0, 20)
    assert np.isnan(c.bias)  # no estimates given
    assert np.isnan(c.rmse)
    empty = Coverage.of([], np.zeros(0), np.zeros(0))
    assert np.isnan(empty.coverage)


def test_bias_and_rmse_by_hand() -> None:
    estimate = np.array([0.1, 0.3, 0.2, 0.4])
    truth = np.full(4, 0.2)
    c = Coverage.of([True] * 4, np.ones(4), np.ones(4), estimate, truth)
    error = estimate - truth  # -0.1, 0.1, 0, 0.2
    assert c.bias == pytest.approx(0.05)
    assert c.bias_mc_se == pytest.approx(error.std(ddof=1) / 2)
    assert c.rmse == pytest.approx(np.sqrt((0.01 + 0.01 + 0 + 0.04) / 4))
    rows = _rows(4)
    index = column(("cohort", "rq2", "two_way"))
    rows.estimate[:, index] = estimate
    rows.truth[:, index] = truth
    assert cell_coverage(rows)["cohort/rq2/two_way"].bias == pytest.approx(0.05)


def test_paired_comparison_by_hand() -> None:
    a = np.array([1, 1, 0, 1, 0, 1, 1, 1], dtype=bool)
    b = np.array([1, 0, 1, 1, 1, 1, 1, 0], dtype=bool)
    p = Paired.of(a, b)
    assert (p.only_a, p.only_b) == (2, 2)
    assert p.difference == 0
    assert p.se == pytest.approx(2 / 8)
    lower = Paired.of(np.zeros(100, dtype=bool), np.r_[np.ones(10), np.zeros(90)].astype(bool))
    assert lower.difference == pytest.approx(-0.1)
    assert lower.se == pytest.approx(np.sqrt(10) / 100)
    assert lower.lower_by_more_than_twice
    with pytest.raises(ValueError, match="same corpora"):
        Paired.of(a, b[:4])


def test_chosen_follows_each_corpus_validation_split() -> None:
    rows = _rows(4)
    estimated = column(("cohort", "rq1", "two_way:estimated"))
    fallback = column(("cohort", "rq1", "two_way:fallback"))
    rows.covered[:, estimated] = [True, True, False, False]
    rows.covered[:, fallback] = [False, False, True, True]
    rows.estimate[:, estimated] = [1.0, 1.0, 1.0, 1.0]
    rows.estimate[:, fallback] = [3.0, 3.0, 3.0, 3.0]
    rows.uses_fallback[:] = [False, True, False, True]
    covered, _, _, estimate, _ = chosen(rows, "cohort", "two_way")
    np.testing.assert_array_equal(covered, [True, False, False, True])
    np.testing.assert_array_equal(estimate, [1.0, 3.0, 1.0, 3.0])
    chosen_cell = cell_coverage(rows)["cohort/rq1/two_way:chosen"]
    assert chosen_cell.coverage == 0.5
    assert chosen_cell.bias == pytest.approx(2.0)  # truths are 0


def test_negative_v_is_reported_separately() -> None:
    rows = _rows(4)
    index = column(("cohort", "rq2", "two_way"))
    rows.negative[:, index] = [True, False, False, False]
    rows.covered[:, index] = [False, True, True, True]
    share, with_fallback, without = negative_share(rows)["cohort/rq2/two_way"]
    assert (share, with_fallback, without) == (0.25, 0.0, 1.0)


def test_the_decision_rule() -> None:
    def coverage(value: float) -> dict[str, Coverage]:
        return {"cohort/rq1/game_bootstrap": Coverage(value, 0.005, 1.0, 1.0, 2000)}

    found = decision(
        {
            "central/p1.0/rho0.02": coverage(0.80),  # rho below 0.05: not counted
            "central/p1.0/rho0.05": coverage(0.94),
            "central/p1.5/rho0.1": coverage(0.92),
            "central/p2.5/rho0.2": coverage(0.70),  # the extreme shape: shown beside it
            "informative/k0.3/rho0.1": coverage(0.50),  # not the central grid
        }
    )
    row = found["cohort/rq1"]
    assert row["worst"] == (0.92, "central/p1.5/rho0.1")
    assert row["worst_extreme"] == (0.70, "central/p2.5/rho0.2")
    assert row["report_two_way"]
    assert not decision({"central/p1.0/rho0.1": coverage(0.931)})["cohort/rq1"]["report_two_way"]


def test_the_shift_cascade() -> None:
    estimated = column(("cohort", "rq1", "two_way:estimated"))
    fallback = column(("cohort", "rq1", "two_way:fallback"))
    proportional = _rows(100)
    low = [i >= 20 for i in range(100)]  # covers 80 of 100
    safe = shift_decision(proportional, _rows(100))
    assert safe["use"] == "estimated"
    to_fallback = shift_decision(proportional, _rows(100, {estimated: low}))
    assert to_fallback["use"] == "fallback"
    neither = shift_decision(proportional, _rows(100, {estimated: low, fallback: low}))
    assert str(neither["use"]).startswith("both")


def test_the_shift_reports_the_truth_gap_and_the_fallback_rate() -> None:
    truth = column(("cohort", "rq1", "game_bootstrap"))
    proportional, by_kind = _rows(10), _rows(10)
    proportional.truth[:, truth] = 0.02667
    by_kind.truth[:, truth] = 0.02676
    by_kind.uses_fallback[:3] = True
    near = shift_decision(proportional, by_kind)
    assert near["truth_gap"] == pytest.approx(0.09 / 26.67)
    assert near["near_proportional"]
    assert (near["fallback_shares_proportional"], near["fallback_shares_by_kind"]) == (0.0, 0.3)
    by_kind.truth[:, truth] = 0.030
    assert not shift_decision(proportional, by_kind)["near_proportional"]


def test_a_fallback_that_fails_the_rule_is_reported_plainly() -> None:
    """When the estimated shares pass and the fallback shares fail, the report says the
    fallback fails and that the cascade does not reach it; it reports the pigeonhole bootstrap's
    own paired comparison beside them."""
    fallback = column(("cohort", "rq1", "two_way:fallback"))
    proportional, by_kind = _rows(1000), _rows(1000)
    by_kind.covered[:30, fallback] = False  # 100% against 97%
    results = {
        SHIFT_PAIRS["stress"][0]: proportional,
        SHIFT_PAIRS["stress"][1]: by_kind,
    }
    text = markdown(summarize(results))
    assert "| two-way, fallback shares | 100.0% | 97.0% | -3.00 pts |" in text
    assert "The fallback shares fail the rule" in text
    assert "| pigeonhole (fallback shares; not part of the rule) |" in text
    assert "conservative" not in text


def test_the_evidence_by_hand() -> None:
    covered = np.array([1, 1, 0, 1, 0, 1, 1, 1], dtype=bool)
    estimated = np.array([1, 1, 1, 1, 0, 1, 1, 1], dtype=bool)
    used = np.array([0, 0, 1, 1, 1, 0, 0, 0], dtype=bool)
    split = evidence.fallback_split(covered, estimated, used)
    assert split["fallback_corpora"] == 3
    assert split["coverage_fallback"] == pytest.approx(1 / 3)
    assert split["coverage_estimated_there"] == pytest.approx(2 / 3)
    assert split["coverage_other"] == 1.0
    se = np.array([1.0, 2, 3, 4, 5, 6, 7, 8])
    lost = evidence.where_lost(covered, se, se * 2)
    assert lost["corr_se_abs_error"] == pytest.approx(1.0)
    assert lost["coverage_smallest_se_quarter"] == 1.0  # the two smallest SEs
    cancelled = np.array([0, 0, 0.03, 0.5, 0, 0, 0, 0.025])
    over = evidence.cancellation(covered, cancelled)
    assert over == {"corpora_over_limit": 2, "coverage_over_limit": 0.5}
    m, z = evidence.MARGIN, evidence.Z90
    error = np.array([0.0, 0.0, 0.0, m])
    se_small, se_big = np.full(4, 0.5 * m / z), np.full(4, 2 * m / z)
    result = evidence.equivalence(error, np.zeros(4), se_small, se_small, se_big)
    assert result == {"game_level": 0.75, "with_two_way": 0.75, "with_pigeonhole": 0.0}


def test_the_scores_centred_check() -> None:
    """Noise off: the estimated shares centre every cohort player's score exactly, while the
    fallback shares, which give every card-decision to the players although the simulated
    game-level observation carries some gain, leave them off-centre: an artefact of the
    simulation, which the write-up states."""
    quiet = Settings(noise=False)
    found = evidence.centred_scores(quiet, ROOT, 2)
    assert found["estimated"]["slope"] == pytest.approx(0.0, abs=1e-9)
    assert -0.2 < found["fallback"]["slope"] < -0.08  # about an eighth of the gain per game
    noisy = evidence.centred_scores(grid()["shift-by-kind/rho0.0"], ROOT, 20)
    assert abs(noisy["estimated"]["slope"]) < 4 * noisy["estimated"]["se"] + 1e-3


def test_a_changed_setting_is_not_read_back() -> None:
    base = {"root": ROOT, "corpora": 3, "resamples": 19}
    one = {**base, "pigeonhole": "fallback-ratio", "settings": settings_hash(Settings())}
    changed = {**one, "settings": settings_hash(Settings(rho=0.1))}
    keys = (*base, "pigeonhole", "settings")
    assert matches(one, one, keys)
    assert not matches(changed, one, keys)
    legacy = {**base, "pigeonhole": "fallback-ratio"}  # saved before the fingerprint
    assert matches(legacy, one, keys)
    assert settings_hash(Settings(labels={"a": "b"})) == settings_hash(Settings())


# ---------------------------------------------------------------- the report and the script


def test_summary_report_and_files(tmp_path: Path) -> None:
    settings = grid()
    names = (
        "central/p1.0/rho0.0",
        "central/p1.0/rho0.1",
        "mix/rho0.0",
        "fresh/rho0.2",
        "shift-proportional/rho0.0",
        "shift-by-kind/rho0.0",
        "stress/mix/rho0.0",
        "stress/shift-proportional/rho0.0",
        "stress/shift-by-kind/rho0.0",
    )
    results = {name: run_setting(settings[name], ROOT, 3, 19) for name in names}
    summary = summarize(results)
    assert set(summary["settings"]) == set(names)
    shift = summary["shift"]["plausible"]
    assert shift["use"] == "estimated"
    assert shift["settings"] == ["shift-proportional/rho0.0", "shift-by-kind/rho0.0"]
    assert shift["truth_gap"] == pytest.approx(0.02675833558012043 / 0.02666666666666666 - 1)
    assert shift["near_proportional"]  # asks carry about all the gain in this calibration
    assert shift["asks_share"] == pytest.approx(4512 / 4450.8)
    stress = summary["shift"]["stress"]
    assert stress["truth_gap"] > 0.05
    assert not stress["near_proportional"]
    assert stress["asks_share"] == pytest.approx(0.5, abs=0.01)
    assert set(summary["checks"]) == {
        "rho0_game_bootstrap",
        "rho0_variance_ratio",
        "pilot_se_ratio",
        "fresh_game_bootstrap",
        "cohort_worse_than_in_population",
        "mix_width_estimated_over_fallback",
        "stress_mix_width_estimated_over_fallback",
        "mix_pigeonhole_width_estimated_over_fallback",
        "stress_mix_pigeonhole_width_estimated_over_fallback",
        "pigeonhole_cancelled_max",
    }
    assert summary["decision"]["cohort/rq1"]["worst"][1] == "central/p1.0/rho0.1"
    text = markdown(summary)
    assert "## The decision rule" in text
    assert "### central/p1.0/rho0.0" in text
    pigeonhole = next(
        line for line in text.splitlines() if line.startswith("| cohort/rq1/pigeonhole:fallback |")
    )
    assert float(pigeonhole.split("|")[5]) > 0  # an RMS SE
    assert pigeonhole.split("|")[6].strip().startswith(("+", "-"))  # a bias
    assert pigeonhole.split("|")[9].strip() == "0.000% (max 0.00%)"  # the check
    base = summary["settings"]["central/p1.0/rho0.0"]["coverage"]
    assert "cohort/rq1/pigeonhole:estimated" not in base  # fallback shares only
    assert "cohort/rq1/pigeonhole:chosen" not in base
    mixed = summary["settings"]["stress/mix/rho0.0"]["coverage"]
    assert "cohort/rq1/pigeonhole:estimated" in mixed  # run where it measures a cost
    assert summary["checks"]["pigeonhole_cancelled_max"] == 0.0
    assert "### Calibration: plausible" in text
    assert "so a shift confined to asks is nearly proportional here" in text
    assert "Asks carry 101.4% of the expected gain." in text
    assert "### Calibration: stress" in text
    assert "## The cohort's equivalence rule" in text
    assert "## The fallback shares, corpus by corpus" in text
    assert "## Where the crossed intervals lose coverage" in text
    ev = summary["settings"]["central/p1.0/rho0.1"]["evidence"]
    assert set(ev) == {"fallback_split", "where_lost", "cancellation", "equivalence"}
    assert "Asks carry 50.5% of the expected gain." in text
    json.dumps(summary)  # plain data throughout
    path = tmp_path / "rows.npz"
    save(results[names[0]], str(path), {"root": ROOT})
    rows, meta = load(str(path))
    assert meta == {"root": ROOT}
    np.testing.assert_array_equal(rows.width, results[names[0]].width)


def _script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("ss1_simulate", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_script_runs_resumes_and_reports(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    main = _script().main
    args = ["--out", str(tmp_path), "--only", "mix", "--corpora", "2", "--resamples", "19"]
    assert main([*args, "--workers", "1"]) == 0
    assert (tmp_path / "rows" / "mix__rho0.0.npz").exists()
    summary = json.loads((tmp_path / "summary.json").read_text())
    assert summary["meta"] == {
        "root": ROOT,
        "corpora": 2,
        "resamples": 19,
        "pigeonhole": "fallback-ratio",
    }
    text = (tmp_path / "summary.md").read_text()
    assert text.startswith("# SS1")
    assert text.endswith("|\n")
    assert not text.endswith("\n\n")  # one final newline, as the end-of-file hook wants
    capsys.readouterr()
    assert main([*args, "--workers", "1"]) == 0
    assert "already run" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main(["--out", str(tmp_path), "--only", "no-such-setting"])


def test_old_rows_rerun_only_their_pigeonhole_cells(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Rows saved with another pigeonhole version keep every other cell and get the pigeonhole
    cells a fresh run would give."""
    main = _script().main
    setting = grid()["central/p1.0/rho0.1"]
    full = run_setting(setting, ROOT, 3, 19)
    old = Rows(**{k: getattr(full, k).copy() for k in Rows.__slots__})
    old.width[:, list(PIGEONHOLE_CELLS)] = 99.0  # stands for the reweighted-ratio intervals
    rows_dir = tmp_path / "rows"
    rows_dir.mkdir()
    path = rows_dir / "central__p1.0__rho0.1.npz"
    save(old, str(path), {"root": ROOT, "corpora": 3, "resamples": 19, "pigeonhole": "scores"})
    args = ["--out", str(tmp_path), "--only", "central/p1.0/rho0.1", "--corpora", "3"]
    assert main([*args, "--resamples", "19", "--workers", "1"]) == 0
    assert "pigeonhole cells" in capsys.readouterr().out
    rows, meta = load(str(path))
    assert meta["pigeonhole"] == "fallback-ratio"
    for key in Rows.__slots__:
        np.testing.assert_array_equal(getattr(rows, key), getattr(full, key))
    # A file from the first run, with no version and no check column, is upgraded the same way.
    np.savez_compressed(
        path,
        **{k: getattr(old, k) for k in Rows.__slots__ if k != "cancelled"},
        meta=json.dumps({"root": ROOT, "corpora": 3, "resamples": 19}),
    )
    assert main([*args, "--resamples", "19", "--workers", "1"]) == 0
    rows, _ = load(str(path))
    for key in Rows.__slots__:
        np.testing.assert_array_equal(getattr(rows, key), getattr(full, key))
    assert main([*args, "--resamples", "19", "--workers", "1"]) == 0
    assert "already run" in capsys.readouterr().out


def test_merge_takes_only_the_given_cells() -> None:
    a, b = _rows(4), _rows(4)
    b.width[:] = 2.0
    merged = merge(a, b, PIGEONHOLE_CELLS)
    other = [i for i in range(len(CELLS)) if i not in PIGEONHOLE_CELLS]
    np.testing.assert_array_equal(merged.width[:, list(PIGEONHOLE_CELLS)], 2.0)
    np.testing.assert_array_equal(merged.width[:, other], a.width[:, other])
    b.uses_fallback[0] = not a.uses_fallback[0]
    with pytest.raises(ValueError, match="same corpora"):
        merge(a, b, PIGEONHOLE_CELLS)
