from typing import cast

import pytest

from benchmarks.lists import list_workload
from measured import Quantities, Quantity, Unit
from measured.si import Kilo, Meter, Second


@pytest.mark.parametrize("size", [10, 1000, 100000])
def test_list_sizes(size: int) -> None:
    construct = list_workload("native", f"list_construct_{size}")
    assert len(cast(list[float], construct())) == size


@pytest.mark.parametrize("size", [10, 1000, 100000])
def test_varied_readings_are_distinct_and_signed(size: int) -> None:
    construct = list_workload("native", f"list_construct_varied_{size}")
    readings = cast(list[float], construct())

    assert len(set(readings)) == size
    assert -100 <= min(readings) < 0 < max(readings) <= 100


@pytest.mark.parametrize(
    "operation, unit, first, last",
    [
        ("construct", Meter, 71.9, 60.2),
        ("convert", Kilo * Meter, 0.0719, 0.0602),
        ("add", Meter, 96.9, 121.7),
        ("divide", Meter / Second, 71.9 / 25, 60.2 / 61.5),
        ("construct_varied", Meter, 40.248687543940235, -4.93680060904083),
        ("convert_varied", Kilo * Meter, 0.04024868754394024, -0.00493680060904083),
        ("add_varied", Meter, 60.36103532559761, 75.52520058984848),
        ("add_varied_fresh", Meter, 60.36103532559761, 75.52520058984848),
        (
            "convert_varied_fresh",
            Kilo * Meter,
            0.04024868754394024,
            -0.00493680060904083,
        ),
        ("divide_varied", Meter / Second, 0.6697385633713955, -0.054706986996972656),
    ],
)
def test_list_operations_preserve_order_and_units(
    operation: str, unit: Unit, first: float, last: float
) -> None:
    name = f"list_{operation}_10"
    native = cast(list[float], list_workload("native", name)())
    measured = cast(list[Quantity], list_workload("measured", name)())
    column = list_workload("column", name)()

    assert len(native) == 10
    assert native[0] == pytest.approx(first)
    assert native[-1] == pytest.approx(last)
    assert [value.magnitude for value in measured] == pytest.approx(native, rel=1e-12)
    assert all(value.unit == unit for value in measured)
    assert isinstance(column, Quantities)
    assert column.magnitudes == pytest.approx(native, rel=1e-12)
    assert column.unit == unit


@pytest.mark.parametrize("library", ["measured", "column"])
@pytest.mark.parametrize(
    "name, expected",
    [
        ("list_sum_10", 591.3),
        ("list_sum_varied_10", 22.59049759769831),
        ("list_sum_varied_fresh_10", 22.59049759769831),
    ],
)
def test_list_sum_preserves_meters(library: str, name: str, expected: float) -> None:
    native = list_workload("native", name)()
    measured = list_workload(library, name)()

    assert native == pytest.approx(expected)
    assert isinstance(measured, Quantity)
    assert measured.magnitude == pytest.approx(expected)
    assert measured.unit == Meter


def test_fresh_add_rebuilds_both_input_columns(monkeypatch: pytest.MonkeyPatch) -> None:
    pairs: list[tuple[Quantities, Quantities]] = []
    add = Quantities.__add__

    def record(left: Quantities, right: Quantities) -> Quantities:
        pairs.append((left, right))
        return add(left, right)

    workload = list_workload("column", "list_add_varied_fresh_10")
    monkeypatch.setattr(Quantities, "__add__", record)
    workload()
    workload()

    first, second = pairs
    assert first == second
    assert first[0] is not second[0]
    assert first[1] is not second[1]
