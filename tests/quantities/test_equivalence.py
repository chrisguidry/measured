from decimal import Decimal, localcontext
from math import inf, isclose, nextafter, pi

import pytest
from hypothesis import example, given
from hypothesis.strategies import integers

from measured import Length, Unit, conversions
from measured.iec import Bit, Gibi, Shannon
from measured.si import Giga, Hour, Liter, Meter, Micro, Milli, Minute, Second
from measured.us import Foot, Gallon, Inch, Pint, Quart


@given(n=integers(-(10**6), 10**6))
@example(n=1)
def test_feet_inches_and_meters_agree(n: int) -> None:
    feet = n * Foot
    inches = 12 * n * Inch
    meters = (3048 * n / 10_000) * Meter

    assert feet == inches == meters == feet
    assert feet.in_unit(Meter).magnitude == meters.magnitude
    assert inches.in_unit(Meter).magnitude == meters.magnitude


@given(feet=integers(2**53, 10**100))
@example(feet=2**53)
def test_one_extra_micrometer_remains_distinct(feet: int) -> None:
    shorter = feet * Foot
    longer = (304_800 * feet + 1) * (Micro * Meter)

    assert shorter < longer
    assert longer > shorter
    assert shorter != longer


@given(feet=integers(-(10**6), 10**6))
@example(feet=9)
def test_feet_per_hour_round_only_once_in_millimeters_per_second(feet: int) -> None:
    speed = (feet * Foot / Hour).in_unit(Milli * Meter / Second)

    assert speed.magnitude == feet * 3048 / 36_000


@given(feet=integers(1, 10_000))
@example(feet=193)
@example(feet=5625)
def test_decimal_feet_round_only_once(feet: int) -> None:
    with localcontext() as context:
        context.prec = 4
        meters = (Decimal(feet) * Foot).in_unit(Meter)

        assert meters.magnitude == Decimal(3048 * feet) / 10_000


@given(hours=integers(1, 10_000))
@example(hours=278)
def test_decimal_hours_compare_exactly_to_integer_seconds(hours: int) -> None:
    with localcontext() as context:
        context.prec = 4
        duration = Decimal(hours) * Hour

        assert duration == (3600 * hours) * Second
        assert duration < (3600 * hours + 1) * Second


@given(minutes=integers(-(10**6), 10**6))
@example(minutes=33)
def test_equivalent_durations_compare_the_same_to_a_float(minutes: int) -> None:
    hours = (minutes / 60) * Hour
    left = minutes * Minute
    right = (60 * minutes) * Second

    assert hours == left == right == hours
    assert (hours < left) == (hours < right)
    assert (hours > left) == (hours > right)


@given(seconds=integers(-(10**6), 10**6))
@example(seconds=3)
def test_neighboring_floats_straddle_the_exact_duration(seconds: int) -> None:
    hours = seconds / 3600
    earlier = nextafter(hours, -inf) * Hour
    later = nextafter(hours, inf) * Hour

    assert earlier < seconds * Second < later


@given(n=integers(-(10**6), 10**6))
@example(n=1)
def test_feet_meters_and_millimeters_compare_transitively(n: int) -> None:
    feet = n * Foot
    meters = (n * 3048 / 10_000) * Meter
    millimeters = (n * 3048 / 10) * (Milli * Meter)

    assert feet == meters == millimeters == feet


@given(n=integers(-(10**6), 10**6))
@example(n=7)
@example(n=22066)
def test_meters_feet_and_inches_compare_transitively(n: int) -> None:
    meters = n * Meter
    feet = (1250 * n / 381) * Foot
    inches = (5000 * n / 127) * Inch

    assert meters == feet == inches == meters


def test_one_inch_agrees_in_feet_and_meters() -> None:
    assert 1 * Inch == (1 / 12) * Foot == 0.0254 * Meter == 1 * Inch


def test_subnormal_magnitudes_remain_nonzero() -> None:
    smallest = nextafter(0.0, inf) * Hour

    assert 0 * Second < smallest < 1e-308 * Second


def test_an_infinite_zero_point_overflows() -> None:
    scale = Length.unit("infinite offset", "infinite-offset")

    with pytest.raises(OverflowError):
        conversions.translate(scale, inf * Meter)


def test_decimal_digits_beyond_float_precision_still_count() -> None:
    just_over_a_foot = Decimal("0.30480000000000000000001") * Meter

    assert 1 * Foot < just_over_a_foot


@pytest.mark.parametrize(
    "count, unit, liters",
    [
        (1, Pint, 0.473176473),
        (1, Quart, 0.946352946),
        (501_073, Pint, 237095.954855529),
        (337_817, Quart, 319694.113158882),
        (3, Gallon, 11.356235352),
        (5507, Gallon, 20846.262694488),
    ],
)
def test_liquid_measures_agree_with_their_decimal_liters(
    count: int, unit: Unit, liters: float
) -> None:
    measure = count * unit

    assert measure == liters * Liter == measure.in_unit(Liter)
    assert (liters * Liter).in_unit(unit).magnitude == count


@pytest.mark.parametrize("unit", [Bit, Shannon])
def test_decimal_and_float_readings_agree_on_the_same_scale(unit: Unit) -> None:
    exact = Decimal("0.3048") * Bit
    rounded = 0.3048 * unit

    assert exact == rounded == exact
    assert not exact < rounded
    assert not rounded < exact


