from decimal import Decimal
from math import copysign

import pytest

from measured import (
    Area,
    Length,
    Mass,
    Number,
    Numeric,
    One,
    Pressure,
    Quantity,
    Unit,
    approximately,
    conversions,
)
from measured.astronomical import JulianYear
from measured.geometry import π
from measured.physics import gₙ
from measured.si import (
    Ampere,
    Celsius,
    Degree,
    Hour,
    Kelvin,
    Meter,
    Milli,
    Minute,
    Newton,
    Pascal,
    Radian,
    Second,
)
from measured.systems import iec
from measured.us import (
    PSI,
    Acre,
    Foot,
    Inch,
    Mile,
    Ounce,
    Pica,
    Pound,
    PoundForce,
    Ton,
    Yard,
)


def test_disallow_self_conversion() -> None:
    with pytest.raises(ValueError, match="unit and itself"):
        Meter.equals(1 * Meter)

    with pytest.raises(ValueError, match="unit and itself"):
        conversions.equate(1 * Meter, 1 * Meter)

    with pytest.raises(ValueError, match="unit and itself"):
        conversions.equate(1 * Meter, 2 * Meter)


def test_disallow_self_zeroing() -> None:
    with pytest.raises(ValueError, match="unit and itself"):
        conversions.translate(Meter, 1 * Meter)


def test_approximating_requires_units_with_conversion() -> None:
    Bogus = Length.unit(name="bogus", symbol="bog")

    one = 1 * Meter
    other = 1 * Bogus

    assert one != other
    assert one != approximately(other)


def test_unit_conversion_must_be_in_same_dimension() -> None:
    with pytest.raises(conversions.ConversionNotFound):
        (1 * Meter).in_unit(Second)


def test_unit_always_converts_to_itself() -> None:
    converted = (10 * Meter).in_unit(Meter)
    assert converted.magnitude == 10
    assert converted.unit == Meter


@pytest.mark.parametrize(
    "meters, millimeters",
    [(0.0009, 0.9), (0.0009000000000000001, 0.9000000000000001)],
)
def test_adjacent_meter_readings_convert_to_distinct_millimeters(
    meters: float, millimeters: float
) -> None:
    assert (meters * Meter).in_unit(Milli * Meter).magnitude == millimeters


def test_conversion_with_exponents() -> None:
    assert (1 * Foot) ** 2 == (12 * Inch) ** 2
    assert 1 * Foot**2 == 144 * Inch**2

    assert (1 * Foot) ** 3 == (12 * Inch) ** 3
    assert 1 * Foot**3 == 1728 * Inch**3


def test_large_powers_ignore_unrelated_astronomical_scales() -> None:
    converted = (1 * Meter**20).in_unit(iec.RackUnit**20)
    assert converted.magnitude == pytest.approx(1 / 0.04445**20, rel=1e-14)


def test_conversion_navigates_multiple_steps() -> None:
    # 1 Yard -> 36 Inch -> 216 Pica
    assert 1 * Yard == approximately(216 * Pica)
    assert 216 * Pica == approximately(1 * Yard)


@pytest.mark.parametrize("n", [11, 2**53 + 1, 10**400])
def test_integer_conversion_keeps_every_digit(n: int) -> None:
    assert (n * 63360 * Inch).in_unit(Mile).magnitude == n
    assert (n * Mile).in_unit(Inch).magnitude == n * 63360


def test_fractional_result_outside_the_range_of_floats() -> None:
    distance = (10**400 * Inch).in_unit(Foot)
    assert distance.magnitude == Decimal(10**400) / 12


@pytest.mark.parametrize(
    "seconds, expected", [(60, 1), (30, 0.5), (60 * 10**400, 10**400)]
)
def test_integer_readings_preserve_the_type_of_the_converted_result(
    seconds: int, expected: int | float
) -> None:
    duration = seconds * Second
    minutes = duration.in_unit(Minute)
    total = 0 * Minute + duration

    assert minutes.magnitude == total.magnitude == expected
    assert type(minutes.magnitude) is type(total.magnitude) is type(expected)


def test_integer_readings_on_a_decimal_scale_still_produce_decimals() -> None:
    stride = Length.unit("decimal half meter", "decimal-half-meter")
    stride.equals(Decimal("0.5") * Meter)
    distance = 2 * stride

    assert isinstance(distance.in_unit(Meter).magnitude, Decimal)
    assert isinstance((2 * Meter - distance).magnitude, Decimal)


