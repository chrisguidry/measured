from decimal import Decimal
from fractions import Fraction
from math import lcm, pi

import pytest
from hypothesis import assume, example, given
from hypothesis.strategies import floats, integers, sampled_from

from measured import Area, Frequency, Length, One, Unit
from measured.conversions import ConversionNotFound
from measured.hypothesis import base_units, units
from measured.iec import Bit, Byte, Kibi, Mebi
from measured.metric import Fresnel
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
from measured.us import Acre, AcreFoot, Fahrenheit, Foot, Gallon, Inch, Mile, Yard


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


micrometers_per_unit = {
    Milli * Meter: 1000,
    Meter: 1_000_000,
    Inch: 25_400,
    Foot: 304_800,
    Yard: 914_400,
    Mile: 1_609_344_000,
}
exact_lengths = sampled_from(list(micrometers_per_unit))


@given(
    n=integers(-(10**100), 10**100),
    source=exact_lengths,
    via=exact_lengths,
    target=exact_lengths,
)
@example(n=1, source=Foot, via=Inch, target=Meter)
@example(n=33, source=Milli * Meter, via=Inch, target=Foot)
@example(n=-(2**53 + 1), source=Mile, via=Meter, target=Inch)
def test_exact_length_conversions_agree_across_three_units(
    n: int, source: Unit, via: Unit, target: Unit
) -> None:
    source_size = micrometers_per_unit[source]
    via_size = micrometers_per_unit[via]
    target_size = micrometers_per_unit[target]
    micrometers = n * lcm(source_size, via_size, target_size)
    start = (micrometers // source_size) * source
    middle = (micrometers // via_size) * via
    end = (micrometers // target_size) * target
    longer = (micrometers // target_size + 1) * target
    direct = start.in_unit(target)
    indirect = start.in_unit(via).in_unit(target)

    assert start == middle == end == start
    assert start < longer
    assert middle < longer
    assert isinstance(direct.magnitude, int)
    assert isinstance(indirect.magnitude, int)
    assert direct.magnitude == indirect.magnitude == end.magnitude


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


@given(degrees=integers(-273, 1000))
@example(degrees=0)
def test_target_prefix_scales_the_temperature_offset(degrees: int) -> None:
    converted = (degrees * Celsius).in_unit(Milli * Kelvin)

    assert converted.magnitude == pytest.approx(degrees * 1000 + 273150)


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


def test_defining_a_conversion_after_a_failed_lookup() -> None:
    stride = Length.unit("test stride", "stride")
    pace = Length.unit("test pace", "pace")
    with pytest.raises(ConversionNotFound):
        (1 * stride).in_unit(pace)

    stride.equals(2 * pace)
    assert (1 * stride).in_unit(pace).magnitude == 2


@given(power=integers(-3, 3))
@example(power=1)
def test_angle_ratios_contribute_scale_when_dimensions_cancel(power: int) -> None:
    unit = Meter * (Degree / Radian) ** power

    assert (1 * unit).in_unit(Meter).magnitude == pytest.approx((pi / 180) ** power)
    assert (1 * Meter).in_unit(unit).magnitude == pytest.approx((180 / pi) ** power)


def test_unpaired_angle_factors_cannot_disappear() -> None:
    with pytest.raises(ConversionNotFound):
        (1 * Degree**2).in_unit(Radian)


def test_area_without_a_length_definition_cannot_be_reduced() -> None:
    plot = Area.unit("test plot", "test-plot")
    field = Area.unit("test field", "test-field")
    field.equals(10 * plot)

    with pytest.raises(ConversionNotFound):
        (1 * field / Meter).in_unit(Meter)

    plot.equals(2 * Meter**2)
    assert (1 * field / Meter).in_unit(Meter).magnitude == 20
    assert (20 * Meter).in_unit(field / Meter).magnitude == 1


def test_a_common_factor_needs_no_conversion_to_the_denominator() -> None:
    span = Length.unit("test span", "test-span")

    assert (12 * span / Foot).in_unit(span / Inch).magnitude == 1


def test_lengths_pair_only_with_convertible_lengths() -> None:
    span = Length.unit("isolated span", "isolated-span")
    smoot = Length.unit("isolated smoot", "isolated-smoot")
    smoot.equals(2 * span)

    assert (1 * Foot / span).in_unit(Inch / smoot).magnitude == 24
    assert (1 * Foot * span).in_unit(smoot * Inch).magnitude == 6


@given(power=integers(-3, 3))
@example(power=1)
@example(power=-1)
def test_named_frequency_cancels_with_time(power: int) -> None:
    unit = (Fresnel * Minute) ** power

    assert (1 * unit).in_unit(One).magnitude == (60 * 10**12) ** power
    assert (1 * One).in_unit(unit).magnitude == (60 * 10**12) ** -power


def test_named_frequency_in_a_rate() -> None:
    rate = 1 * Fresnel * Meter

    assert rate.in_unit(Meter / Second).magnitude == 10**12
    assert (10**12 * Meter / Second).in_unit(rate.unit).magnitude == 1


def test_unrelated_frequency_cannot_cancel_with_time() -> None:
    frequency = Frequency.unit("isolated frequency", "isolated-frequency")

    with pytest.raises(ConversionNotFound):
        (1 * frequency * Second).in_unit(One)


@pytest.fixture(scope="module")
def independent_lengths() -> tuple[Unit, Unit]:
    span = Length.unit("independent span", "independent-span")
    smoot = Length.unit("independent smoot", "independent-smoot")
    smoot.equals(2 * span)
    return span, smoot


@given(power=integers(-3, 3))
@example(power=1)
def test_cancellation_with_independent_lengths(
    independent_lengths: tuple[Unit, Unit], power: int
) -> None:
    span, smoot = independent_lengths
    ratio = (Foot * span / smoot / Inch) ** power

    assert (1 * ratio).in_unit(One).magnitude == 6**power
    assert (1 * One).in_unit(ratio).magnitude == 6**-power


@pytest.fixture(scope="module")
def independent_squares() -> tuple[Unit, Unit]:
    large = Length.unit("large edge", "large-edge") ** 2
    small = Length.unit("small edge", "small-edge") ** 2
    large.equals(9 * small)
    return large, small


def test_registered_conversion_between_areas_in_a_rate(
    independent_squares: tuple[Unit, Unit],
) -> None:
    large, small = independent_squares

    assert (1 * large).in_unit(small).magnitude == 9
    assert (1 * large / Second).in_unit(small / Second).magnitude == 9


@given(power=integers(2, 5))
@example(power=2)
def test_powers_of_a_registered_area_ratio(
    independent_squares: tuple[Unit, Unit], power: int
) -> None:
    large, small = independent_squares
    assert (1 * large**power).in_unit(small**power).magnitude == 9**power
    assert (9**power * large**-power).in_unit(small**-power).magnitude == 1


def test_registered_area_ratio_does_not_imply_a_length_conversion(
    independent_squares: tuple[Unit, Unit],
) -> None:
    large, small = independent_squares
    with pytest.raises(ConversionNotFound):
        (1 * large.root(2)).in_unit(small.root(2))


def test_partial_area_conversion_cannot_account_for_an_extra_edge(
    independent_squares: tuple[Unit, Unit],
) -> None:
    large, small = independent_squares
    with pytest.raises(ConversionNotFound):
        (1 * large.root(2) ** 3).in_unit(small.root(2) ** 3)


@pytest.fixture(scope="module")
def squared_and_cubed_edges() -> tuple[Unit, Unit]:
    outer = Length.unit("outer edge", "outer-edge")
    inner = Length.unit("inner edge", "inner-edge")
    (outer**2).equals(9 * inner**2)
    (outer**3).equals(27 * inner**3)
    return outer, inner


@given(power=integers(2, 30))
@example(power=5)
@example(power=7)
def test_powers_combine_registered_squares_and_cubes(
    squared_and_cubed_edges: tuple[Unit, Unit], power: int
) -> None:
    outer, inner = squared_and_cubed_edges
    assert (1 * outer**power).in_unit(inner**power).magnitude == 3**power


def test_squares_and_cubes_do_not_define_individual_edges(
    squared_and_cubed_edges: tuple[Unit, Unit],
) -> None:
    outer, inner = squared_and_cubed_edges
    with pytest.raises(ConversionNotFound):
        (1 * outer).in_unit(inner)


def test_registered_cubes_and_fourth_powers_cannot_cover_a_fifth_power() -> None:
    inner = Length.unit("inner radius", "inner-radius")
    outer = Length.unit("outer radius", "outer-radius")
    (outer**3).equals(8 * inner**3)
    (outer**4).equals(16 * inner**4)

    with pytest.raises(ConversionNotFound):
        (1 * outer**5).in_unit(inner**5)


def test_shared_edges_can_be_needed_for_another_registered_product() -> None:
    a = Length.unit("edge a", "edge-a")
    b = Length.unit("edge b", "edge-b")
    x = Length.unit("edge x", "edge-x")
    y = Length.unit("edge y", "edge-y")
    (a**2).equals(4 * b**2)
    (a * x).equals(6 * b * y)

    product = 1 * a**20 * x**14
    assert product.in_unit(b**20 * y**14).magnitude == 4**3 * 6**14


def test_independent_area_ratios_combine(
    independent_squares: tuple[Unit, Unit],
) -> None:
    large, small = independent_squares
    tile = Length.unit("tile side", "tile-side") ** 2
    panel = Length.unit("panel side", "panel-side") ** 2
    panel.equals(4 * tile)

    assert (1 * large * panel).in_unit(small * tile).magnitude == 36


@given(n=integers(1, 10**50), power=integers(1, 3))
@example(n=1, power=1)
def test_registered_area_ratio_combines_with_a_time_conversion(
    independent_squares: tuple[Unit, Unit], n: int, power: int
) -> None:
    large, small = independent_squares
    rate = n * large / Second**power
    assert rate.in_unit(small / Minute**power).magnitude == n * 9 * 60**power


def test_partial_conversion_still_fails_on_a_second_attempt(
    independent_lengths: tuple[Unit, Unit],
) -> None:
    span, _ = independent_lengths
    distance = 1 * Foot * span

    with pytest.raises(ConversionNotFound):
        distance.in_unit(Inch**2)
    with pytest.raises(ConversionNotFound):
        distance.in_unit(Inch**2)


@pytest.fixture(scope="module")
def millimeter_alias() -> Unit:
    unit = Length.unit("test millimeter", "test-mm")
    unit.equals(1 * (Milli * Meter))
    return unit


@given(n=integers(-(10**25), 10**25))
def test_millimeter_definition_preserves_decimal_counts(
    millimeter_alias: Unit, n: int
) -> None:
    assert (Decimal(n) * millimeter_alias).in_unit(Milli * Meter).magnitude == n


@given(n=integers(1, 1_000_000))
@example(n=9)
def test_defining_a_unit_by_a_submultiple_preserves_counts(
    millimeter_alias: Unit, n: int
) -> None:
    assert (n * millimeter_alias).in_unit(Milli * Meter).magnitude == n
    assert (n * (Milli * Meter)).in_unit(millimeter_alias).magnitude == n


@given(n=integers(-(10**50), 10**50), power=integers(-4, 4))
def test_temperature_intervals_in_powers_of_compound_units(n: int, power: int) -> None:
    source = (AcreFoot / Acre / Fahrenheit) ** power
    target = (Meter / Kelvin) ** power
    ratio = (Fraction(3048, 10000) * Fraction(9, 5)) ** power
    reading = (n * ratio.denominator) * source

    assert reading.in_unit(target).magnitude == n * ratio.numerator


@given(n=integers(-(10**50), 10**50))
def test_volume_per_area_converts_to_depth_in_a_rate(n: int) -> None:
    square_inches_per_acre = 43560 * 12**2
    ratio = Fraction(231, square_inches_per_acre) * Fraction(254, 10) / 3600
    rate = (n * ratio.denominator) * Gallon / Acre / Hour

    assert rate.in_unit((Milli * Meter) / Second).magnitude == n * ratio.numerator
