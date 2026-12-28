import pytest

from measured import Length, Mass, Quantity, Unit, textiles
from measured.si import Deci, Gram, Kilo, Meter


# https://en.wikipedia.org/wiki/Units_of_textile_measurement
@pytest.mark.parametrize(
    "quantity, equivalent",
    [
        (1 * textiles.Tex, 1 * Gram / (1 * Kilo * Meter)),
        (9 * textiles.Denier, 1 * textiles.Tex),
        (1 * textiles.Denier, 1 * Gram / (9000 * Meter)),
    ],
)
def test_linear_densities_are_exact(quantity: Quantity, equivalent: Quantity) -> None:
    assert quantity.unit.dimension is Mass / Length
    assert quantity == equivalent


@pytest.mark.parametrize(
    "unit, symbol", [(textiles.Tex, "tex"), (textiles.Denier, "den")]
)
def test_symbols(unit: Unit, symbol: str) -> None:
    assert str(unit) == symbol
    assert Unit.parse(symbol) is unit


def test_decitex_is_a_tenth_of_a_tex() -> None:
    assert Unit.parse("dtex") == Deci * textiles.Tex
    assert 10 * Unit.parse("dtex") == 1 * textiles.Tex
