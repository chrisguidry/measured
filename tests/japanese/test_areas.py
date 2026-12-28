import pytest

from measured import Area, Unit, japanese
from measured.si import Meter


@pytest.mark.parametrize(
    "unit, square_meters, per",
    [
        (japanese.Area勺, 4, 121),
        (japanese.Area合, 40, 121),
        (japanese.畳, 200, 121),
        (japanese.坪, 400, 121),
        (japanese.歩, 400, 121),
        (japanese.畝, 12_000, 121),
        (japanese.段, 120_000, 121),
        (japanese.町歩, 1_200_000, 121),
    ],
)
def test_areas_are_exact(unit: Unit, square_meters: int, per: int) -> None:
    assert unit.dimension is Area
    assert per * unit == square_meters * Meter**2