def test_integer_readings_underflow_to_negative_zero() -> None:
    span = Length.unit("long span", "long-span")
    span.equals(2**1075 * Meter)
    distance = -1 * Meter
    converted = distance.in_unit(span)
    total = 0 * span + distance

    assert converted.magnitude == total.magnitude == 0.0
    assert copysign(1, converted.magnitude) == copysign(1, total.magnitude) == -1


def test_prefixes_preserve_integers_outside_the_range_of_floats() -> None:
    distance = 10**400 * Meter
    millimeters = distance.in_unit(Milli * Meter)
    assert millimeters.magnitude == 10**403
    assert millimeters.in_unit(Meter).magnitude == 10**400


def test_decimal_conversion_uses_the_integer_ratio() -> None:
    distance = Decimal("1.2") * Inch
    assert distance.in_unit(Foot).magnitude == Decimal("0.1")


def test_a_float_between_consecutive_minutes_remains_distinct() -> None:
    minutes = 2**53
    hours = (minutes / 60) * Hour

    assert (minutes - 1) * Minute < hours < minutes * Minute
    assert (minutes - 1) * 60 * Second < hours < minutes * 60 * Second


def test_comparing_a_large_float_to_seconds_avoids_overflow() -> None:
    assert 1e308 * Hour < 10**400 * Second


@pytest.mark.parametrize("infinity", [float("inf"), Decimal("Infinity")])
def test_infinite_durations_compare_across_units(infinity: Numeric) -> None:
    assert infinity * Hour > 1 * Minute
    assert infinity * Minute > 1 * Hour


def test_inverse_angle_in_a_compound_unit() -> None:
    converted = (1 * Meter / Degree).in_unit(Meter / Radian)
    assert converted.magnitude == pytest.approx(180 / π.magnitude)


@pytest.mark.parametrize("power", [-1, 2])
def test_powers_of_temperature_use_the_ratio_only(power: int) -> None:
    assert (1 * Celsius**power).in_unit(Kelvin**power).magnitude == 1


def test_redefining_a_scale_updates_the_conversion() -> None:
    scale = Length.scale(5 * Meter, "test scale", "tscale")
    assert (1 * scale).in_unit(Meter).magnitude == 6
    conversions.translate(scale, 3 * Meter)
    assert (1 * scale).in_unit(Meter).magnitude == 4


def test_cancelling_units() -> None:
    speed = 10 * Meter / Second
    time = 1 * Minute
    distance = speed * time
    assert distance.in_unit(Meter) == 600 * Meter


def test_dimensionless_units() -> None:
    assert (π / 2 * Radian).in_unit(Degree) == 90 * Degree


def test_conversions_applied_during_subtraction() -> None:
    first = 2 * Meter / Second
    second = 30 * Foot / Minute
    assert first - second == 1.8476 * Meter / Second


@pytest.mark.parametrize(
    "start, end, magnitude",
    [
        (Foot, Inch, 12.0),
        (Foot**2, Meter**2, 0.09290304),
        (Meter**2, Foot**2, 10.76391041670972),
        (Acre, Foot**2, 43560.0),
        (Foot**2, Inch**2, 144.0),
        (Acre, Inch**2, 43560.0 * 144.0),
        (Inch**2, Foot**2, 0.006944444444444444),
        (Foot**2, Acre, 0.00002295684113865932),
        (Inch**2, Acre, 0.006944444444444444 * 0.00002295684113865932),
        (
            Inch**2 * Foot**2,
            Acre**2,
            (0.006944444444444444 * 0.00002295684113865932) / 43560.0,
        ),
    ],
)
def test_conversion_can_navigate_exponents(
    start: Unit, end: Unit, magnitude: Numeric
) -> None:
    converted = conversions.convert(1 * start, end)
    assert converted.unit == end
    assert converted.magnitude == pytest.approx(magnitude)
    assert converted == approximately(magnitude * end)


def test_backtracking_conversions_with_no_path() -> None:
    # Set up some arbitrary units that don't convert to one another, simulating the
    # situation of acres and square inches
    Inchy = Length.unit("inchy", "inchy")
    Achy = Area.unit("achy", "achy")

    with pytest.raises(conversions.ConversionNotFound):
        conversions.convert(1 * Inchy**2, Achy)

    with pytest.raises(conversions.ConversionNotFound):
        conversions.convert(1 * Achy, Inchy**2)


