import pytest

from measured import Length, Quantity, approximately
from measured.si import Kilo, Meter, Micro, Milli
from measured.us import (
    Cable,
    Chain,
    Fathom,
    Foot,
    Furlong,
    Inch,
    League,
    Link,
    Mile,
    NauticalMile,
    Pica,
    Point,
    Rod,
    StatuteMile,
    SurveyFoot,
    Yard,
)


def test_point() -> None:
    assert Point.name == "point"
    assert Point.symbol == "p."
    assert Point.dimension is Length

    assert 1 * Point == (1 / 12) * Pica
    assert 1 * Point == approximately((1 / 72) * Inch)
    assert 1 * Point == (127 / 360 * Milli * Meter)
    assert 1 * Point == approximately(352.778 * Micro * Meter, within=7e-7)


def test_pica() -> None:
    assert Pica.name == "pica"
    assert Pica.symbol == "P."
    assert Pica.dimension is Length

    assert 1 * Pica == 12 * Point
    assert 1 * Pica == (1 / 6) * Inch
    assert 1 * Pica == approximately(4.233 * Milli * Meter, within=8e-5)


def test_inch() -> None:
    assert Inch.name == "inch"
    assert Inch.symbol == "in."
    assert Inch.dimension is Length

    assert 1 * Inch == 72 * Point
    assert 1 * Inch == 6 * Pica
    assert 1 * Inch == (1 / 12) * Foot
    assert 1 * Inch == (1 / 36) * Yard
    assert 1 * Inch == 25.4 * Milli * Meter


def test_foot() -> None:
    assert Foot.name == "foot"
    assert Foot.symbol == "ft."
    assert Foot.dimension is Length

    assert 1 * Foot == approximately(864 * Point)
    assert 1 * Foot == 72 * Pica
    assert 1 * Foot == 12 * Inch
    assert 1 * Foot == (1 / 3) * Yard
    assert 1 * Foot == 0.3048 * Meter


def test_yard() -> None:
    assert Yard.name == "yard"
    assert Yard.symbol == "yd."
    assert Yard.dimension is Length

    assert 1 * Yard == 36 * Inch
    assert 1 * Yard == 3 * Foot
    assert 1 * Yard == 0.9144 * Meter


def test_mile() -> None:
    assert Mile.name == "mile"
    assert Mile.symbol == "mi."
    assert Mile.dimension is Length

    assert 1 * Mile == 5280 * Foot
    assert 1 * Mile == 1760 * Yard
    assert 1 * Mile == 1.609344 * Kilo * Meter


def test_ordering() -> None:
    assert 1 * Point < 1 * Pica
    assert 1 * Pica < 1 * Inch
    assert 1 * Inch < 1 * Foot
    assert 1 * Foot < 1 * Yard
    assert 1 * Yard < 1 * Meter
    assert 1 * Kilo * Meter < 1 * Mile


def test_survey_measures() -> None:
    assert 1 * Link == 792 / 3937 * Meter
    assert 1 * Link == approximately(0.2011684 * Meter)

    assert 1 * SurveyFoot == 1200 / 3937 * Meter
    assert 1 * SurveyFoot == approximately(0.3048006 * Meter)

    assert 1 * Rod == (19800 / 3937) * Meter
    assert 1 * Rod == approximately(5.0292100 * Meter)

    assert 1 * Chain == (79200 / 3937) * Meter
    assert 1 * Chain == approximately(20.1168402 * Meter)

    assert 1 * Furlong == (792 / 3937) * Kilo * Meter
    assert 1 * Furlong == approximately(201.1684023 * Meter)

    assert 1 * StatuteMile == (6336 / 3937) * Kilo * Meter
    assert 1 * StatuteMile == approximately(1609.3472186 * Meter)

    assert 1 * League == (19008 / 3937) * Kilo * Meter
    assert 1 * League == approximately(4828.0416560 * Meter)


@pytest.mark.parametrize(
    "left, right",
    [
        (1 * Fathom, 2 * Yard),
        (1 * Fathom, 1.8288 * Meter),
        (1 * NauticalMile, 1.852 * Kilo * Meter),
    ],
)
def test_nautical_measures_equal(left: Quantity, right: Quantity) -> None:
    assert left == right, f"{left} != {right.in_unit(left.unit)}"
    assert right == left, f"{right} != {left.in_unit(right.unit)}"


@pytest.mark.parametrize(
    "left, right, within",
    [
        (1 * Cable, 0.219456 * Kilo * Meter, 1e-6),
        (1 * NauticalMile, 1.151 * Mile, 1e-3),
    ],
)
def test_nautical_measures_approximate(
    left: Quantity, right: Quantity, within: float
) -> None:
    assert left == approximately(right, within)
    assert right == approximately(left, within)


def test_survey_lengths_use_survey_feet_consistently() -> None:
    assert 50 * Link == 33 * SurveyFoot
    assert (50 * Link).in_unit(Foot).magnitude == pytest.approx(
        33 * 1200 / 3937 / 0.3048, rel=1e-13
    )
    assert (40 * Rod).in_unit(Mile).magnitude == pytest.approx(
        40 * 19800 / 3937 / 1609.344, rel=1e-13
    )


def test_survey_foot_conversion_avoids_intermediate_overflow() -> None:
    meters = (1e308 * SurveyFoot).in_unit(Meter)
    assert meters.magnitude == pytest.approx(1e308 * (1200 / 3937))
