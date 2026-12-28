import pytest

from measured import Prefix, Pressure, Quantity, Unit, pressure
from measured.si import Deci, Kilo, Milli, Pascal


# https://www.nist.gov/pml/special-publication-811/nist-guide-si-appendix-b-conversion-factors
@pytest.mark.parametrize(
    "quantity, equivalent",
    [
        (1 * pressure.Bar, 100_000 * Pascal),
        (1 * pressure.Atmosphere, 101_325 * Pascal),
        (760 * pressure.Torr, 101_325 * Pascal),
        (1_000_000_000 * pressure.MillimeterOfMercury, 133_322_387_415 * Pascal),
        (10 * pressure.InchOfMercury, 254 * pressure.MillimeterOfMercury),
    ],
)
def test_pressures_are_exact(quantity: Quantity, equivalent: Quantity) -> None:
    assert quantity.unit.dimension is Pressure
    assert quantity == equivalent


@pytest.mark.parametrize(
    "unit, symbol",
    [
        (pressure.Bar, "bar"),
        (pressure.Atmosphere, "atm"),
        (pressure.Torr, "Torr"),
        (pressure.MillimeterOfMercury, "mmHg"),
        (pressure.InchOfMercury, "inHg"),
    ],
)
def test_symbols(unit: Unit, symbol: str) -> None:
    assert str(unit) == symbol
    assert Unit.parse(symbol) is unit


@pytest.mark.parametrize(
    "symbol, prefix", [("mbar", Milli), ("kbar", Kilo), ("dbar", Deci)]
)
def test_prefixed_bars_parse(symbol: str, prefix: Prefix) -> None:
    assert Unit.parse(symbol) == prefix * pressure.Bar


def test_the_torr_and_the_millimeter_of_mercury_are_close_but_not_equal() -> None:
    torr = 7_000_000 * pressure.Torr
    millimeters = 7_000_000 * pressure.MillimeterOfMercury

    assert torr < millimeters
    assert millimeters < 7_000_001 * pressure.Torr
