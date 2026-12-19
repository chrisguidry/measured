from decimal import (
    ROUND_FLOOR,
    Decimal,
    DivisionByZero,
    FloatOperation,
    Inexact,
    InvalidOperation,
    Rounded,
    localcontext,
)
from fractions import Fraction
from math import ldexp

import pytest
from hypothesis import example, given
from hypothesis.strategies import decimals, integers

from measured import Length, Quantity, approximately
from measured.hypothesis import base_units, quantities
from measured.si import Ampere, Meter, Milli, Ohm, Second, Volt
from measured.us import Foot, Inch


def test_simple_conversion() -> None:
    distance = Decimal("10") * Meter
    duration = Decimal("4") * Second
    speed = Decimal("2.5") * (Meter / Second)
    assert distance / duration == speed
    assert speed * duration == distance
    assert distance / speed == duration


def test_complex_conversion() -> None:
    current = Decimal("2.5") * Ampere
    resistance = Decimal("3") * Ohm
    voltage = Decimal("7.5") * Volt
    assert voltage == current * resistance
    assert current == voltage / resistance
    assert resistance == voltage / current


def test_simple_addition() -> None:
    distance_one = Decimal("1.23") * Meter
    distance_two = Decimal("3.45") * Meter
    assert distance_one + distance_two == Decimal("4.68") * Meter


def test_simple_subtraction() -> None:
    distance_one = Decimal("4.68") * Meter
    distance_two = Decimal("3.45") * Meter
    assert distance_one - distance_two == Decimal("1.23") * Meter


def test_decimal_arithmetic_in_one_unit_preserves_significant_zeros() -> None:
    length = Decimal("0.20") * Meter

    assert str((length + length).magnitude) == "0.40"
    assert str((length - length).magnitude) == "0.00"
    assert str((length + 1 * Meter).magnitude) == "1.20"
    assert str((1 * Meter - length).magnitude) == "0.80"


def test_subtracting_equal_lengths_leaves_no_residue() -> None:
    meters = Decimal("0.001") * Meter
    millimeters = 1 * (Milli * Meter)

    assert meters == millimeters
    assert (meters - millimeters).magnitude == 0
    assert (millimeters - meters).magnitude == 0


def test_decimal_difference_has_the_same_sign_as_the_comparison() -> None:
    longer = Decimal("0.100000000000000001") * Meter
    shorter = 100 * (Milli * Meter)

    assert longer > shorter
    assert (longer - shorter).magnitude == Decimal("1e-18")
    assert (shorter - longer).magnitude == Decimal("-1e-15")


def test_decimal_and_float_arithmetic_uses_the_same_reading_as_comparison() -> None:
    exact = Decimal("0.1") * Meter
    rounded = 0.1 * Meter

    assert exact == rounded
    assert (exact - rounded).magnitude == 0
    assert (rounded + exact).magnitude == Decimal("0.2")


def test_float_arithmetic_in_one_unit_uses_decimal_readings() -> None:
    assert (0.1 * Meter + 0.2 * Meter).magnitude == 0.3
    assert (0.3 * Meter - 0.2 * Meter).magnitude == 0.1


@pytest.mark.parametrize(
    "distance, factor",
    [(Decimal("-0.00"), Decimal("3.0")), (Decimal("-0.00"), 3), (0, Decimal("-3.0"))],
)
def test_decimal_scaling_preserves_the_sign_and_places_of_zero(
    distance: Decimal | int, factor: Decimal | int
) -> None:
    length = distance * Meter
    product = (length * factor).magnitude
    quotient = (length / factor).magnitude

    assert type(product) is Decimal
    assert type(quotient) is Decimal
    assert product.as_tuple() == (Decimal(distance) * Decimal(factor)).as_tuple()
    assert quotient.as_tuple() == (Decimal(distance) / Decimal(factor)).as_tuple()


def test_zero_times_infinity_preserves_decimal_error_details() -> None:
    with localcontext() as context:
        context.traps[InvalidOperation] = True
        with pytest.raises(InvalidOperation) as native:
            _ = Decimal(0) * Decimal("Infinity")
        with pytest.raises(InvalidOperation) as scaled:
            _ = (0 * Meter) * Decimal("Infinity")

    assert scaled.value.args == native.value.args


def test_decimal_division_respects_the_inexact_trap() -> None:
    length = Decimal(1) * Meter
    with localcontext() as context:
        context.traps[Inexact] = True
        with pytest.raises(Inexact):
            _ = length / 3


