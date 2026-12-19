# https://en.wikipedia.org/wiki/Abelian_group

from decimal import Decimal, Inexact, Rounded, localcontext
from fractions import Fraction
from math import copysign, inf, isnan, nextafter, ulp
from sys import float_info

import pytest
from hypothesis import example, given
from hypothesis.strategies import floats, integers

from measured import Prefix, Quantity, Unit, conversions
from measured.hypothesis import base_units
from measured.si import Celsius, Hertz, Kilo, Meter, Milli, Minute, Second
from measured.us import Fahrenheit, Foot, Inch


@pytest.mark.parametrize(
    "a, b, c",
    [
        (2 * Meter, 3 * Meter, 4 * Meter),
        (2 * Hertz, 3 * Hertz, 4 * Hertz),
        (2 * Meter / Second, 3 * Meter / Second, 4 * Meter / Second),
        (2 * Meter**2, 3 * Meter**2, 4 * Meter**2),
    ],
)
def test_abelian_addition_associativity(a: Quantity, b: Quantity, c: Quantity) -> None:
    assert (a + b) + c == a + (b + c)


@pytest.mark.parametrize(
    "a",
    [
        2 * Meter,
        3 * Hertz,
        4 * Meter / Second,
        5 * Meter**2,
    ],
)
def test_abelian_addition_identity(a: Quantity) -> None:
    identity = 0 * a.unit
    inverse = -a

    assert identity + a == a
    assert a + identity == a

    assert a - identity == a
    assert identity - a == inverse


@pytest.mark.parametrize(
    "a",
    [
        2 * Meter,
        3 * Hertz,
        4 * Meter / Second,
        5 * Meter**2,
    ],
)
def test_abelian_addition_inverse(a: Quantity) -> None:
    identity = 0 * a.unit
    inverse = -a

    assert inverse + a == a + inverse
    assert inverse + a == identity


@pytest.mark.parametrize(
    "a, b",
    [
        (2 * Meter, 3 * Meter),
        (2 * Hertz, 3 * Hertz),
        (2 * Meter / Second, 3 * Meter / Second),
        (2 * Meter**2, 3 * Meter**2),
    ],
)
def test_abelian_addition_commutativity(a: Quantity, b: Quantity) -> None:
    assert a + b == b + a


@pytest.mark.parametrize(
    "a, b, c",
    [
        (1 * Meter, 2 * Foot, 1.6096 * Meter),
        (1 * Meter, 2 * Inch, 1.0508 * Meter),
        (2 * Meter / Second, 30 * Foot / Minute, 2.1524 * Meter / Second),
    ],
)
def test_addition_of_different_units(a: Quantity, b: Quantity, c: Quantity) -> None:
    assert a + b == c


@pytest.mark.parametrize(
    "left, right, expected_type",
    [
        (1 * Second, 1 * Minute, int),
        (1 * Second, 1.0 * Minute, float),
        (1.0 * Second, 1 * Minute, float),
        (1.0 * Second, Decimal(1) * Minute, Decimal),
    ],
)
def test_both_operands_determine_the_type_of_a_whole_sum(
    left: Quantity, right: Quantity, expected_type: type
) -> None:
    total = left + right

    assert total.magnitude == 61
    assert isinstance(total.magnitude, expected_type)


def test_addition_requires_same_dimension() -> None:
    with pytest.raises(conversions.ConversionNotFound):
        _ = (1 * Meter) + (1 * Second)


@pytest.mark.parametrize(
    "a, b, c",
    [
        (1 * Meter, 2 * Foot, 0.3904 * Meter),
        (1 * Meter, 2 * Inch, 0.9492 * Meter),
        (2 * Meter / Second, 30 * Foot / Minute, 1.8476 * Meter / Second),
    ],
)
def test_subtraction_of_different_units(a: Quantity, b: Quantity, c: Quantity) -> None:
    assert a - b == c, str(a - b)


def test_subtraction_requires_same_dimension() -> None:
    with pytest.raises(conversions.ConversionNotFound):
        _ = (1 * Meter) - (1 * Second)


@given(a=integers(-(2**52), 2**52), b=integers(-(2**52), 2**52), unit=base_units())
def test_integer_arithmetic_in_the_same_unit(a: int, b: int, unit: Unit) -> None:
    assert (a * unit + b * unit).magnitude == a + b
    assert (a * unit - b * unit).magnitude == a - b


@given(a=integers(-(10**12), 10**12), b=integers(-(10**12), 10**12))
@example(a=2**26 * 10_000 - 1, b=2**26 * 10_000)
@example(a=3, b=6)
def test_four_decimal_places_round_only_after_arithmetic(a: int, b: int) -> None:
    left = (a / 10_000) * Meter
    right = (b / 10_000) * Meter

    assert (left + right).magnitude == (a + b) / 10_000
    assert (left - right).magnitude == (a - b) / 10_000


@given(a=integers(-10_000, 10_000), b=integers(-10_000, 10_000))
@example(a=1, b=3)
@example(a=4, b=9)
@example(a=5, b=4)
def test_thirds_and_sevenths_round_only_after_arithmetic(a: int, b: int) -> None:
    left = (a / 3) * Meter
    right = (b / 7) * Meter

    assert (left + right).magnitude == (7 * a + 3 * b) / 21
    assert (left - right).magnitude == (7 * a - 3 * b) / 21


