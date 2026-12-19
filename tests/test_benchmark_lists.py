from decimal import Decimal
from typing import cast

import pytest

from benchmarks.lists import list_workload
from measured import Quantities, Quantity, Unit
from measured.si import Celsius, Kilo, Meter, Second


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


@pytest.mark.parametrize(
    "case, unit",
    [
        ("list_add_integers_1000", Meter),
        ("list_add_decimals_1000", Meter),
        ("list_self_add_1000", Meter),
        ("list_add_recurring_1000", Meter),
        ("list_repeat_long_1000", Meter),
        ("list_add_cancel_1000", Meter),
        ("list_add_thousandths_1000", Meter),
        ("list_add_intermittent_1000", Meter),
        ("list_add_tail_1000", Meter),
        ("list_add_dense_1000", Meter),
        ("list_add_fresh_1000", Meter),
        ("list_hetero_add_1000", Meter),
        ("list_convert_dyadic_1000", Kilo * Meter),
        ("list_convert_short_1000", Kilo * Meter),
        ("list_convert_repeating_1000", Kilo * Meter),
        ("list_convert_scientific_1000", Kilo * Meter),
        ("list_convert_fresh_1000", Kilo * Meter),
        ("list_hetero_convert_1000", Kilo * Meter),
        ("list_convert_offset_1000", Celsius),
        ("list_add_offset_1000", Celsius),
    ],
)
def test_list_profiles_agree(case: str, unit: Unit) -> None:
    native = cast(list[float | Decimal], list_workload("native", case)())
    measured = cast(list[Quantity], list_workload("measured", case)())
    column = list_workload("column", case)()

    assert isinstance(column, Quantities)
    assert column.unit == unit
    assert all(value.unit == unit for value in measured)
    assert len(column) == len(measured) == len(native) == 1000
    assert [float(v.magnitude) for v in measured] == pytest.approx(
        list(map(float, native))
    )
    assert list(map(float, column.magnitudes)) == pytest.approx(
        list(map(float, native))
    )


@pytest.mark.parametrize("profile", ["tenths", "recurring", "short"])
def test_fresh_sum_profiles_agree(profile: str) -> None:
    case = f"list_sum_{profile}_fresh_1000"
    native = list_workload("native", case)()
    measured = cast(Quantity, list_workload("measured", case)())
    column = cast(Quantity, list_workload("column", case)())

    assert measured.unit == column.unit == Meter
    assert measured.magnitude == pytest.approx(native)
    assert column.magnitude == pytest.approx(native)


def test_initial_repeats_give_way_to_recurring_fractions() -> None:
    values = cast(list[float], list_workload("native", "list_add_tail_1000")())

    assert values[:128] == [0.4] * 128
    assert values[128:] == [1 / 3 + 1 / 7] * 872


def test_intermittent_readings_repeat_after_the_initial_run() -> None:
    values = cast(list[float], list_workload("native", "list_add_intermittent_1000")())

    assert values[:8] == [0.1 + 0.2] * 8
    assert len(set(values[8:])) == 496
    assert values[8:504] == values[504:]
