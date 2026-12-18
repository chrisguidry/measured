from decimal import Decimal, localcontext
from math import hypot, isnan
from operator import add, mul, sub, truediv
from typing import Callable

import pytest
from hypothesis import example, given
from hypothesis.strategies import integers, one_of

from measured import Measurement, One, Quantity
from measured.si import Celsius, Kelvin, Meter, Second
from measured.us import Fahrenheit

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


@given(x=values, y=values, dx=uncertainties, dy=uncertainties)
@example(x=0, y=0, dx=1, dy=2)
@example(x=2, y=0, dx=1, dy=2)
def test_product_uncertainty(x: int, y: int, dx: int, dy: int) -> None:
    product = Measurement(x * Meter, dx) * Measurement(y * Second, dy)

    assert product.measurand == (x * y) * (Meter * Second)
    assert product.uncertainty.unit == Meter * Second
    assert product.uncertainty.magnitude == pytest.approx(hypot(y * dx, x * dy))


@given(x=values, y=nonzero, dx=uncertainties, dy=uncertainties)
@example(x=0, y=2, dx=1, dy=2)
def test_quotient_uncertainty(x: int, y: int, dx: int, dy: int) -> None:
    quotient = Measurement(x * Meter, dx) / Measurement(y * Second, dy)

    assert quotient.measurand == (x / y) * (Meter / Second)
    assert quotient.uncertainty.unit == Meter / Second
    assert quotient.uncertainty.magnitude == pytest.approx(hypot(dx / y, x * dy / y**2))


@given(y=nonzero, dx=uncertainties)
@example(y=2, dx=1)
def test_multiplying_a_zero_measurement_scales_its_uncertainty(y: int, dx: int) -> None:
    zero = Measurement(0 * Meter, dx)

    assert (zero * (y * Second)).uncertainty == abs(y) * dx * (Meter * Second)


@given(y=nonzero, dx=uncertainties)
@example(y=2, dx=1)
def test_dividing_a_zero_measurement_scales_its_uncertainty(y: int, dx: int) -> None:
    zero = Measurement(0 * Meter, dx)

    assert (zero / (y * Second)).uncertainty.magnitude == pytest.approx(dx / abs(y))


@pytest.mark.parametrize("exponent", [-1, 0, 1, 2, 3, 4])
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


@given(x=values, dx=uncertainties, extra=integers(1, 10))
@example(x=0, dx=0, extra=1)
def test_equality_is_symmetric_when_one_interval_contains_the_other(
    x: int, dx: int, extra: int
) -> None:
    inner = Measurement(x * Meter, dx)
    outer = Measurement(x * Meter, dx + extra)

    assert outer == inner
    assert inner == outer


@pytest.mark.parametrize("combine", [mul, truediv])
def test_decimal_uncertainty_preserves_both_endpoints(
    combine: Callable[[Measurement, Quantity], Measurement],
) -> None:
    measurement = Measurement(Decimal(1) * Meter, Decimal("0.3"))
    result = combine(measurement, 1 * Second)

    assert result.uncertainty.magnitude == Decimal("0.3")
    assert result == Decimal("0.7") * result.measurand.unit
    assert result == Decimal("1.3") * result.measurand.unit


@pytest.mark.parametrize("combine", [add, sub])
@pytest.mark.parametrize("scale", [1e-200, 1e200])
def test_temperature_uncertainties_are_intervals(
    combine: Callable[[Measurement, Measurement], Measurement], scale: float
) -> None:
    left = Measurement(1 * Kelvin, 3 * scale)
    right = Measurement(1 * Celsius, 4 * scale)

    assert combine(left, right).uncertainty.magnitude == pytest.approx(
        5 * scale, rel=1e-15, abs=0
    )


@pytest.mark.parametrize("value", [1e-162, 1e162])
def test_reciprocal_uncertainty_matches_division(value: float) -> None:
    length = Measurement(value * Meter, value)

    assert (length**-1).uncertainty.magnitude == pytest.approx(
        1 / value, rel=1e-15, abs=0
    )
    assert (1 * One / length).uncertainty.magnitude == pytest.approx(
        1 / value, rel=1e-15, abs=0
    )


@pytest.mark.parametrize(
    "x, y, dy, expected",
    [(1e300, 1e180, 1e-180, 1e-240), (1e-300, 1e-180, 1e180, 1e240)],
)
def test_quotient_uncertainty_when_the_relative_error_is_outside_float_range(
    x: float, y: float, dy: float, expected: float
) -> None:
    result = (x * Meter) / Measurement(y * Second, dy)

    assert result.uncertainty.magnitude == pytest.approx(expected, rel=1e-15, abs=0)


@pytest.mark.parametrize("scale", [Decimal("0"), Decimal("1e-500"), Decimal("1e500")])
def test_decimal_errors_combine_in_quadrature(scale: Decimal) -> None:
    x = Measurement(Decimal(1) * Meter, 3 * scale)
    y = Measurement(Decimal(1) * Second, 4 * scale)

    assert (x * y).uncertainty.magnitude == 5 * scale
    assert (x / y).uncertainty.magnitude == 5 * scale


