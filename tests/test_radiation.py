import pytest

from measured import Charge, Frequency, Mass, Quantity, RadioactiveDose, Unit, radiation
from measured.si import Becquerel, Coulomb, Gray, Kilogram, Radian, Sievert


# https://www.nist.gov/pml/special-publication-811/nist-guide-si-appendix-b-conversion-factors
@pytest.mark.parametrize(
    "quantity, equivalent",
    [
        (1 * radiation.Curie, 37_000_000_000 * Becquerel),
        (100 * radiation.Rad, 1 * Gray),
        (100 * radiation.Rem, 1 * Sievert),
        (1_000_000 * radiation.Roentgen, 258 * Coulomb / Kilogram),
    ],
)
def test_radiation_units_are_exact(quantity: Quantity, equivalent: Quantity) -> None:
    assert quantity == equivalent


@pytest.mark.parametrize(
    "unit, dimension",
    [
        (radiation.Curie, Frequency),
        (radiation.Rad, RadioactiveDose),
        (radiation.Rem, RadioactiveDose),
        (radiation.Roentgen, Charge / Mass),
    ],
)
def test_dimensions(unit: Unit, dimension: object) -> None:
    assert unit.dimension is dimension


@pytest.mark.parametrize(
    "unit, symbol",
    [
        (radiation.Curie, "Ci"),
        (radiation.Rad, "RAD"),
        (radiation.Rem, "rem"),
        (radiation.Roentgen, "roentgen"),
    ],
)
def test_symbols(unit: Unit, symbol: str) -> None:
    assert str(unit) == symbol
    assert Unit.parse(symbol) is unit


def test_rad_is_still_the_radian() -> None:
    assert Unit.parse("rad") is Radian
    assert Unit.named("radiation absorbed dose") is radiation.Rad
