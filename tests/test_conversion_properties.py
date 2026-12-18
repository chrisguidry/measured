from math import pi

import pytest
from hypothesis import assume, example, given
from hypothesis.strategies import floats, integers, sampled_from

from measured import Length, Unit
from measured.conversions import ConversionNotFound
from measured.hypothesis import base_units, units
from measured.iec import Bit, Byte, Kibi, Mebi
from measured.si import (
    Celsius,
    Degree,
    Hour,
    Kelvin,
    Kilo,
    Meter,
    Milli,
    Minute,
    Radian,
    Second,
)
from measured.us import Fahrenheit, Foot, Inch, Mile, Yard


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Conversion to the same unit rounds integers through a float",
)
@given(n=integers(), unit=base_units())
@example(n=2**53 + 1, unit=Meter)
def test_conversion_to_the_same_unit_preserves_integers(n: int, unit: Unit) -> None:
    assert (n * unit).in_unit(unit).magnitude == n


magnitudes = floats(-1e6, 1e6, width=32)
meters_per_unit = {Meter: 1.0, Inch: 0.0254, Foot: 0.3048, Yard: 0.9144, Mile: 1609.344}
lengths = sampled_from(list(meters_per_unit))


@given(value=magnitudes, source=lengths, via=lengths, target=lengths)
def test_length_conversion_is_independent_of_route(
    value: float, source: Unit, via: Unit, target: Unit
) -> None:
    length = value * source
    direct = length.in_unit(target)
    indirect = length.in_unit(via).in_unit(target)
    scale = meters_per_unit[source] / meters_per_unit[target]

    assert direct.unit is target
    assert direct.magnitude == pytest.approx(value * scale, rel=1e-12, abs=0)
    assert indirect.magnitude == pytest.approx(value * scale, rel=1e-12, abs=0)
    assert direct.in_unit(source).magnitude == pytest.approx(value, rel=1e-12, abs=0)


bits_per_unit = {
    Bit: 1,
    Byte: 8,
    Kilo * Bit: 1000,
    Kibi * Bit: 1024,
    Mebi * Byte: 8 * 1024**2,
}
information_units = sampled_from(list(bits_per_unit))


@given(
    value=magnitudes,
    source=information_units,
    target=information_units,
    power=integers(-3, 3),
)
def test_conversion_raises_prefixes_to_the_unit_power(
    value: float, source: Unit, target: Unit, power: int
) -> None:
    converted = (value * source**power).in_unit(target**power)
    scale = bits_per_unit[source] / bits_per_unit[target]

    assert converted.unit is target**power
    assert converted.magnitude == pytest.approx(value * scale**power, rel=1e-12, abs=0)


@given(value=magnitudes, power=integers(-3, 3))
def test_conversion_scales_each_factor_in_a_rate(value: float, power: int) -> None:
    converted = (value * Mile / Hour**power).in_unit(Meter / Second**power)

    assert converted.magnitude == pytest.approx(
        value * 1609.344 / 3600**power, rel=1e-12, abs=0
    )


@given(value=magnitudes, power=integers(1, 4))
def test_converting_powers_of_angles(value: float, power: int) -> None:
    converted = (value * Degree**power).in_unit(Radian**power)

    assert converted.magnitude == pytest.approx(
        value * (pi / 180) ** power, rel=1e-12, abs=0
    )


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Reciprocal angles use the degree-to-radian factor without inverting it",
)
@given(value=magnitudes, power=integers(-4, -1))
@example(value=1.0, power=-1)
def test_converting_inverse_powers_of_angles(value: float, power: int) -> None:
    converted = (value * Degree**power).in_unit(Radian**power)

    assert converted.magnitude == pytest.approx(
        value * (pi / 180) ** power, rel=1e-12, abs=0
    )


@given(degrees=floats(-273.15, 1000))
def test_temperature_conversions_apply_the_offset_once(degrees: float) -> None:
    temperature = degrees * Celsius
    fahrenheit = temperature.in_unit(Fahrenheit)

    assert fahrenheit.magnitude == pytest.approx(
        degrees * 9 / 5 + 32, rel=1e-12, abs=1e-12
    )
    assert fahrenheit.in_unit(Celsius).magnitude == pytest.approx(
        degrees, rel=1e-12, abs=1e-12
    )


@given(millidegrees=integers(-273150, 1000000))
def test_source_prefix_scales_the_reading_before_the_offset(millidegrees: int) -> None:
    converted = (millidegrees * (Milli * Celsius)).in_unit(Kelvin)

    assert converted.magnitude == pytest.approx(
        (millidegrees + 273150) / 1000, rel=1e-12, abs=1e-12
    )


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Conversion to millikelvin adds 273.15 instead of 273150",
)
@given(degrees=integers(-273, 1000))
@example(degrees=0)
def test_target_prefix_scales_the_temperature_offset(degrees: int) -> None:
    converted = (degrees * Celsius).in_unit(Milli * Kelvin)

    assert converted.magnitude == pytest.approx(degrees * 1000 + 273150)


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Conversion of Fahrenheit per minute adds the Fahrenheit zero point",
)
@given(rate=magnitudes)
@example(rate=0.0)
def test_temperature_rates_convert_without_an_offset(rate: float) -> None:
    converted = (rate * Fahrenheit / Minute).in_unit(Kelvin / Second)

    assert converted.magnitude == pytest.approx(rate * 5 / 9 / 60, rel=1e-12, abs=0)


@given(value=magnitudes, source=units(), target=units())
def test_conversion_rejects_unrelated_dimensions(
    value: float, source: Unit, target: Unit
) -> None:
    assume(source.dimension is not target.dimension)
    with pytest.raises(ConversionNotFound):
        (value * source).in_unit(target)


@pytest.mark.xfail(
    strict=True,
    raises=ConversionNotFound,
    reason="A failed lookup stays cached after the conversion is defined",
)
def test_defining_a_conversion_after_a_failed_lookup() -> None:
    stride = Length.unit("test stride", "stride")
    pace = Length.unit("test pace", "pace")
    with pytest.raises(ConversionNotFound):
        (1 * stride).in_unit(pace)

    stride.equals(2 * pace)
    assert (1 * stride).in_unit(pace).magnitude == 2
