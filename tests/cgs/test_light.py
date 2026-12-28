import pytest

from measured import Quantity, Unit, approximately, cgs
from measured.geometry import π
from measured.si import Candela, Lux, Meter


@pytest.mark.parametrize(
    "unit, si",
    [
        (cgs.Stilb, 10_000 * Candela / Meter**2),
        (cgs.Phot, 10_000 * Lux),
    ],
)
def test_sizes_are_exact(unit: Unit, si: Quantity) -> None:
    assert unit.dimension is si.unit.dimension
    assert 1 * unit == si


def test_lambert() -> None:
    assert (π * cgs.Lambert).in_unit(cgs.Stilb) == approximately(1 * cgs.Stilb)