def test_failing_to_convert_numerator() -> None:
    Gud = Length.unit("goodbye", "goodbye")
    Mun = Length.unit("moon", "moon")

    with pytest.raises(conversions.ConversionNotFound):
        (1 * Gud).in_unit(Mun)


def test_replacing_complex_factors_when_there_are_no_alternatives() -> None:
    # This cover a particular branch through conversions._replace_factors, where there
    # are no alternatives for a given unit
    Krikey = Area.unit("krikey", "krikey")
    Mate = Area.unit("mate", "mate")

    with pytest.raises(conversions.ConversionNotFound):
        (1 * Krikey * Krikey).in_unit(Mate * Mate)


def test_alternatives_available_but_not_better() -> None:
    # This cover a particular branch through conversions._replace_factors, where there
    # are multiple alternatives, but none is particularly better
    Oy = Area.unit("oy", "oy")
    Vey = Area.unit("vey", "vey")
    Oof = Area.unit("oof", "oof")

    Oy.equals(1 * Oof)
    Vey.equals(1 * Oof)

    assert 1 * Oof * Second == 1 * Oy * Second


def test_failing_to_convert_denominator() -> None:
    Flib = Mass.unit("flibbidy", "flibbidy")
    Flob = Mass.unit("flobbidy", "flobbidy")

    assert (Meter / Flib).dimension is (Meter / Flob).dimension

    with pytest.raises(conversions.ConversionNotFound):
        (1 * Meter / Flib).in_unit(Meter / Flob)


def test_ratio_of_compound_rates_is_dimensionless() -> None:
    tons = Quantity(1000, Ton / (Second * Ampere))
    ounces = Quantity(1000, Ounce / (JulianYear * Ampere))

    ratio = (tons / ounces).in_unit(One)

    assert ratio.unit is One
    ounces_per_ton = 2_000 * 16
    seconds_per_year = 365.25 * 24 * 60 * 60
    assert ratio.magnitude == ounces_per_ton * seconds_per_year


def test_failing_to_collapse_dimensions() -> None:
    Jib = Mass.unit("jibbity", "jibbity")
    Job = Mass.unit("jobbity", "jobbity")

    assert (Jib / Job).dimension is Number
    assert (Job / Jib).dimension is Number

    with pytest.raises(conversions.ConversionNotFound):
        ((1 * Jib) / (1 * Job)).in_unit(One)


def test_replacing_multiple_factors() -> None:
    left = 1 * PoundForce * PoundForce
    # Squaring the float reading of standard gravity rounds the last digit.
    right = (Decimal(1) * Pound * gₙ) ** 2

    # These comparisons require replacing the PoundForce unit multiple times
    assert left == right
    assert right == left


PRESSURE_EQUIVALENTS = [
    10000 * Newton / Meter**2,
    10000 * Pascal,
    1.4503774 * PSI,
    1.4503774 * PoundForce / Inch**2,
    208.85434305 * PoundForce / Foot**2,
    22046.226 * (Pound * Meter / Second**2) / Meter**2,
    2048.163 * (Pound * Meter / Second**2) / Foot**2,
    6719.689751 * (Pound * Foot / Second**2) / Foot**2,
    46.664512 * (Pound * Foot / Second**2) / Inch**2,
    167992.2432 * (Pound * Foot / Minute**2) / Inch**2,
    9097695 * PoundForce / Acre,
    89217910.67175 * (Pound * Meter / Second**2) / Acre,
]


@pytest.mark.parametrize("equivalent", PRESSURE_EQUIVALENTS)
def test_converting_pressure_terms_forward(equivalent: Quantity) -> None:
    quantity = 10000 * Newton / Meter**2
    assert quantity.unit.dimension is Pressure

    converted = quantity.in_unit(equivalent.unit)
    assert converted.unit.dimension is Pressure
    assert converted.unit is equivalent.unit
    assert converted.magnitude == pytest.approx(equivalent.magnitude)


@pytest.mark.parametrize("equivalent", PRESSURE_EQUIVALENTS)
def test_converting_pressure_terms_backward(equivalent: Quantity) -> None:
    quantity = 10000 * Newton / Meter**2
    assert quantity.unit.dimension is Pressure

    reversed = equivalent.in_unit(Newton / Meter**2)
    assert reversed.unit.dimension is Pressure
    assert reversed.unit is Newton / Meter**2
    assert reversed.magnitude == pytest.approx(10000)
