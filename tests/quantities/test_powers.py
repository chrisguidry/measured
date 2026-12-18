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


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Odd roots of negative quantities return complex magnitudes",
)
@given(n=integers(-(10**6), -1), unit=units(), degree=sampled_from([3, 5, 7]))
@example(n=-2, unit=Meter, degree=3)
def test_odd_root_of_a_negative_quantity(n: int, unit: Unit, degree: int) -> None:
    root = ((n * unit) ** degree).root(degree)
    assert root.magnitude == pytest.approx(n)


@pytest.mark.xfail(
    strict=True,
    raises=pytest.fail.Exception,
    reason="Unit.root rounds down fractional exponents in the denominator",
)
def test_root_rejects_fractional_unit_exponents_in_denominator() -> None:
    unit = One / (Meter * Foot)
    with pytest.raises(FractionalDimensionError):
        unit.root(2)
