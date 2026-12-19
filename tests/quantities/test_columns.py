import pickle
from collections.abc import Callable, Sequence
from dataclasses import asdict
from decimal import Decimal, Inexact, localcontext
from math import inf, nan
from operator import add, truediv
from sys import float_info
from typing import Any, assert_type

import pytest
from hypothesis import example, given
from hypothesis.strategies import decimals, floats, integers, lists, one_of, tuples

from measured import Length, Numeric, Prefix, Quantities, Quantity, Unit, conversions
from measured.conversions import ConversionNotFound
from measured.si import Celsius, Degree, Kilo, Meter, Milli, Minute, Radian, Second
from measured.us import Fahrenheit

counts = integers(-1_000_000, 1_000_000)
readings = one_of(counts, counts.map(lambda n: n / 10), decimals(-100, 100, places=2))


@given(values=lists(readings))
def test_column_is_a_sequence_of_quantities(values: list[Numeric]) -> None:
    column = assert_type(values * Meter, Quantities)

    assert isinstance(column, Sequence)
    assert column.unit is Meter
    assert column.magnitudes == tuple(values)
    assert list(column) == [v * Meter for v in values]


def test_constructor_copies_the_input() -> None:
    values = [1, 2]
    column = Quantities(values, Meter)
    values[0] = 3

    assert column.magnitudes == (1, 2)


def test_column_is_immutable() -> None:
    column = (1, 2) * Meter

    with pytest.raises(AttributeError):
        column.unit = Second  # ty: ignore[invalid-assignment] tests immutability
    with pytest.raises(AttributeError):
        column.magnitudes = ()  # ty: ignore[invalid-assignment] tests immutability


@pytest.mark.parametrize("field", ["magnitudes", "unit"])
def test_column_fields_cannot_be_deleted(field: str) -> None:
    column = (1, 2) * Meter
    with pytest.raises(AttributeError):
        delattr(column, field)

    assert column == (1, 2) * Meter


def test_index_and_slice_keep_the_unit() -> None:
    column = assert_type(range(5) * Meter, Quantities)

    assert assert_type(column[-1], Quantity) == 4 * Meter
    assert assert_type(column[::-2], Quantities).magnitudes == (4, 2, 0)
    assert column[:0].unit is Meter
    with pytest.raises(IndexError):
        _ = column[5]


@pytest.mark.parametrize("values", ["", "12", b"12", bytearray(b"12"), [1, "2"]])
def test_only_numbers_are_magnitudes(values: Any) -> None:
    with pytest.raises(TypeError):
        Quantities(values, Meter)
    with pytest.raises(TypeError):
        _ = values * Meter


def test_constructor_requires_a_unit() -> None:
    with pytest.raises(TypeError):
        Quantities([], "m")  # ty: ignore[invalid-argument-type] tests invalid unit


def assert_readings(column: Quantities, unit: Unit, expected: list[Quantity]) -> None:
    assert column.unit is unit
    assert tuple(map(repr, column.magnitudes)) == tuple(
        repr(q.magnitude) for q in expected
    )
    assert tuple(map(type, column.magnitudes)) == tuple(
        type(q.magnitude) for q in expected
    )


@pytest.mark.parametrize(
    "source, target", [(Meter, Kilo * Meter), (Fahrenheit, Celsius), (Degree, Radian)]
)
@given(values=lists(readings))
@example(values=[0.1, 0.1, 1 / 3, -0.0, -5e-324])
def test_convert(values: list[Numeric], source: Unit, target: Unit) -> None:
    converted = (values * source).in_unit(target)

    assert_readings(converted, target, [(v * source).in_unit(target) for v in values])


