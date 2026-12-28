import pytest

from measured import Mass, Unit, japanese
from measured.si import Kilogram


@pytest.mark.parametrize(
    "unit, kilograms, per",
    [
        (japanese.Mass毛, 3, 800_000),
        (japanese.Mass厘, 3, 80_000),
        (japanese.Mass分, 3, 8_000),
        (japanese.匁, 3, 800),
        (japanese.百目, 3, 8),
        (japanese.斤, 3, 5),
        (japanese.貫, 15, 4),
        (japanese.丸, 30, 1),
        (japanese.担, 60, 1),
    ],
)
def test_masses_are_exact(unit: Unit, kilograms: int, per: int) -> None:
    assert unit.dimension is Mass
    assert per * unit == kilograms * Kilogram
