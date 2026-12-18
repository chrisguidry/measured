from decimal import Decimal

import pytest
from hypothesis import example, given
from hypothesis.strategies import integers

from measured import Quantity, Temperature, Unit, approximately
from measured.si import Celsius, Kelvin, Milli, Minute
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


@given(n=integers(-54, 10**100), delta=integers(1, 999))
@example(n=2**53, delta=1)
def test_cancelling_temperatures_retains_millidegrees(n: int, delta: int) -> None:
    colder = (9 * n + 32) * Fahrenheit
    warmer = (5000 * n + delta) * (Milli * Celsius)

    assert colder < warmer
    assert (warmer - colder).magnitude == delta
    assert (colder - warmer).magnitude == -9 * delta / 5000


@pytest.fixture(
    scope="module",
    params=[
        pytest.param((Decimal("273.15"), Kelvin), id="K"),
        pytest.param((273150, Milli * Kelvin), id="mK"),
    ],
)
def freezing_scale(request: pytest.FixtureRequest) -> tuple[Unit, Quantity]:
    magnitude, unit = request.param
    zero = magnitude * unit
    scale = Temperature.scale(zero, f"freezing scale in {unit}", f"test-freeze-{unit}")
    return scale, zero


@pytest.mark.parametrize(
    "freezing", [273150 * (Milli * Kelvin), 0 * Celsius, 32 * Fahrenheit], ids=str
)
def test_scale_converts_its_zero_point_in_both_directions(
    freezing_scale: tuple[Unit, Quantity], freezing: Quantity
) -> None:
    scale, _ = freezing_scale
    assert (0 * scale).in_unit(freezing.unit).magnitude == freezing.magnitude
    assert freezing.in_unit(scale).magnitude == 0


@given(steps=integers(-200, 10**6))
@example(steps=1)
def test_scale_steps_keep_the_unit_of_the_zero_point(
    freezing_scale: tuple[Unit, Quantity], steps: int
) -> None:
    scale, zero = freezing_scale
    reading = (zero.magnitude + steps) * zero.unit
    assert (steps * scale).in_unit(zero.unit).magnitude == reading.magnitude
    assert reading.in_unit(scale).magnitude == steps
    assert (steps * scale / Minute).in_unit(zero.unit / Minute).magnitude == steps
