from decimal import Context, Decimal, localcontext
from typing import cast

import pytest

from benchmarks.workloads import workloads
from measured import Quantity
from measured.si import Kilo, Meter


def test_native_and_measured_validate_the_same_operations() -> None:
    native = workloads("native")
    measured = workloads("measured")

    assert native
    assert measured.keys() == native.keys()


@pytest.mark.parametrize(
    "case, first, second, last",
    [
        ("add_varied", 0.57041628065525, -0.5065185316271892, -0.33977469223203993),
        ("add_tenths", -108.5, -9.6, 103.6),
        ("add_repeating", 411, 40 / 3 + 253 / 7, 596 / 3 + 852 / 7),
    ],
)
def test_addition_cycles_through_the_same_pairs(
    case: str, first: float, second: float, last: float
) -> None:
    native = workloads("native")[case]
    measured = workloads("measured")[case]

    sums = [native() for _ in range(1025)]
    lengths = [cast(Quantity, measured()) for _ in range(1025)]

    assert sums[:2] == pytest.approx([first, second])
    assert sums[-2:] == pytest.approx([last, first])
    assert [length.magnitude for length in lengths] == pytest.approx(sums, rel=1e-12)
    assert all(length.unit == Meter for length in lengths)


@pytest.mark.parametrize(
    "case, expected",
    [
        ("equal_length", True),
        ("equal_reverse", True),
        ("equal_int_length", True),
        ("equal_float_int", False),
        ("order_temperature", True),
        ("order_mixed", False),
        ("scalar_fresh_compare", True),
    ],
)
def test_comparisons_agree_with_native(case: str, expected: bool) -> None:
    assert workloads("native")[case]() is expected
    assert workloads("measured")[case]() is expected


@pytest.mark.parametrize(
    "case",
    [
        "convert_varied",
        "convert_tenths",
        "add_cross",
        "scalar_fresh_varied",
        "scalar_fresh_tenths",
        "scalar_fresh_convert",
    ],
)
def test_cycling_inputs_start_together(case: str) -> None:
    native = workloads("native")[case]
    measured = workloads("measured")[case]
    numbers = [native() for _ in range(1025)]
    readings = [cast(Quantity, measured()).magnitude for _ in range(1025)]

    assert numbers[0] != numbers[1]
    assert numbers[0] == numbers[-1]
    assert readings == pytest.approx(numbers, rel=1e-12, abs=1e-12)


@pytest.mark.parametrize(
    "case, expected",
    [
        ("multiply_decimal_int", Decimal("36.00")),
        ("divide_decimal_int", Decimal("4.00")),
        ("multiply_int_decimal", Decimal("36")),
        ("divide_int_decimal", Decimal("4")),
        ("multiply_decimal_float", Decimal("0.75")),
        ("divide_decimal_float", Decimal("12")),
        ("multiply_float_decimal", Decimal("0.75")),
        ("divide_float_decimal", Context().divide(1, 12)),
    ],
)
def test_decimal_scaling_preserves_digits(case: str, expected: Decimal) -> None:
    with localcontext():
        native = workloads("native")[case]()
        measured = workloads("measured")[case]()

    assert isinstance(native, Decimal)
    assert isinstance(measured, Quantity)
    assert measured.unit == Meter
    assert isinstance(measured.magnitude, Decimal)
    assert native.as_tuple() == measured.magnitude.as_tuple() == expected.as_tuple()


@pytest.mark.parametrize("case", ["multiply_int_float", "divide_int_float"])
def test_mixed_operations_keep_the_prefix(case: str) -> None:
    result = workloads("measured")[case]()
    km = Kilo * Meter
    units = {"multiply_int_float": Meter * km, "divide_int_float": Meter / km}

    assert isinstance(result, Quantity)
    assert result.unit == units[case]
    assert result.magnitude == pytest.approx(workloads("native")[case]())


def test_cross_unit_order_uses_an_independent_cycle() -> None:
    cases = workloads("measured")
    native = workloads("native")["order_cross"]
    cases["add_cross"]()

    comparisons = [cases["order_cross"]() for _ in range(1024)]
    assert set(comparisons) == {True, False}
    assert comparisons == [native() for _ in range(1024)]
