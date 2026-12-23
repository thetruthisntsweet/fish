"""Tests for fish_research.confirmatory.family (subtask 3): Holm across H1a, H2a and H2c, the
verdicts, untestable tests entering with p = 1, and the bootstrap companion's robustness
concerns (Research Questions §5.4; D142, D143, D160)."""

from dataclasses import replace

import numpy as np
import pytest

from fish_research.confirmatory.bootstrap import Bootstrap
from fish_research.confirmatory.family import ALPHA, FAMILY, H2aChecks, decide, holm
from fish_research.confirmatory.twoway import Result

NAN = float("nan")


def _result(sides: str, p: float, testable: bool = True, estimate: float = 0.1) -> Result:
    reason = None if testable else "the denominator is zero"
    value = p if testable else 1.0
    return Result(sides, "normal", estimate, testable, reason, 0.05,  # type: ignore[arg-type]
                  value, NAN, (NAN, NAN), (NAN, NAN), None, False, 30, 60)  # fmt: skip


def _family(p1: float, p2: float, p3: float, **untestable: bool) -> dict[str, Result]:
    return {
        "H1a": _result("one", p1, not untestable.get("H1a", False)),
        "H2a": _result("one", p2, not untestable.get("H2a", False)),
        "H2c": _result("two", p3, not untestable.get("H2c", False)),
    }


def _companion(sides: str, p: float, available: bool = True) -> Bootstrap:
    reason = None if available else "a resampled ratio is undefined"
    return Bootstrap(sides, 0.1, available, reason, 10_000, 1,  # type: ignore[arg-type]
                     p if available else NAN, 0.05, (NAN, NAN), (NAN, NAN))  # fmt: skip


def test_holm_by_hand() -> None:
    # sorted 0.01, 0.02, 0.04: 3*0.01=0.03, 2*0.02=0.04, 1*0.04=0.04
    assert holm({"H1a": 0.02, "H2a": 0.01, "H2c": 0.04}) == pytest.approx(
        {"H1a": 0.04, "H2a": 0.03, "H2c": 0.04}
    )
    # sorted 0.001, 0.03, 0.04: 0.003, 2*0.03=0.06, then max(0.06, 0.04)=0.06 (monotone)
    assert holm({"H1a": 0.001, "H2a": 0.04, "H2c": 0.03}) == pytest.approx(
        {"H1a": 0.003, "H2a": 0.06, "H2c": 0.06}
    )
    assert holm({"H1a": 0.9, "H2a": 0.8, "H2c": 0.5}) == pytest.approx(
        {"H1a": 1.0, "H2a": 1.0, "H2c": 1.0}
    )


def test_verdicts_follow_the_adjusted_p() -> None:
    d = decide(_family(0.01, 0.02, 0.04))  # type: ignore[arg-type]
    assert [d[h].verdict for h in FAMILY] == ["supported", "supported", "supported"]
    d = decide(_family(0.001, 0.04, 0.03))  # type: ignore[arg-type]
    assert [d[h].verdict for h in FAMILY] == ["supported", "not supported", "not supported"]


def test_an_untestable_hypothesis_enters_with_p_one() -> None:
    d = decide(_family(0.01, 0.02, 0.0, H2c=True))  # type: ignore[arg-type]
    assert d["H2c"].verdict == "not testable"
    assert d["H2c"].holm == 1.0
    # H1a: 3 * 0.01 = 0.03; H2a: max(0.03, 2 * 0.02) = 0.04 - the untestable one still counts
    assert d["H1a"].holm == pytest.approx(0.03)
    assert d["H2a"].holm == pytest.approx(0.04)


def test_the_family_and_sides_are_checked() -> None:
    family = _family(0.1, 0.1, 0.1)
    with pytest.raises(ValueError, match="family"):
        decide({k: v for k, v in family.items() if k != "H2c"})  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="two-sided"):
        decide(family | {"H2c": replace(family["H2c"], sides="one")})  # type: ignore[arg-type]


