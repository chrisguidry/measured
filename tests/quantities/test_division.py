from math import ldexp

import pytest
from hypothesis import assume, example, given
from hypothesis.strategies import integers

from measured import Length, One, Quantity, Unit
from measured.hypothesis import magnitudes, quantities, units
from measured.si import Meter, Second


def test_scalar_division_precedes_multiplication_by_a_unit() -> None:
    assert 1 / 5 * Meter == 0.20 * Meter
    assert 4 / 2 * Meter == 2 * Meter
    assert 1.0 / 5 * Meter == 0.20 * Meter


@given(scalar=magnitudes(), divisor=magnitudes(), unit=units())
@example(scalar=1, divisor=5, unit=Meter)
@example(scalar=4, divisor=2, unit=Meter)
@example(scalar=1.0, divisor=5, unit=Meter)
def test_dividing_a_scalar_by_a_quantity_divides_the_magnitudes(
    scalar: int | float, divisor: int | float, unit: Unit
) -> None:
    assume(divisor != 0)
    assert (scalar / (divisor * unit)).magnitude == scalar / divisor


def test_only_numbers_may_be_divided_by_quantities() -> None:
    with pytest.raises(TypeError):
        "wat" / (1 * Meter)  # ty: ignore[unsupported-operator] the test applies the operator to a type it rejects

    with pytest.raises(TypeError):
        Length / (1 * Meter)  # ty: ignore[unsupported-operator] the test applies the operator to a type it rejects


@given(scalar=magnitudes(), divisor=quantities())
@example(scalar=1, divisor=5 * Meter)
def test_dividing_a_scalar_by_a_quantity_inverts_the_unit(
    scalar: int | float, divisor: Quantity
) -> None:
    assume(divisor.magnitude != 0)
    assert (scalar / divisor).unit == One / divisor.unit


@given(distance_power=integers(0, 1023), duration_power=integers(0, 1023))
@example(distance_power=1023, duration_power=512)
def test_division_of_exact_powers_of_two(
    distance_power: int, duration_power: int
) -> None:
    distance = 2**distance_power * Meter
    duration = 2.0**duration_power * Second

    assert (distance / duration).magnitude == ldexp(1, distance_power - duration_power)


def test_division_of_two_integers_too_large_for_floats() -> None:
    distance = 10**400 * Meter
    duration = 10**399 * Second

    assert (distance / duration).magnitude == 10.0


def test_integer_division_overflows_when_the_quotient_is_too_large() -> None:
    with pytest.raises(OverflowError):
        _ = (10**400 * Meter) / (1 * Second)


@given(exponent=integers(1024, 1535))
@example(exponent=1024)
def test_division_when_only_the_quotient_fits_in_a_float(exponent: int) -> None:
    distance = 2**exponent * Meter
    duration = 2.0**512 * Second

    assert (distance / duration).magnitude == ldexp(1, exponent - 512)


@given(exponent=integers(1024, 1586))
@example(exponent=1586)
def test_division_by_an_integer_too_large_for_a_float(exponent: int) -> None:
    distance = 2.0**512 * Meter
    duration = 2**exponent * Second

    assert (distance / duration).magnitude == ldexp(1, 512 - exponent)