def test_an_infinite_error_remains_unbounded_after_squaring() -> None:
    length = Measurement(1 * Meter, float("inf"))

    assert (length**2).uncertainty.magnitude == float("inf")


def test_integer_errors_larger_than_a_float_combine_in_quadrature() -> None:
    left = Measurement(1 * Meter, 3 * 10**400)
    right = Measurement(1 * Meter, 4 * 10**400)

    assert (left + right).uncertainty.magnitude == 5 * 10**400


def test_mixed_errors_use_the_decimal_reading_of_a_float() -> None:
    left = Measurement(1 * Meter, Decimal("0.3"))
    right = Measurement(1 * Meter, 0.4)

    assert (left + right).uncertainty.magnitude == Decimal("0.5")


@pytest.mark.parametrize("combine", [mul, truediv])
def test_exact_factor_preserves_integer_uncertainty(
    combine: Callable[[Measurement, Quantity], Measurement],
) -> None:
    uncertainty = (2**54 + 1) * Meter
    length = Measurement(1 * Meter, uncertainty)

    assert combine(length, 1 * Second).uncertainty.magnitude == uncertainty.magnitude


def test_zeroth_power_of_a_decimal_zero_is_constant() -> None:
    length = Measurement(Decimal(0) * Meter, Decimal("0.1"))
    constant = length**0

    assert constant.measurand == 1 * One
    assert constant.uncertainty == 0 * One


@pytest.mark.parametrize("combine", [add, sub, mul, truediv])
def test_combining_unbounded_decimal_errors(
    combine: Callable[[Measurement, Measurement], Measurement],
) -> None:
    length = Measurement(1 * Meter, Decimal("Infinity"))

    assert combine(length, length).uncertainty.magnitude == Decimal("Infinity")


@pytest.mark.parametrize("exponent", [0, 500, -500])
@given(value=integers(2, 100), error=integers(1, 10))
@example(value=2, error=1)
def test_decimal_uncertainty_ratio_is_independent_of_scale(
    exponent: int, value: int, error: int
) -> None:
    scale = Decimal(10) ** exponent
    length = Measurement((value * scale) * Meter, error * scale)

    assert length.uncertainty_ratio == pytest.approx(error / value, rel=1e-15, abs=0)


@pytest.mark.parametrize("exponent", [0, 500, -500, 500_000, -500_000])
def test_uncertainty_ratio_keeps_float_precision_in_a_decimal_context(
    exponent: int,
) -> None:
    scale = Decimal(10) ** exponent
    length = Measurement((3 * scale) * Meter, scale)

    with localcontext() as context:
        context.prec = 2
        assert length.uncertainty_ratio == 1 / 3


def test_zero_measurand_has_no_uncertainty_ratio() -> None:
    length = Measurement(Decimal(0) * Meter, Decimal(0))

    with pytest.raises(ZeroDivisionError):
        _ = length.uncertainty_ratio


def test_infinite_uncertainty_over_an_infinite_measurand_is_indeterminate() -> None:
    length = Measurement(Decimal("Infinity") * Meter, Decimal("Infinity"))

    assert isnan(length.uncertainty_ratio)


@given(
    exponent=integers(-300, 300),
    x=values,
    y=nonzero,
    dx=uncertainties,
    dy=uncertainties,
)
@example(exponent=300, x=1, y=1, dx=3, dy=4)
@example(exponent=-300, x=1, y=1, dx=3, dy=4)
def test_rescaling_both_measurements_preserves_quotient_uncertainty(
    exponent: int, x: int, y: int, dx: int, dy: int
) -> None:
    scale = 10.0**exponent
    distance = Measurement((x * scale) * Meter, dx * scale)
    duration = Measurement((y * scale) * Second, dy * scale)
    speed = distance / duration

    assert speed.uncertainty.magnitude == pytest.approx(
        hypot(dx / y, x * dy / y**2), rel=1e-14, abs=0
    )


@given(x=integers(-40, 100), dx=uncertainties, dy=uncertainties, offset=values)
@example(x=0, dx=1, dy=1, offset=10)
@example(x=0, dx=1, dy=1, offset=11)
def test_temperature_intervals_overlap_across_scales(
    x: int, dx: int, dy: int, offset: int
) -> None:
    celsius = Measurement((5 * x) * Celsius, 5 * dx)
    fahrenheit = Measurement((9 * x + 32 + offset) * Fahrenheit, dy)
    overlap = abs(offset) <= 9 * dx + dy

    assert (celsius == fahrenheit) == overlap
    assert (fahrenheit == celsius) == overlap


@pytest.mark.parametrize("combine", [add, sub])
@given(exponent=integers(-500, 500))
def test_temperature_uncertainties_scale_without_the_offset(
    combine: Callable[[Measurement, Measurement], Measurement], exponent: int
) -> None:
    scale = Decimal(10) ** exponent
    celsius = Measurement(20 * Celsius, 3 * scale)
    fahrenheit = Measurement(68 * Fahrenheit, Decimal("7.2") * scale)

    assert combine(celsius, fahrenheit).uncertainty.magnitude == 5 * scale
