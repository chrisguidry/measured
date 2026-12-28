import pytest

from measured import Quantity, Unit, cgs
from measured.si import (
    Gram,
    Joule,
    Meter,
    Milli,
    Newton,
    Pascal,
    Second,
)


def test_base_units_are_the_si_units() -> None:
    assert cgs.Gram is Gram
    assert cgs.Second is Second
    assert 100 * cgs.Centimeter == 1 * Meter


@pytest.mark.parametrize(
    "unit, count, si",
    [
        (cgs.Gal, 100, 1 * Meter / Second**2),
        (cgs.Dyne, 100_000, 1 * Newton),
        (cgs.Erg, 10_000_000, 1 * Joule),
        (cgs.Barye, 10, 1 * Pascal),
        (cgs.Poise, 10, 1 * Pascal * Second),
        (cgs.Stokes, 10_000, 1 * Meter**2 / Second),
        (cgs.Kayser, 1, 100 * Meter**-1),
    ],
)
def test_sizes_are_exact(unit: Unit, count: int, si: Quantity) -> None:
    assert unit.dimension is si.unit.dimension
    assert count * unit == si


@pytest.mark.parametrize(
    "unit, base",
    [
        (cgs.Gal, cgs.Centimeter / Second**2),
        (cgs.Dyne, Gram * cgs.Centimeter / Second**2),
        (cgs.Erg, cgs.Dyne * cgs.Centimeter),
        (cgs.Barye, cgs.Dyne / cgs.Centimeter**2),
        (cgs.Poise, Gram / (cgs.Centimeter * Second)),
        (cgs.Stokes, cgs.Centimeter**2 / Second),
        (cgs.Kayser, cgs.Centimeter**-1),
    ],
)
def test_coherent_with_centimeter_gram_second(unit: Unit, base: Unit) -> None:
    assert 1 * unit == 1 * base


def test_centipoise_is_a_millipascal_second() -> None:
    assert 1 * Unit.parse("cP") == 1 * (Milli * Pascal) * Second