@pytest.mark.parametrize(
    "left, right",
    [(Meter, Meter), (Meter, Milli * Meter), (Celsius, Fahrenheit), (Radian, Degree)],
)
@given(pairs=lists(tuples(readings, readings)))
@example(pairs=[(0.1, 0.2)])
@example(pairs=[(1 / 3, 0.2), (1 / 3, 0.3)])
@example(pairs=[(1 / 16, 1 / 7), (1 / 16, 1 / 7)])
@example(pairs=[(2**55, 1 - 1000 * 2**55)])
def test_add(pairs: list[tuple[Numeric, Numeric]], left: Unit, right: Unit) -> None:
    a = [x for x, _ in pairs] * left
    b = [y for _, y in pairs] * right

    assert_readings(a + b, left, [x * left + y * right for x, y in pairs])


tenths_of_millimeters = integers(-(2**26) * 10_000, 2**26 * 10_000)


@given(pairs=lists(tuples(tenths_of_millimeters, tenths_of_millimeters)))
@example(pairs=[(1000, 2000), (1000, -1000), (1, 3)])
def test_columns_round_after_scaling_or_adding(pairs: list[tuple[int, int]]) -> None:
    left = [x / 10_000 for x, _ in pairs] * Meter
    right = [y / 10_000 for _, y in pairs] * Meter

    assert left.in_unit(Kilo * Meter).magnitudes == tuple(
        x / 10_000_000 for x, _ in pairs
    )
    assert (left + right).magnitudes == tuple((x + y) / 10_000 for x, y in pairs)


@given(values=lists(floats(allow_nan=False, allow_infinity=False)))
@example(values=[-0.0, 5e-324, float_info.min, 1 / 3, 0.1, 1e308])
def test_adding_a_column_to_itself(values: list[float]) -> None:
    column = values * Meter

    assert_readings(column + column, Meter, [x * Meter + x * Meter for x in values])


@given(trips=lists(tuples(readings, integers(1, 1000))))
@example(trips=[(-0.0, 1), (Decimal("0.1"), 3)])
def test_divide(trips: list[tuple[Numeric, int]]) -> None:
    distances = [x for x, _ in trips] * Meter
    durations = [y / 10 for _, y in trips] * Second

    expected = [(x * Meter) / (y / 10 * Second) for x, y in trips]
    assert_readings(distances / durations, Meter / Second, expected)


@given(values=lists(readings))
@example(values=[])
@example(values=[1e20, 1, -1e20])
@example(values=[Decimal("1.200"), Decimal("-0.10")])
def test_sum_is_left_to_right(values: list[Numeric]) -> None:
    total = (values * Meter).sum()
    expected = sum([v * Meter for v in values], 0 * Meter)

    assert total.unit is Meter
    assert repr(total.magnitude) == repr(expected.magnitude)
    assert type(total.magnitude) is type(expected.magnitude)


@given(values=lists(tenths_of_millimeters, min_size=1))
@example(values=[-1, 1, 0])
@example(values=[2**25 * 10_000, 2**25 * 10_000, -1])
def test_decimal_column_sum_matches_sequential_addition(values: list[int]) -> None:
    column = [v / 10_000 for v in values] * Meter
    expected = sum(column, 0.0 * Meter)

    assert repr(column.sum().magnitude) == repr(expected.magnitude)


@given(values=lists(integers(-(10**8), 10**8).map(lambda n: n / 420), min_size=1))
@example(values=[0.1, 1 / 3, 1 / 7, 1 / 11])
@example(values=[0.01, 1 / 7])
@example(values=[1 / 3, 2.0**17, 2.0**17, -1 / 3])
@example(values=[1 / 3, 1e308, 1e308, -1e308])
def test_fractional_column_sum_matches_sequential_addition(values: list[float]) -> None:
    column = values * Meter
    expected = sum(column, 0.0 * Meter)

    assert repr(column.sum().magnitude) == repr(expected.magnitude)


@pytest.mark.parametrize("unit", [Meter, Kilo * Meter])
def test_special_values(unit: Unit) -> None:
    values = [-0.0, inf, -inf, nan]
    column = values * Meter

    assert_readings(
        column.in_unit(unit), unit, [(v * Meter).in_unit(unit) for v in values]
    )
    assert_readings(
        [1] * len(values) * unit + column, unit, [1 * unit + v * Meter for v in values]
    )


