import pytest
from hypothesis import assume, example, given

from measured import Length, One, Quantity, Unit
from measured.hypothesis import magnitudes, quantities, units
from measured.si import Meter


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


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Scalar division keeps the divisor's unit instead of inverting it",
)
@given(scalar=magnitudes(), divisor=quantities())
@example(scalar=1, divisor=5 * Meter)
def test_dividing_a_scalar_by_a_quantity_inverts_the_unit(
    scalar: int | float, divisor: Quantity
) -> None:
    assume(divisor.magnitude != 0)
    assert (scalar / divisor).unit == One / divisor.unit
