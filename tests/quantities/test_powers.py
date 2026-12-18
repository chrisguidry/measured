from decimal import Decimal, localcontext
from math import ldexp

import pytest
from hypothesis import example, given
from hypothesis.strategies import integers, sampled_from

from measured import FractionalDimensionError, One, Quantity, Unit
from measured.hypothesis import quantities, units
from measured.si import Meter
from measured.us import Foot


@given(quantity=quantities())
def test_zeroth_power_is_dimensionless(quantity: Quantity) -> None:
    assert quantity**0 == 1 * One


@given(n=integers(1, 10**6), unit=units(), power=integers(1, 8))
def test_negative_powers_are_reciprocals(n: int, unit: Unit, power: int) -> None:
    inverse = (n * unit) ** -power
    assert inverse.unit == One / unit**power
    assert inverse.magnitude == pytest.approx(1 / n**power, abs=0, rel=1e-12)


@given(n=integers(1, 10**6), unit=units(), degree=integers(-8, -1) | integers(1, 8))
def test_root_undoes_power(n: int, unit: Unit, degree: int) -> None:
    root = ((n * unit) ** degree).root(degree)
    assert root.unit == unit
    assert root.magnitude == pytest.approx(n)


@given(n=integers())
@example(n=2**53 + 1)
def test_first_root_preserves_every_digit(n: int) -> None:
    root = (n * Meter).root(1)

    assert isinstance(root.magnitude, int)
    assert root.magnitude == n


@given(n=integers(-(10**6), -1), unit=units(), degree=sampled_from([3, 5, 7]))
@example(n=-2, unit=Meter, degree=3)
def test_odd_root_of_a_negative_quantity(n: int, unit: Unit, degree: int) -> None:
    root = ((n * unit) ** degree).root(degree)
    assert root.magnitude == pytest.approx(n)


def test_root_rejects_fractional_unit_exponents_in_denominator() -> None:
    unit = One / (Meter * Foot)
    with pytest.raises(FractionalDimensionError):
        unit.root(2)


def test_even_root_of_negative_quantity_is_not_real() -> None:
    with pytest.raises(ValueError, match="even root"):
        (-1 * Meter**2).root(2)


def test_root_rejects_large_odd_exponent() -> None:
    with pytest.raises(FractionalDimensionError):
        (Meter ** (2**54 + 1)).root(2)


def test_root_rejects_fractional_numerator_exponents() -> None:
    with pytest.raises(FractionalDimensionError):
        (Meter * Foot).root(2)


@given(exponent=integers(-537, 511))
@example(exponent=-537)
@example(exponent=511)
def test_square_root_of_an_exact_binary_square(exponent: int) -> None:
    area = ldexp(1, 2 * exponent) * Meter**2

    assert area.root(2).magnitude == ldexp(1, exponent)


@pytest.mark.xfail(
    strict=True,
    raises=OverflowError,
    reason="Python converts the integer area to float before taking the square root",
)
@given(exponent=integers(512, 1023))
@example(exponent=512)
def test_square_root_when_only_the_root_fits_in_a_float(exponent: int) -> None:
    side = 2**exponent
    area = side**2 * Meter**2

    assert area.root(2).magnitude == side


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Rounding one third to two digits changes the cube root of 64 to 3.9",
)
def test_exact_cube_root_at_decimal_precision() -> None:
    volume = Decimal(64) * Meter**3

    with localcontext() as context:
        context.prec = 2
        assert volume.root(3).magnitude == 4


@given(exponent=integers(0, 1023))
@example(exponent=1023)
def test_reciprocal_of_an_exact_power_of_two(exponent: int) -> None:
    length = 2**exponent * Meter

    assert (length**-1).magnitude == ldexp(1, -exponent)


@pytest.mark.xfail(
    strict=True,
    raises=OverflowError,
    reason="Python converts the integer base to float before taking its reciprocal",
)
@given(exponent=integers(1024, 1074))
@example(exponent=1024)
def test_reciprocal_when_only_the_result_fits_in_a_float(exponent: int) -> None:
    length = 2**exponent * Meter

    assert (length**-1).magnitude == ldexp(1, -exponent)