@pytest.mark.parametrize(
    "reading",
    [
        "9.1234567",
        "10.1234567",
        "1125899906842624.2",  # A float step here is a quarter meter.
        "0.123456789",  # 13566680/109890109 also rounds to this float.
    ],
)
def test_decimal_reading_keeps_all_its_digits(reading: str) -> None:
    assert float(reading) * Meter == Decimal(reading) * Meter


def test_approximate_equality_does_not_turn_pi_into_a_recurring_fraction() -> None:
    class Approximate(float):
        def __eq__(self, other: object) -> bool:
            return isinstance(other, float) and isclose(self, other)

    reading = Approximate(pi)
    length = Decimal(1) * Meter

    assert reading == 312_689 / 99_532
    assert (length * reading).magnitude == Decimal(str(pi))


# In this range a recurring fraction differs from any eight-place decimal
# by at least 1e-11, more than a float step. Nine places suffice for 1000³.
@given(numerator=integers(-1000, 1000), denominator=integers(1, 1000))
@example(numerator=-610, denominator=987)
def test_scaling_by_a_fraction_recovers_whole_meters(
    numerator: int, denominator: int
) -> None:
    length = Decimal(denominator) * Meter

    assert (length * (numerator / denominator)).magnitude == numerator


# For |p| ≤ 40 a float step at p/q is at most 40 × 2⁻⁵²/q < 10⁻¹⁴/q.
# A distinct decimal needs at least 15 places, enough for q³ ≤ 10¹⁵.
@given(numerator=integers(-40, 40), denominator=integers(10_001, 100_000))
# These fractions differ from their floats by 49,459 / 99,855 of a step.
@example(numerator=-698_986, denominator=99_855)
@example(numerator=698_986, denominator=99_855)
# The reciprocal of the preceding remainder rounds to 196,773.
@example(numerator=366_823, denominator=196_772)
@example(numerator=-366_823, denominator=196_772)
def test_scaling_recovers_whole_meters_with_large_denominators(
    numerator: int, denominator: int
) -> None:
    length = Decimal(denominator) * Meter

    assert (length * (numerator / denominator)).magnitude == numerator


@pytest.mark.parametrize(
    "numerator, denominator, meters",
    [
        # Each pair straddles the cube root of the decimal denominator.
        (-4855, 215_443, Decimal(-4855)),
        (-4855, 215_444, Decimal("-0.0225348582462264") * 215_444),
        (5, 46_415_888, Decimal(5)),
        (5, 46_415_889, Decimal("1.0772173296088329e-7") * 46_415_889),
    ],
)
def test_fractional_meters_at_the_precision_limit(
    numerator: int, denominator: int, meters: Decimal
) -> None:
    length = Decimal(denominator) * Meter

    assert (length * (numerator / denominator)).magnitude == meters


@given(
    a=integers(-840 * 2**14, 840 * 2**14),
    b=integers(-840 * 2**14, 840 * 2**14),
)
@example(a=840 * 2**14 - 1, b=1)
@example(a=840 * 2**14, b=-1)
@example(a=280, b=120)
def test_adding_fractional_meters_rounds_once(a: int, b: int) -> None:
    left = (a / 840) * Meter
    right = (b / 840) * Meter

    assert (left + right).magnitude == (a + b) / 840
    assert (left - right).magnitude == (a - b) / 840


def test_a_neighbor_of_a_fraction_is_still_distinct() -> None:
    reading = 25 / 840
    neighbor = nextafter(reading, inf)

    assert neighbor * 840 == 25
    assert (neighbor * Meter - reading * Meter).magnitude > 0


def test_fractional_hours_convert_to_the_seconds_they_equal() -> None:
    hours = 0.55 * Hour

    assert hours == 1980 * Second
    assert hours.in_unit(Second).magnitude == 1980


def test_overflowing_float_conversion_returns_decimal() -> None:
    seconds = (1e308 * Hour).in_unit(Second)

    assert seconds.magnitude == Decimal.from_float(1e308) * 3600


def test_subnormal_float_conversion_preserves_binary_spacing() -> None:
    smallest = nextafter(0.0, inf)

    assert (smallest * Hour).in_unit(Second).magnitude == 3600 * smallest


@given(gigabits=integers(-1024, 1024))
@example(gigabits=1)
def test_binary_fraction_of_a_gibibit_keeps_every_bit(gigabits: int) -> None:
    size = gigabits * (Giga * Bit)
    binary = size.in_unit(Gibi * Bit)

    assert size == binary
    assert binary.in_unit(Bit).magnitude == gigabits * 10**9


def test_binary_readings_at_the_change_in_float_spacing() -> None:
    # Just below 1 the step is half as large, so the exact denominator
    # 2**26 fits the inference bound only on that side.
    below = 1 - 2**-26
    above = 1 + 2**-26

    assert below * Meter == Decimal.from_float(below) * Meter
    assert above * Meter == Decimal(str(above)) * Meter


def test_binary_reading_in_scientific_notation_keeps_every_bit() -> None:
    value = 2**-27

    assert value * Meter == Decimal.from_float(value) * Meter


def test_binary_readings_near_the_smallest_fixed_point_values() -> None:
    exact = 2**-13 + 2**-32
    rounded = 2**-13 + 2**-33

    assert exact * Meter == Decimal.from_float(exact) * Meter
    assert rounded * Meter == Decimal(str(rounded)) * Meter
