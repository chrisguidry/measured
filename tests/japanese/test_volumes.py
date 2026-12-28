import pytest

from measured import Unit, Volume, japanese
from measured.si import Liter


@pytest.mark.parametrize(
    "unit, liters, per",
    [
        (japanese.才, 2_401, 1_331_000),
        (japanese.勺, 2_401, 133_100),
        (japanese.合, 2_401, 13_310),
        (japanese.升, 2_401, 1_331),
        (japanese.斗, 24_010, 1_331),
        (japanese.石, 240_100, 1_331),
    ],
)
def test_volumes_are_exact(unit: Unit, liters: int, per: int) -> None:
    assert unit.dimension is Volume
    assert per * unit == liters * Liter
