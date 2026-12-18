from decimal import Decimal

import pytest
from hypothesis import example, given
from hypothesis.strategies import integers

from measured import Quantity, approximately
from measured.si import Celsius, Kelvin
from measured.us import Fahrenheit, Rankine


# https://en.wikipedia.org/wiki/Rankine_scale
@pytest.mark.parametrize(
    "kelvin, celsius, fahrenheit, rankine",
    [
        # Absolute zero
        (0 * Kelvin, -273.15 * Celsius, -459.67 * Fahrenheit, 0 * Rankine),
        # freezing point of brine
        (
            255.372222222 * Kelvin,
            -17.777777777 * Celsius,
            0 * Fahrenheit,
            459.67 * Rankine,
        ),
        # freezing point of water
        (273.15 * Kelvin, 0 * Celsius, 32 * Fahrenheit, 491.67 * Rankine),
        # boiling point of water
        (
            373.1339 * Kelvin,
            99.9839 * Celsius,
            211.97102 * Fahrenheit,
            671.64102 * Rankine,
        ),
    ],
)
def test_temperature_conversion_scale(
    kelvin: Quantity, celsius: Quantity, fahrenheit: Quantity, rankine: Quantity
) -> None:
    assert kelvin == approximately(celsius)
    assert celsius == approximately(kelvin)
    assert celsius == approximately(fahrenheit)
    assert fahrenheit == approximately(celsius)
    assert fahrenheit == approximately(rankine)
    assert rankine == approximately(kelvin)
    assert rankine == approximately(celsius)
    assert kelvin == approximately(rankine)


@given(kelvin=integers(0, 1_000_000))
@example(kelvin=1)
def test_temperature_equality_is_transitive(kelvin: int) -> None:
    a = kelvin * Kelvin
    b = a.in_unit(Celsius)
    c = b.in_unit(Fahrenheit)

    assert a == b == c == a
    assert len({a, b, c}) == len({b, c, a}) == 1


def test_freezing_point_agrees_across_offset_scales() -> None:
    freezing = Decimal("273.15") * Kelvin

    assert freezing == 273.15 * Kelvin == 0 * Celsius == freezing
    assert freezing.in_unit(Celsius).magnitude == 0
    assert freezing.in_unit(Fahrenheit).magnitude == 32
    assert (32 * Fahrenheit).in_unit(Celsius).magnitude == 0
    assert ((32 * Fahrenheit) - freezing).magnitude == 0
