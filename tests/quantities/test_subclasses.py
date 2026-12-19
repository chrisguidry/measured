import pytest

from measured import Numeric, Quantity, Unit
from measured.si import Kilo, Meter, Second


class Calibrated(Quantity):
    @property
    def magnitude(self) -> Numeric:
        return 2 * super().magnitude


class Scaled(Quantity):
    @property
    def unit(self) -> Unit:
        return Kilo * super().unit


@pytest.fixture(params=[Calibrated(1, Kilo * Meter), Scaled(2, Meter)])
def distance(request: pytest.FixtureRequest) -> Quantity:
    return request.param


def test_comparing_the_reported_distance(distance: Quantity) -> None:
    assert distance == 2 * (Kilo * Meter)
    assert distance != 2 * Meter
    assert 3 * Meter < distance < 3 * (Kilo * Meter)
    assert distance > 1500 * Meter


def test_converting_the_reported_distance(distance: Quantity) -> None:
    assert distance.in_unit(Meter) == 2000 * Meter
    assert distance.unprefixed() == 2000 * Meter


def test_adding_the_reported_distance(distance: Quantity) -> None:
    assert distance + 1 * Meter == 2001 * Meter
    assert 2001 * Meter - distance == 1 * Meter


def test_scaling_the_reported_distance(distance: Quantity) -> None:
    assert distance * 2 == 4000 * Meter
    assert distance / 2 == 1000 * Meter
    assert 2 / distance == 1 * (Kilo * Meter) ** -1


def test_combining_the_reported_distance(distance: Quantity) -> None:
    assert distance * Second == 2000 * Meter * Second
    assert (2 * Second) * distance == 4000 * Meter * Second
    assert distance / (2 * Second) == 1000 * Meter / Second


def test_unary_operations_use_the_reported_distance(distance: Quantity) -> None:
    assert +distance == 2000 * Meter
    assert -distance == -2000 * Meter
    assert abs(distance) == 2000 * Meter
    assert distance**2 == 4_000_000 * Meter**2
    assert distance.root(1) == 2000 * Meter
