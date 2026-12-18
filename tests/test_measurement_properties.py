from math import hypot

import pytest
from hypothesis import example, given
from hypothesis.strategies import integers, one_of

from measured import Measurement
from measured.si import Meter, Second

values = integers(-100, 100)
nonzero = one_of(integers(-100, -1), integers(1, 100))
uncertainties = integers(0, 10)


@given(x=values, y=values, dx=uncertainties, dy=uncertainties)
def test_sum_and_difference_combine_uncertainties_in_quadrature(
    x: int, y: int, dx: int, dy: int
) -> None:
    left = Measurement(x * Meter, dx)
    right = Measurement(y * Meter, dy)

    assert (left + right).uncertainty.magnitude == pytest.approx(hypot(dx, dy))
    assert (left - right).uncertainty.magnitude == pytest.approx(hypot(dx, dy))


@given(x=nonzero, y=nonzero, dx=uncertainties, dy=uncertainties)
def test_product_uncertainty(x: int, y: int, dx: int, dy: int) -> None:
    product = Measurement(x * Meter, dx) * Measurement(y * Second, dy)

    assert product.measurand == (x * y) * (Meter * Second)
    assert product.uncertainty.unit == Meter * Second
    assert product.uncertainty.magnitude == pytest.approx(hypot(y * dx, x * dy))


@given(x=nonzero, y=nonzero, dx=uncertainties, dy=uncertainties)
def test_quotient_uncertainty(x: int, y: int, dx: int, dy: int) -> None:
    quotient = Measurement(x * Meter, dx) / Measurement(y * Second, dy)

    assert quotient.measurand == (x / y) * (Meter / Second)
    assert quotient.uncertainty.unit == Meter / Second
    assert quotient.uncertainty.magnitude == pytest.approx(hypot(dx / y, x * dy / y**2))


zero_measurand = pytest.mark.xfail(
    strict=True,
    raises=ZeroDivisionError,
    reason="Uncertainty propagation divides by the zero measurand",
)


@zero_measurand
@given(y=nonzero, dx=uncertainties)
@example(y=2, dx=1)
def test_multiplying_a_zero_measurement_scales_its_uncertainty(y: int, dx: int) -> None:
    zero = Measurement(0 * Meter, dx)

    assert (zero * (y * Second)).uncertainty == abs(y) * dx * (Meter * Second)


@zero_measurand
@given(y=nonzero, dx=uncertainties)
@example(y=2, dx=1)
def test_dividing_a_zero_measurement_scales_its_uncertainty(y: int, dx: int) -> None:
    zero = Measurement(0 * Meter, dx)

    assert (zero / (y * Second)).uncertainty.magnitude == pytest.approx(dx / abs(y))


wrong_derivative = pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Measurement powers use n * x**2 instead of n * x**(n - 1)",
)


@pytest.mark.parametrize(
    "exponent",
    [
        pytest.param(-1, marks=wrong_derivative),
        0,
        pytest.param(1, marks=wrong_derivative),
        pytest.param(2, marks=wrong_derivative),
        3,
        pytest.param(4, marks=wrong_derivative),
    ],
)
@given(x=nonzero, dx=uncertainties)
@example(x=2, dx=1)
def test_power_scales_uncertainty_by_the_absolute_derivative(
    exponent: int, x: int, dx: int
) -> None:
    power = Measurement(x * Meter, dx) ** exponent

    derivative = exponent * x ** (exponent - 1)
    assert power.uncertainty.unit == Meter**exponent
    assert power.uncertainty.magnitude == pytest.approx(abs(derivative) * dx)


@given(x=values, dx=uncertainties, dy=uncertainties, gap=integers(0, 30))
@example(x=1, dx=1, dy=1, gap=2)
def test_equality_matches_overlap_for_non_nested_intervals(
    x: int, dx: int, dy: int, gap: int
) -> None:
    y = x + abs(dx - dy) + gap
    left = Measurement(x * Meter, dx)
    right = Measurement(y * Meter, dy)

    assert (left == right) == (y - x <= dx + dy)
    assert (right == left) == (left == right)


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Nested intervals compare equal only with the wider interval on the left",
)
@given(x=values, dx=uncertainties, extra=integers(1, 10))
@example(x=0, dx=0, extra=1)
def test_equality_is_symmetric_when_one_interval_contains_the_other(
    x: int, dx: int, extra: int
) -> None:
    inner = Measurement(x * Meter, dx)
    outer = Measurement(x * Meter, dx + extra)

    assert outer == inner
    assert inner == outer