def test_the_companion_raises_concerns_but_never_changes_a_verdict() -> None:
    companions = {"H1a": _companion("one", 0.30), "H2a": _companion("one", 0.01),
                  "H2c": _companion("two", NAN, available=False)}  # fmt: skip
    d = decide(_family(0.001, 0.002, 0.003), companions)  # type: ignore[arg-type]
    assert d["H1a"].concern == "the game-level bootstrap disagrees"
    assert d["H2a"].concern is None
    assert d["H2c"].concern == "the game-level bootstrap is unavailable"
    assert all(d[h].verdict == "supported" for h in FAMILY)


def test_holm_holds_the_family_wise_error_rate() -> None:
    """Three true nulls with uniform p-values: at most 0.05 + 2 Monte Carlo SEs of 20,000
    families reject any."""
    rng = np.random.default_rng(1)
    p = rng.uniform(size=(20_000, 3))
    any_rejected = 0
    for row in p:
        adjusted = holm(dict(zip(FAMILY, row.tolist(), strict=True)))
        any_rejected += min(adjusted.values()) <= ALPHA
    rate = any_rejected / 20_000
    assert rate <= ALPHA + 2 * (ALPHA * (1 - ALPHA) / 20_000) ** 0.5


PASSED = H2aChecks(
    {"random": -0.001, "random set, then card": 0.004}, {"fuller sets": 0.06}, size_holds=True
)


def test_h2a_must_beat_its_checks_as_well() -> None:
    """D160: the estimate above the largest upper bound, 0.004, not only above zero."""
    family = _family(0.001, 0.002, 0.003)
    assert (PASSED.failed, PASSED.floor) == ((), 0.004)
    for estimate, verdict in (
        (0.1, "supported"),
        (0.004, "not supported"),
        (0.001, "not supported"),
    ):
        family["H2a"] = _result("one", 0.002, estimate=estimate)
        d = decide(family, None, PASSED)  # type: ignore[arg-type]
        assert d["H2a"].verdict == verdict
        assert d["H2a"].holm == pytest.approx(0.004)
        assert (d["H1a"].verdict, d["H2c"].verdict) == ("supported", "supported")
    family["H2a"] = _result("one", 0.2)
    assert decide(family, None, PASSED)["H2a"].verdict == "not supported"  # type: ignore[arg-type]
    assert H2aChecks({"random": -0.1}, {"fuller sets": 0.06}, size_holds=True).floor == 0


@pytest.mark.parametrize(
    ("blind", "using", "size_holds", "failed"),
    [
        ({"a": 0.01, "x": 0.0}, 0.06, True, ("a",)),
        ({"a": 0.0}, 0.01, True, ("y",)),
        ({"a": 0.0}, 0.06, False, ("the null simulation",)),
        ({"a": NAN}, NAN, True, ("a", "y")),
    ],
)
def test_a_failed_check_makes_h2a_not_interpretable(
    blind: dict[str, float], using: float, size_holds: bool, failed: tuple[str, ...]
) -> None:
    """It enters Holm with p = 1, which can only make the others stricter."""
    checks = H2aChecks(blind, {"y": using}, size_holds=size_holds)
    d = decide(_family(0.02, 0.0001, 0.03), None, checks)  # type: ignore[arg-type]
    assert checks.failed == failed
    assert (d["H2a"].verdict, d["H2a"].holm) == ("not interpretable", 1.0)
    assert [d["H1a"].holm, d["H2c"].holm] == pytest.approx([0.06, 0.06])


def test_an_untestable_h2a_stays_untestable() -> None:
    d = decide(_family(0.01, 0.0, 0.03, H2a=True), None, PASSED)  # type: ignore[arg-type]
    assert d["H2a"].verdict == "not testable"


def test_h2as_checks_need_both_kinds_of_asker() -> None:
    with pytest.raises(ValueError, match="hand-blind and hand-using"):
        H2aChecks({}, {"y": 0.06}, size_holds=True)
