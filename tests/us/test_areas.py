from fractions import Fraction

import pytest
from hypothesis import example, given
from hypothesis.strategies import integers

from measured import Quantity, Unit
from measured.si import Hour, Meter
from measured.us import (
    Acre,
    Chain,
    Foot,
    League,
    Mile,
    Rod,
    Section,
    StatuteMile,
    SurveyFoot,
    SurveyTownship,
)


@pytest.mark.parametrize(
    "left, right",
    [
        (1 * Chain**2, 4356 * SurveyFoot**2),
        (1 * Chain**2, 16 * Rod**2),
        (1 * Acre, 43560 * Foot**2),
        (1 * Section, 640 * Acre),
        (1 * Section, 1 * Mile**2),
        (1 * SurveyTownship, 36 * Section),
        (1 * StatuteMile**2, 6400 * Chain**2),
        (1 * League**2, 9 * StatuteMile**2),
    ],
)
def test_areas_equal(left: Quantity, right: Quantity) -> None:
    assert left == right, (
        f"{left} != {right.in_unit(left.unit)} or {right} != {left.in_unit(right.unit)}"
    )
    assert right == left, (
        f"{right} != {left.in_unit(right.unit)} or {left} != {right.in_unit(left.unit)}"
    )


@pytest.mark.parametrize(
    "unit, acres", [(Acre, 1), (Section, 640), (SurveyTownship, 36 * 640)]
)
@given(n=integers(1, 10**6))
@example(n=1)
def test_areas_in_square_meters(unit: Unit, acres: int, n: int) -> None:
    square_meters = n * acres * Fraction("4046.8564224")

    assert (n * unit).in_unit(Meter**2).magnitude == float(square_meters)
    assert (n * acres * Acre).in_unit(Meter**2).magnitude == float(square_meters)


@pytest.mark.parametrize(
    "unit, survey_unit, count",
    [
        (Acre, Chain**2, 10),
        (Section, StatuteMile**2, 1),
        (SurveyTownship, League**2, 4),
    ],
)
@given(n=integers(1, 10**6))
@example(n=1)
def test_areas_and_rates_in_survey_units(
    unit: Unit, survey_unit: Unit, count: int, n: int
) -> None:
    feet_in_survey_feet = Fraction("0.3048") / Fraction(1200, 3937)
    expected = float(n * count * feet_in_survey_feet**2)
    area = n * unit

    assert area.in_unit(survey_unit).magnitude == expected
    assert (area / Hour).in_unit(survey_unit / Hour).magnitude == expected
