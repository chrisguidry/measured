from typing import cast

import pytest

from benchmarks.lists import list_workload
from measured import Quantities, Quantity, Unit
from measured.si import Kilo, Meter, Second


@pytest.mark.parametrize("size", [10, 1000, 100000])
def test_list_sizes(size: int) -> None:
    construct = list_workload("native", f"list_construct_{size}")
    assert len(cast(list[float], construct())) == size


@pytest.mark.parametrize(
    "operation, unit, first, last",
    [
        ("construct", Meter, 71.9, 60.2),
        ("convert", Kilo * Meter, 0.0719, 0.0602),
        ("add", Meter, 96.9, 121.7),
        ("divide", Meter / Second, 71.9 / 25, 60.2 / 61.5),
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
def test_list_sum_preserves_meters(library: str) -> None:
    native = list_workload("native", "list_sum_10")()
    measured = list_workload(library, "list_sum_10")()

    assert native == pytest.approx(591.3)
    assert isinstance(measured, Quantity)
    assert measured.magnitude == pytest.approx(591.3)
    assert measured.unit == Meter