def test_sum_respects_decimal_precision() -> None:
    values = [Decimal("123.45"), Decimal("-123.45")]
    with localcontext(prec=3):
        assert (values * Meter).sum().magnitude == sum(
            [x * Meter for x in values], 0 * Meter
        ).magnitude


@pytest.mark.parametrize("operation", [add, truediv])
def test_lengths_must_match(operation: Callable[..., Any]) -> None:
    with pytest.raises(ValueError, match="2.*1"):
        operation([1, 2] * Meter, [0] * Meter)


@pytest.mark.parametrize("operation", [add, truediv])
def test_scalar_operands_are_unsupported(operation: Callable[..., Any]) -> None:
    with pytest.raises(TypeError):
        operation([1] * Meter, 1 * Meter)


def test_zero_divisor() -> None:
    with pytest.raises(ZeroDivisionError):
        _ = ([3] * Meter) / ([0] * Second)


@pytest.mark.parametrize("values", [[], [1]])
def test_incompatible_units(values: list[int]) -> None:
    distances = values * Meter
    with pytest.raises(ConversionNotFound):
        distances.in_unit(Second)
    with pytest.raises(ConversionNotFound):
        _ = distances + values * Second


@pytest.mark.parametrize("values", [[], [1, 2]])
def test_integer_addition_never_evaluates_a_shared_prefix(values: list[int]) -> None:
    unit = Prefix(10, 310.5) * Meter
    column = values * unit

    assert (column + column).magnitudes == tuple(2 * v for v in values)
    assert column.sum().magnitude == sum(values)


@pytest.mark.parametrize(
    "unit, target", [(Meter, Kilo * Meter), (Fahrenheit, Celsius), (Degree, Radian)]
)
def test_repeated_floats_among_other_readings(unit: Unit, target: Unit) -> None:
    values: list[Numeric] = [
        -0.0,
        0.0,
        1.0,
        1.0,
        0.1,
        0.1,
        1,
        Decimal("1.00"),
        0.0,
        -0.0,
        inf,
        nan,
    ]
    column = values * unit
    converted = column.in_unit(target)
    totals = values * target + column

    assert_readings(converted, target, [(x * unit).in_unit(target) for x in values])
    assert_readings(totals, target, [x * target + x * unit for x in values])


@pytest.mark.parametrize(
    "tail", [[1, Decimal("1.00")], [0.0, -0.0], [inf, -inf], [1e308, 1e308]]
)
def test_repeated_floats_in_running_total(tail: list[Numeric]) -> None:
    values: list[Numeric] = [1.0, 1.0, 1 / 3, 1 / 3, *tail, 0.1]
    total = (values * Meter).sum()
    expected = sum([x * Meter for x in values], 0 * Meter)

    assert repr(total.magnitude) == repr(expected.magnitude)


def test_add_repeated_offsets_to_distinct_readings() -> None:
    values = [0.1, -0.0, 1 / 3, 0.2]
    offsets = [0.0, -0.0, -0.0, 0.0]
    totals = values * Meter + offsets * Meter
    expected = [x * Meter + y * Meter for x, y in zip(values, offsets, strict=True)]

    assert_readings(totals, Meter, expected)


def test_repeated_temperatures_cancel_before_rounding() -> None:
    totals = [-0.1, -0.1] * Celsius + [32.2, 32.2] * Fahrenheit

    assert totals.magnitudes == (1 / 90, 1 / 90)


def test_repeated_readings_on_a_decimal_scale() -> None:
    scale = Length.unit("decimal offset", "decimal-offset")
    conversions.translate(scale, Decimal("1.25") * Meter)
    readings = [0.1, 0.1, 0] * scale

    with localcontext(prec=2):
        converted = readings.in_unit(Meter)
        totals = [-1.3, -1.3, -1.3] * Meter + readings

    assert converted.magnitudes == (Decimal("1.4"), Decimal("1.4"), Decimal("1.2"))
    assert totals.magnitudes == (Decimal("0.05"), Decimal("0.05"), Decimal("-0.05"))