def test_decimal_scaling_uses_the_value_before_subclass_rounding() -> None:
    class Rounded(Decimal):
        def __mul__(self, other: Decimal | int) -> Decimal:
            return round(super().__mul__(other), 0)

        def __truediv__(self, other: Decimal | int) -> Decimal:
            return round(super().__truediv__(other), 0)

    distance = Rounded("1.2")
    length = Meter * distance

    with localcontext():
        assert distance * 2 == 2
        assert distance / 2 == 1
    assert (length * 2).magnitude == Decimal("2.4")
    assert (length / 2).magnitude == Decimal("0.6")


def test_decimal_scaling_uses_the_reading_of_the_float_factor() -> None:
    length = Decimal("3") * Meter

    assert (length * 0.1).magnitude == Decimal("0.3")
    assert (length * (1 / 3)).magnitude == Decimal(1)
    assert (length / 0.1).magnitude == Decimal(30)
    assert (length / (1 / 3)).magnitude == Decimal(9)


def test_float_scaling_reduces_large_readings_before_decimal_conversion() -> None:
    length = Decimal("1e4300") * Meter

    with localcontext():
        assert (length * 0.1).magnitude == Decimal("1e4299")
        assert (length / 10.0).magnitude == Decimal("1e4299")


@pytest.mark.parametrize(
    "distance, factor, expected",
    [
        ("-3e-5000", 1 / 3, "-1e-5000"),
        ("25.00e-5000", 0.4, "1e-4999"),
        ("1." + "0" * 1200 + "e-5000", 1.0, "1e-5000"),
        (f"{2**1074}e-5000", ldexp(1.0, -1074), "1e-5000"),
        ("1e5000", -0.0, "0"),
    ],
)
def test_float_products_keep_large_decimal_exponents(
    distance: str, factor: float, expected: str
) -> None:
    product = (Decimal(distance) * Meter) * factor
    assert isinstance(product.magnitude, Decimal)
    assert product.magnitude.as_tuple() == Decimal(expected).as_tuple()
    assert ((factor * Meter) * Decimal(distance)).magnitude == Decimal(expected)


def test_scaling_a_long_decimal_coefficient_with_no_trailing_zeros() -> None:
    distance = Decimal("9" * 1300 + "e-7000")
    assert ((distance * Meter) * 1.0).magnitude == +distance
    assert ((1.0 * Meter) / distance).magnitude == 1 / distance


def test_decimal_scaling_cancels_the_power_of_two_in_a_large_float() -> None:
    length = Decimal(f"{2**14000}e-6000") * Meter
    assert (length * 2.0**1023).magnitude == Decimal(2**9023) / 5**6000


def test_a_large_exact_reciprocal_discards_only_zeros() -> None:
    with localcontext() as context:
        context.prec = 4
        context.clear_flags()
        quotient = (0.1 * Meter) / Decimal("-1e-5000")

        assert isinstance(quotient.magnitude, Decimal)
        assert quotient.magnitude.as_tuple() == Decimal("-1.000e4999").as_tuple()
        assert context.flags[Rounded]
        assert not context.flags[Inexact]


def test_float_division_rounds_a_tiny_decimal_in_the_active_context() -> None:
    with localcontext() as context:
        context.prec = 4
        context.rounding = ROUND_FLOOR
        length = Decimal("-1e-5000") * Meter
        assert (length / 3.0).magnitude == Decimal("-3.334e-5001")
        context.traps[Inexact] = True
        with pytest.raises(Inexact):
            _ = length / 3.0


@pytest.mark.parametrize(
    "distance, divisor", [(0.0, Decimal("-0.1")), (Decimal(0), -0.1)]
)
def test_mixed_division_normalizes_exact_zero(
    distance: float | Decimal, divisor: float | Decimal
) -> None:
    quotient = (distance * Meter) / divisor

    assert str(quotient.magnitude) == "0"


def test_dividing_by_a_float_reading_rounded_to_zero() -> None:
    class Rounded(float):
        def __str__(self) -> str:
            return f"{self:.1f}"

    with localcontext() as context:
        context.traps[DivisionByZero] = False
        context.clear_flags()
        with pytest.raises(ZeroDivisionError):
            _ = (Decimal(3) * Meter) / Rounded(0.01)

        assert not context.flags[DivisionByZero]


def test_dividing_by_negative_float_zero_uses_decimal_signals() -> None:
    with localcontext() as context:
        context.traps[DivisionByZero] = False
        context.clear_flags()
        quotient = (Decimal(1) * Meter) / -0.0

        assert quotient.magnitude == Decimal("-Infinity")
        assert context.flags[DivisionByZero]
        assert context.flags[FloatOperation]