@pytest.mark.parametrize(
    "a, b, expected",
    [
        # Scaling 0.0003 falls just short of 3. Its neighbors must
        # still be distinct from it when the readings nearly cancel.
        (nextafter(0.0003, inf), -0.0003, 3e-20),
        (nextafter(0.0003, 0.0), -0.0003, -1e-19),
        # Multiplication by 10,000 rounds the first reading to 9.
        (0.0009000000000000001, -0.0009, 1e-19),
        # The binary sum is exactly 1, where the step below is smaller.
        (0.722551319038855, 0.27744868096114494, 0.9999999999999999),
        # The binary sum already rounded before the step doubled.
        (1.2955072937731973, 1.6791667796454433, 2.9746740734186408),
    ],
)
def test_addition_preserves_digits_near_rounding_boundaries(
    a: float, b: float, expected: float
) -> None:
    assert (a * Meter + b * Meter).magnitude == expected
    assert (a * Meter - (-b) * Meter).magnitude == expected


def test_an_approximate_prefix_keeps_binary_float_arithmetic() -> None:
    unit = Prefix(10, 0.5) * Meter

    assert (0.1 * unit + 0.2 * unit).magnitude == 0.1 + 0.2
    assert (0.3 * unit - 0.2 * unit).magnitude == 0.3 - 0.2


def test_infinite_readings_in_one_unit() -> None:
    length = inf * Meter

    assert (length + length).magnitude == inf
    assert isnan((length - length).magnitude)


def test_adding_negative_zeroes_gives_positive_zero() -> None:
    zero = -0.0 * Meter

    assert copysign(1, (zero + zero).magnitude) == 1
    assert copysign(1, (zero - 0.0 * Meter).magnitude) == 1


@given(value=floats(allow_nan=False, allow_infinity=False))
@example(value=1 / 3)
@example(value=ulp(0.0))
def test_opposite_float_readings_cancel_exactly(value: float) -> None:
    length = value * Meter

    assert (length + (-value) * Meter).magnitude == 0.0
    assert (length - length).magnitude == 0.0


@given(n=integers(2**53, 2**63), unit=base_units())
@example(n=2**53, unit=Meter)
def test_adding_one_to_a_large_integer(n: int, unit: Unit) -> None:
    assert (n * unit + 1 * unit).magnitude == n + 1


@given(n=integers(2**53, 2**63), unit=base_units())
@example(n=2**53 + 2, unit=Meter)
def test_subtracting_one_from_a_large_integer(n: int, unit: Unit) -> None:
    assert (n * unit - 1 * unit).magnitude == n - 1


@given(n=integers(-(10**100), 10**100))
@example(n=2**45)
def test_cancelling_large_lengths_retains_the_last_millimeter(n: int) -> None:
    longer = n * Meter
    shorter = (1000 * n - 1) * (Milli * Meter)

    assert longer > shorter
    assert (longer - shorter).magnitude == 0.001
    assert (shorter - longer).magnitude == -1
    assert (longer + -shorter).magnitude == 0.001


def test_float_and_integer_lengths_cancel_before_rounding() -> None:
    longer = (10**20 + 1) * Meter
    shorter = 1e17 * (Kilo * Meter)

    difference = longer - shorter

    assert type(difference.magnitude) is float
    assert difference.magnitude == 1.0
    assert (shorter - longer).magnitude == -0.001
    assert (longer + -shorter).magnitude == 1.0


@given(seconds=integers(-1_000_000, 1_000_000), minutes=integers(-1_000_000, 1_000_000))
def test_arithmetic_keeps_the_left_unit(seconds: int, minutes: int) -> None:
    total = seconds * Second + minutes * Minute
    difference = seconds * Second - minutes * Minute
    assert total.unit is Second
    assert total.magnitude == seconds + 60 * minutes
    assert difference.unit is Second
    assert difference.magnitude == seconds - 60 * minutes


@given(c=integers(-10000, 10000), f=integers(-10000, 10000))
@example(c=1, f=322)
def test_temperature_arithmetic_rounds_once(c: int, f: int) -> None:
    left = (c / 10) * Celsius
    right = (f / 10) * Fahrenheit
    converted = Fraction(f - 320, 18)

    assert (left + right).magnitude == float(Fraction(c, 10) + converted)
    assert (left - right).magnitude == float(Fraction(c, 10) - converted)


@given(n=integers(1, 499))
def test_negative_difference_underflows_to_negative_zero(n: int) -> None:
    difference = 0.0 * Meter - (n * ulp(0.0)) * (Milli * Meter)

    assert difference.magnitude == 0.0
    assert copysign(1, difference.magnitude) == -1


def test_overflowing_float_sum_rounds_in_the_decimal_context() -> None:
    length = float_info.max * Meter
    with localcontext() as context:
        context.prec = 10
        context.clear_flags()
        total = length + length

        assert total.magnitude == Decimal("3.595386270E+308")
        assert context.flags[Inexact]
        assert context.flags[Rounded]
