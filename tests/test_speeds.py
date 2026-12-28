import pytest

from measured import Quantity, Speed, Unit
from measured.metric import KPH
from measured.si import Hour, Kilo, Meter
from measured.us import MPH, Mile


@pytest.mark.parametrize(
    "unit, composed, name, symbol",
    [
        (MPH, Mile / Hour, "miles per hour", "mph"),
        (KPH, Kilo * Meter / Hour, "kilometers per hour", "kph"),
    ],
)
def test_speeds(unit: Unit, composed: Unit, name: str, symbol: str) -> None:
    assert unit is composed
    assert unit.dimension is Speed
    assert unit.name == name
    assert str(60 * unit) == f"60 {symbol}"


def test_miles_per_hour_in_kilometers_per_hour() -> None:
    assert Quantity.parse("60 mph").in_unit(KPH) == 96.56064 * KPH