def test_overflowing_conversion_reduces_the_ratio_before_decimal() -> None:
    # On PyPy the unreduced numerator exceeds the 4300-digit string limit.
    source = Prefix(10, 4300) * Meter

    assert (0.1 * source).in_unit(Meter).magnitude == Decimal("1e4299")
    assert ([0.1, 0.1] * source).in_unit(Meter).magnitudes == (Decimal("1e4299"),) * 2


def test_fractional_minutes_beyond_float_range_use_decimal() -> None:
    seconds = 10**400 + 1
    minutes = ([seconds] * Second).in_unit(Minute)

    assert isinstance(minutes[0].magnitude, Decimal)
    assert_readings(minutes, Minute, [(seconds * Second).in_unit(Minute)])


@pytest.mark.parametrize("prefix", [[], [0.1, 0.2]])
def test_float_sum_continues_in_decimal_after_overflow(prefix: list[float]) -> None:
    column = [*prefix, 1e308, 9e307, -1e308] * Meter

    with localcontext(prec=4) as context:
        context.clear_flags()
        total = column.sum()

        assert total.magnitude == Decimal("9e307")
        assert context.flags[Inexact]


def test_float_sum_preserves_intermediate_rounding() -> None:
    column = [1e20, 1.0, -1e20] * Meter

    assert column.sum().magnitude == 0.0


def test_reusing_a_column_preserves_its_public_state() -> None:
    column = [0.1, 2.0] * Meter
    original = pickle.dumps(column)
    display = repr(column)
    key = hash(column)
    assert (column + column).magnitudes == (0.2, 4.0)

    column.in_unit(Kilo * Meter)
    column.in_unit(Milli * Meter)
    total = column.sum()
    with pytest.raises(AttributeError):
        total.magnitude = 0  # ty: ignore[invalid-assignment] tests immutability

    assert column.sum().magnitude == 2.1
    assert repr(column) == display
    assert hash(column) == key
    assert asdict(column) == {"magnitudes": (0.1, 2.0), "unit": Meter}
    assert pickle.dumps(column) == original
    assert pickle.loads(original).sum().magnitude == 2.1


def test_reused_readings_follow_the_current_conversion() -> None:
    stride = Length.unit("redefined stride", "redefined-stride")
    stride.equals(2 * Meter)
    column = [0.1, 0.2] * stride
    offsets = [0.2, 0.1] * Meter

    assert column.in_unit(Meter).magnitudes == (0.2, 0.4)
    assert (offsets + column).magnitudes == (0.4, 0.5)
    stride.equals(3 * Meter)

    assert column.in_unit(Meter).magnitudes == (0.3, 0.6)
    assert (offsets + column).magnitudes == (0.5, 0.7)


def test_reused_floats_still_round_only_after_addition() -> None:
    temperatures = [32.2, 32.2] * Fahrenheit
    temperatures.in_unit(Celsius)
    temperatures.in_unit(Celsius)

    totals = [-0.1, -0.1] * Celsius + temperatures

    assert totals.magnitudes == (1 / 90, 1 / 90)


def test_overflowing_sum_uses_each_decimal_context() -> None:
    column = [1e308, 9.876e307] * Meter

    with localcontext(prec=3):
        assert column.sum().magnitude == Decimal("1.99e308")
    with localcontext(prec=5) as context:
        context.clear_flags()
        assert column.sum().magnitude == Decimal("1.9876e308")
        assert context.flags[Inexact]


def test_reinitializing_a_column_cannot_change_its_readings() -> None:
    column = [1.0, 2.0] * Meter
    column.in_unit(Milli * Meter)
    column.in_unit(Kilo * Meter)
    assert column.sum().magnitude == 3.0

    with pytest.raises(AttributeError):
        column.__init__([4.0, 5.0], Second)
    with pytest.raises(AttributeError):
        column.__setstate__([(4.0, 5.0), Second])

    assert column.sum() == 3.0 * Meter
    assert column.in_unit(Milli * Meter).magnitudes == (1000.0, 2000.0)
