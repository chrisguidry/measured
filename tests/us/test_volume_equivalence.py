from fractions import Fraction

import pytest
from hypothesis import example, given
from hypothesis.strategies import integers

from measured import Unit
from measured.cli import all_equivalents
from measured.si import Deci, Liter, Meter
from measured.us import Bushel, DryGallon, DryPint, DryQuart, Foot, Gallon, Inch, Quart


@given(gallons=integers(1, 10**6))
@example(gallons=1)
@example(gallons=3)
def test_gallons_and_cubic_inches_agree_in_metric_units(gallons: int) -> None:
    cubic_inches = 231 * gallons
    cubic_meters = cubic_inches * Fraction(127, 5000) ** 3

    assert (gallons * Gallon).in_unit(Liter).magnitude == float(1000 * cubic_meters)
    assert (gallons * Gallon).in_unit(Meter**3).magnitude == float(cubic_meters)
    assert (cubic_inches * Inch**3).in_unit(Meter**3).magnitude == float(cubic_meters)


@given(liters=integers(1, 10**6))
@example(liters=9)
def test_liters_are_cubic_decimeters(liters: int) -> None:
    assert (liters * Liter).in_unit((Deci * Meter) ** 3).magnitude == liters


@given(bushels=integers(1, 10**6))
@example(bushels=1)
def test_bushels_in_dry_measures(bushels: int) -> None:
    volume = bushels * Bushel

    assert volume.in_unit(DryGallon).magnitude == 8 * bushels
    assert volume.in_unit(DryQuart).magnitude == 32 * bushels
    assert volume.in_unit(DryPint).magnitude == 64 * bushels
    assert volume.in_unit(Inch**3).magnitude == float(bushels * Fraction("2150.42"))
    assert volume.in_unit(Liter).magnitude == float(
        bushels * Fraction("35.23907016688")
    )


@pytest.mark.parametrize("unit, count", [(Gallon, 576), (Quart, 2304)])
@given(n=integers(1, 10**6))
def test_volume_one_foot_deep_in_square_feet(unit: Unit, count: int, n: int) -> None:
    # 576 gallons fill 77 cubic feet, so neither side needs rounding.
    area = n * count * unit / Foot

    assert area.in_unit(Foot**2).magnitude == n * 77


def test_cli_lists_us_volumes_in_liters() -> None:
    equivalents = {q.unit: q.magnitude for q in all_equivalents(3 * Gallon)}

    assert equivalents[Liter] == 11.356235352
    assert equivalents[Foot**3] == 77 / 192
