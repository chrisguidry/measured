# https://en.wikipedia.org/wiki/Abelian_group

from decimal import Decimal

import pytest
from hypothesis import example, given
from hypothesis.strategies import integers

from measured import Quantity, Unit, conversions
from measured.hypothesis import base_units
from measured.si import Hertz, Meter, Milli, Minute, Second
from measured.us import Foot, Inch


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


@given(seconds=integers(-1_000_000, 1_000_000), minutes=integers(-1_000_000, 1_000_000))
def test_arithmetic_keeps_the_left_unit(seconds: int, minutes: int) -> None:
    total = seconds * Second + minutes * Minute
    difference = seconds * Second - minutes * Minute
    assert total.unit is Second
    assert total.magnitude == seconds + 60 * minutes
    assert difference.unit is Second
    assert difference.magnitude == seconds - 60 * minutes