def test_finite_float_scaling_avoids_implicit_decimal_conversion() -> None:
    length = 0.1 * Meter
    with localcontext() as context:
        context.traps[FloatOperation] = True

        assert (length * Decimal(2)).magnitude == Decimal("0.2")
        assert (length / Decimal(2)).magnitude == Decimal("0.05")


def test_infinite_decimal_scaling_respects_the_float_trap() -> None:
    length = 0.1 * Meter
    with localcontext() as context:
        context.traps[FloatOperation] = True

        with pytest.raises(FloatOperation):
            _ = length * Decimal("Infinity")
        with pytest.raises(FloatOperation):
            _ = length / Decimal("Infinity")


@given(
    meters=integers(-(10**40), 10**40),
    frames=integers(1, 10_000),
    precision=integers(2, 60),
)
@example(meters=1, frames=7, precision=28)
def test_speed_over_fractional_seconds_rounds_only_once(
    meters: int, frames: int, precision: int
) -> None:
    distance = Decimal(meters) * Meter
    duration = (frames / 60) * Second

    with localcontext() as context:
        context.prec = precision
        speed = distance / duration

        assert speed.unit == Meter / Second
        assert speed.magnitude == Decimal(meters * 60) / frames


@given(steps=integers(1, 2**52 - 1))
@example(steps=1)
@example(steps=2**52 - 1)
def test_decimal_scaling_preserves_every_subnormal_step(steps: int) -> None:
    length = ldexp(steps, -1074) * Meter
    scale = Decimal(2**1074)

    assert (length * scale).magnitude == steps
    assert (scale * length).magnitude == steps


def test_decimal_definition_retains_all_digits_through_cancellation() -> None:
    stride = Length.unit("decimal stride", "decimal-stride")
    stride.equals(Decimal("1.00000000000000000001") * Meter)

    with localcontext() as context:
        context.prec = 4
        assert 1 * stride > 1 * Meter
        assert (1 * stride - 1 * Meter).magnitude == Decimal("1e-20")
        assert (1 * Meter - 1 * stride).magnitude == Decimal("-1e-20")


def test_infinite_decimal_distances_stay_infinite_after_addition() -> None:
    infinite = Decimal("Infinity") * Meter

    assert (infinite + 1 * Foot).magnitude == Decimal("Infinity")
    assert (1 * Foot - infinite).magnitude == Decimal("-Infinity")


def test_repeating_fraction_rounds_after_subtraction() -> None:
    with localcontext() as context:
        context.prec = 4
        shorter = Decimal("0.08333") * Foot
        longer = 1 * Inch

        assert shorter < longer
        assert (shorter - longer).magnitude == Decimal("-0.000003333")
        assert (longer - shorter).magnitude == Decimal("0.00004")


@given(precision=integers(2, 60), inches=integers(-1_000_000, 1_000_000))
def test_comparison_and_difference_with_rounded_feet(
    precision: int, inches: int
) -> None:
    with localcontext() as context:
        context.prec = precision
        feet = Decimal(inches) / 12
        rounded = feet * Foot
        original = inches * Inch
        difference = Fraction(feet) - Fraction(inches, 12)

        assert (rounded < original) == (difference < 0)
        assert (rounded == original) == (difference == 0)
        assert (rounded - original).magnitude == (
            Decimal(difference.numerator) / difference.denominator
        )


def test_exponentation() -> None:
    distance = Decimal("1.23") * Meter
    volume = distance**3
    assert volume == Decimal("1.860867") * Meter**3
    assert volume.root(3) == approximately(distance)


def test_complex_addition() -> None:
    resistance_one = Decimal("1.23") * Ohm
    resistance_two = Decimal("3.45") * Ohm
    assert resistance_one + resistance_two == Decimal("4.68") * Ohm


@given(
    quantity=quantities(
        magnitude=decimals(-1_000_000, 1_000_000, places=6), unit=base_units()
    ),
    factor=decimals(-1_000_000, 1_000_000, places=6),
)
def test_scaling_preserves_decimal_precision(
    quantity: Quantity, factor: Decimal
) -> None:
    scaled = quantity * factor

    assert isinstance(quantity.magnitude, Decimal)
    assert isinstance(scaled.magnitude, Decimal)
    assert scaled.magnitude == quantity.magnitude * factor
    assert scaled.unit is quantity.unit


def test_decimal_cube_root_uses_decimal_precision() -> None:
    root = (Decimal("-8") * Meter**3).root(3)

    assert root.magnitude == Decimal("-2")
