import pytest

from measured import Length, Unit, japanese
from measured.si import Meter


@pytest.mark.parametrize(
    "unit, meters, per",
    [
        (japanese.毛, 1, 33_000),
        (japanese.厘, 1, 3_300),
        (japanese.分, 1, 330),
        (japanese.寸, 1, 33),
        (japanese.尺, 10, 33),
        (japanese.間, 20, 11),
        (japanese.尋, 20, 11),
        (japanese.丈, 100, 33),
        (japanese.町, 1_200, 11),
        (japanese.里, 43_200, 11),
    ],
)
def test_lengths_are_exact(unit: Unit, meters: int, per: int) -> None:
    assert unit.dimension is Length
    assert per * unit == meters * Meter
