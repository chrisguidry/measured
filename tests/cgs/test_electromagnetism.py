import pytest

from measured import Quantity, Unit, approximately, cgs, physics
from measured.geometry import π
from measured.si import (
    Ampere,
    Coulomb,
    Farad,
    Henry,
    Meter,
    Ohm,
    Second,
    Siemens,
    Tesla,
    Volt,
    Watt,
    Weber,
)

c = 299_792_458


@pytest.mark.parametrize(
    "unit, count, si, per",
    [
        (cgs.Statcoulomb, 10 * c, Coulomb, 1),
        (cgs.Statampere, 10 * c, Ampere, 1),
        (cgs.Statvolt, 1_000_000, Volt, c),
        (cgs.Statohm, 100_000, Ohm, c**2),
        (cgs.Statmho, c**2, Siemens, 100_000),
        (cgs.Statfarad, c**2, Farad, 100_000),
        (cgs.Stathenry, 100_000, Henry, c**2),
        (cgs.Statweber, 1_000_000, Weber, c),
        (cgs.Stattesla, 100, Tesla, c),
        (cgs.Abampere, 1, Ampere, 10),
        (cgs.Abcoulomb, 1, Coulomb, 10),
        (cgs.Abvolt, 10**8, Volt, 1),
        (cgs.Abohm, 10**9, Ohm, 1),
        (cgs.Abmho, 1, Siemens, 10**9),
        (cgs.Abfarad, 1, Farad, 10**9),
        (cgs.Abhenry, 10**9, Henry, 1),
        (cgs.Gauss, 10_000, Tesla, 1),
        (cgs.Maxwell, 10**8, Weber, 1),
    ],
)
def test_sizes_are_exact(unit: Unit, count: int, si: Unit, per: int) -> None:
    assert unit.dimension is si.dimension
    assert count * unit == per * si


@pytest.mark.parametrize(
    "unit, si",
    [
        (cgs.Oersted, 1000 / (4 * π) * Ampere / Meter),
        (cgs.Gilbert, 10 / (4 * π) * Ampere),
    ],
)
def test_irrational_sizes(unit: Unit, si: Quantity) -> None:
    assert unit.dimension is si.unit.dimension
    assert (1 * unit).in_unit(si.unit) == approximately(si)


def test_debye() -> None:
    assert 10**18 * cgs.Debye == 1 * cgs.Statcoulomb * cgs.Centimeter


@pytest.mark.parametrize(
    "composed, named",
    [
        (cgs.Statcoulomb / Second, cgs.Statampere),
        (cgs.Statvolt / cgs.Statampere, cgs.Statohm),
        (cgs.Statampere / cgs.Statvolt, cgs.Statmho),
        (cgs.Statcoulomb / cgs.Statvolt, cgs.Statfarad),
        (cgs.Statvolt * Second / cgs.Statampere, cgs.Stathenry),
        (cgs.Statvolt * Second, cgs.Statweber),
        (cgs.Abampere * Second, cgs.Abcoulomb),
        (cgs.Abvolt / cgs.Abampere, cgs.Abohm),
        (cgs.Abampere / cgs.Abvolt, cgs.Abmho),
        (cgs.Abcoulomb / cgs.Abvolt, cgs.Abfarad),
        (cgs.Abvolt * Second / cgs.Abampere, cgs.Abhenry),
    ],
)
def test_composed_units_are_the_named_units(composed: Unit, named: Unit) -> None:
    assert composed is named


@pytest.mark.parametrize(
    "quantity, equivalent",
    [
        (1 * cgs.Statcoulomb * cgs.Statvolt, 1 * cgs.Erg),
        (1 * cgs.Abampere * cgs.Abvolt, 1 * cgs.Erg / Second),
        (10_000_000 * cgs.Abampere * cgs.Abvolt, 1 * Watt),
        (1 * cgs.Maxwell, 1 * cgs.Gauss * cgs.Centimeter**2),
        (1 * cgs.Maxwell, 1 * cgs.Abvolt * Second),
        (1 * cgs.Stattesla, 1 * cgs.Statweber / cgs.Centimeter**2),
    ],
)
def test_relations(quantity: Quantity, equivalent: Quantity) -> None:
    assert quantity.in_unit(equivalent.unit) == equivalent


def test_a_gilbert_is_an_oersted_centimeter() -> None:
    oersted_centimeter = 1 * cgs.Oersted * cgs.Centimeter
    assert (1 * cgs.Gilbert).in_unit(oersted_centimeter.unit) == approximately(
        oersted_centimeter
    )


def test_coulombs_law() -> None:
    q = 10 * cgs.Statcoulomb
    force = cgs.kₑ * q * q / (5 * cgs.Centimeter) ** 2
    assert force.in_unit(cgs.Dyne) == 4 * cgs.Dyne


def test_coulomb_constant_matches_physics() -> None:
    assert cgs.kₑ.in_unit(physics.kₑ.unit) == approximately(physics.kₑ)
