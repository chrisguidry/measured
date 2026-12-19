"""Columns of quantities that share a unit."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import FrozenInstanceError, dataclass
from decimal import Decimal
from functools import lru_cache, reduce
from itertools import islice, starmap
from math import isfinite, lcm
from operator import truediv
from sys import float_info
from typing import Any, TypeGuard, overload

from measured import NUMERIC_CLASSES, Numeric, Quantity, Unit
from measured.arithmetic import (
    _DECIMAL_SCALE,
    _FRACTION_SCALE,
    _IDENTITY,
    _add,
    _add_floats,
    _Affine,
    _decimal,
    _div,
    _float_ratio,
    _scaled_decimal,
)
from measured.conversions import (
    _combine_magnitudes,
    _convert_magnitude,
    _plan_conversion,
)


# The frozen dataclass serializes its fields. Keep derived state in a
# base slot so it also stays out of equality, hashing and repr.
class _ColumnCache:
    __slots__ = ("_readings",)
    _readings: _FloatReadings | None


@dataclass(frozen=True, slots=True)
class Quantities(_ColumnCache, Sequence[Quantity]):
    """An immutable sequence of quantities with one unit.

    Multiply a list, tuple or range by a unit, or pass the magnitudes and
    unit to the constructor. Indexing gives one quantity. Slicing keeps
    the unit even when the slice is empty.

    Conversions and additions process readings as they go. Each operation
    can reuse a bounded number of repeated float readings. A column of
    finite floats remembers its sum when the total stays within float range.

    Examples:

        >>> from measured.si import Kilo, Meter, Second
        >>> distances = [500, 1500] * Meter
        >>> distances.in_unit(Kilo * Meter).magnitudes
        (0.5, 1.5)
        >>> durations = Quantities([50, 100], Second)
        >>> assert (distances / durations)[1] == 15 * Meter / Second
        >>> assert (distances + distances).sum() == 4000 * Meter
    """

    magnitudes: tuple[Numeric, ...]
    unit: Unit

    def __init__(self, magnitudes: Iterable[Numeric], unit: Unit) -> None:
        if hasattr(self, "unit"):
            raise FrozenInstanceError("Cannot reinitialize Quantities")
        if not isinstance(unit, Unit):
            raise TypeError(f"Expected a Unit, got {unit!r}")
        if isinstance(magnitudes, (str, bytes, bytearray)):
            raise TypeError("Expected numeric magnitudes")
        values = tuple(magnitudes)
        for value in values:
            if not isinstance(value, NUMERIC_CLASSES):
                raise TypeError(f"Expected an int, float or Decimal, got {value!r}")
        object.__setattr__(self, "magnitudes", values)
        object.__setattr__(self, "unit", unit)

    def __setstate__(self, state: list[Any]) -> None:
        # A frozen dataclass would otherwise restore fields over a live column.
        self.__init__(*state)

    def __len__(self) -> int:
        return len(self.magnitudes)

    @overload
    def __getitem__(self, index: int) -> Quantity: ...  # pragma: no cover

    @overload
    def __getitem__(self, index: slice) -> Quantities: ...  # pragma: no cover

    def __getitem__(self, index: int | slice) -> Quantity | Quantities:
        if isinstance(index, slice):
            return Quantities(self.magnitudes[index], self.unit)
        return Quantity(self.magnitudes[index], self.unit)

    def _floats(self) -> _FloatReadings | None:
        try:
            return self._readings
        except AttributeError:
            values = self.magnitudes
        readings = _FloatReadings(values) if _all_floats(values) else None
        object.__setattr__(self, "_readings", readings)
        return readings

    def in_unit(self, other: Unit) -> Quantities:
        """Convert every reading to the requested unit."""
        if self.unit is other:
            return self
        path = _plan_conversion(self.unit, other)
        if len(path) == 1 and isinstance(path[0], _Affine):
            scale = path[0]
            if not scale.decimal and (readings := self._floats()):
                return Quantities(_converted_floats(readings.values, scale), other)
            if not _repeated(self.magnitudes):
                return Quantities(map(scale.convert, self.magnitudes), other)
            if scale.decimal:
                reduced = lru_cache(_CACHE_SIZE)(scale.apply)
                return Quantities(
                    (
                        _decimal(reduced(x)) if _cacheable(x) else scale.convert(x)
                        for x in self.magnitudes
                    ),
                    other,
                )
            apply = lru_cache(_CACHE_SIZE)(scale.apply_float)
            converted = (
                scale.round_ratio(*apply(x)) if _cacheable(x) else scale.convert(x)
                for x in self.magnitudes
            )
            return Quantities(converted, other)
        return Quantities((_convert_magnitude(x, path) for x in self.magnitudes), other)

    def _check_length(self, other: Quantities) -> None:
        if len(self) != len(other):
            raise ValueError(
                f"Expected equal lengths, got {len(self)} and {len(other)}"
            )

    def __add__(self, other: Quantities) -> Quantities:
        if not isinstance(other, Quantities):
            return NotImplemented
        self._check_length(other)
        if (left := self._floats()) and (right := other._floats()):
            path = _plan_conversion(other.unit, self.unit)
            if len(path) == 1 and isinstance(path[0], _Affine) and not path[0].decimal:
                scale = path[0]
                if scale is _IDENTITY:
                    if left is right:
                        return Quantities(map(_double, left.values), self.unit)
                    if not _cache_addends(left.values, right.values):
                        return Quantities(
                            map(_add_floats, left.values, right.values), self.unit
                        )
                totals = map(
                    scale.combine_ratios,
                    _ratios(left.values),
                    _ratios(right.values, scale),
                )
                return Quantities(totals, self.unit)
        add = _adder(self.unit, other, self.magnitudes)
        return Quantities(map(add, self.magnitudes, other.magnitudes), self.unit)

    def __truediv__(self, other: Quantities) -> Quantities:
        if not isinstance(other, Quantities):
            return NotImplemented
        self._check_length(other)
        left, right = self.magnitudes, other.magnitudes
        divide = truediv if _all_floats(left) and _all_floats(right) else _div
        return Quantities(map(divide, left, right), self.unit / other.unit)

    def sum(self) -> Quantity:
        """Add the readings from left to right, starting with zero in this unit."""
        values = self.magnitudes
        floats = self._floats()
        if floats and _plan_conversion(self.unit, self.unit) == [_IDENTITY]:
            if floats.total is not None:
                return Quantity(floats.total, self.unit)
            total, start = _sum_prefix(floats.values)
            ratios = _ratios(floats.values, start=start)
            for i, ratio in enumerate(ratios, start):
                step = _IDENTITY.combine_ratios(_float_ratio(total), ratio)
                if isinstance(step, Decimal):
                    # Overflow changes the type of every subsequent addition.
                    rest = reduce(_adder(self.unit, self), values[i + 1 :], step)
                    return Quantity(rest, self.unit)
                total = step
            floats.total = total
            return Quantity(total, self.unit)
        return Quantity(reduce(_adder(self.unit, self), values, 0), self.unit)


@dataclass(slots=True)
class _FloatReadings:
    values: tuple[float, ...]
    total: float | None = None


def _all_floats(values: tuple[Numeric, ...]) -> TypeGuard[tuple[float, ...]]:
    for value in values:
        if type(value) is not float or not isfinite(value):
            return False
    return bool(values)


def _converted_floats(values: tuple[float, ...], scale: _Affine) -> Iterable[Numeric]:
    p, q = scale.scale.as_integer_ratio()
    if p != 1 or scale.offset:
        return starmap(scale.round_ratio, _ratios(values, scale))

    # Division by an integer cannot overflow. Fold the decimal scale into
    # the divisor only when that product is exactly representable.
    def divide(value: float) -> float:
        n, d = _float_ratio(value)
        return n / (d * q)

    if q <= 2**53 // int(_DECIMAL_SCALE) and _scaled_decimal(values[0]) is not None:
        divisor = q * _DECIMAL_SCALE

        def convert(value: float) -> float:
            if (scaled := _scaled_decimal(value)) is not None:
                return scaled / divisor or 0.0
            return divide(value)

    else:
        convert = divide
    if _repeated(values):
        return map(lru_cache(_CACHE_SIZE)(convert), values)
    return map(convert, values)


def _double(value: float) -> float | Decimal:
    # Above the smallest normal, doubling scales both neighboring gaps
    # by two. At that boundary the gap below stays the same.
    total = value + value
    if isfinite(total) and abs(value) > float_info.min:
        return total
    return _add_floats(value, value)


def _sum_prefix(values: tuple[float, ...]) -> tuple[float, int]:
    # Within the same bound as _scaled_decimal, every rounded partial sum
    # reads back as exactly this count of ten-thousandths. Resume ordinary
    # addition before the first step that could change the next reading.
    limit = 2**26 * _DECIMAL_SCALE
    total = 0.0
    for i, value in enumerate(values):
        scaled = _scaled_decimal(value)
        if scaled is None or abs(total + scaled) >= limit:
            return _fractional_prefix(values, total / _DECIMAL_SCALE, i)
        total += scaled
    return total / _DECIMAL_SCALE, len(values)


def _fraction_count(value: float, scale: float, bound: int) -> int | None:
    if abs(value) < bound:
        count = round(value * scale)
        if count / scale == value:
            return count
    return None


# Through sevenths the common denominator is 420. Below 2**18 a step
# is at most 2**-35 < 1/420**4, so the same uniqueness argument as in
# _add_floats applies to every reading and partial sum.
_SUM_SCALE = float(lcm(*range(1, 8)))


def _fractional_prefix(
    values: tuple[float, ...], total: float, start: int
) -> tuple[float, int]:
    count = _fraction_count(total, _SUM_SCALE, 2**18)
    if count is None:
        return total, start
    for i in range(start, len(values)):
        term = _fraction_count(values[i], _SUM_SCALE, 2**18)
        if term is None or abs(count + term) >= 2**18 * _SUM_SCALE:
            return count / _SUM_SCALE, i
        count += term
    return count / _SUM_SCALE, len(values)


_SAMPLE_SIZE = 128


def _cache_addends(left: tuple[float, ...], right: tuple[float, ...]) -> bool:
    if not (_repeated(left) or _repeated(right)):
        return False
    # An initial run of short decimals can hide recurring fractions later
    # in the column. Sample across the column before skipping the cache.
    stride = (len(left) + _SAMPLE_SIZE - 1) // _SAMPLE_SIZE
    a, b = left[::stride], right[::stride]
    if 2 * len(set(a)) < len(a) or 2 * len(set(b)) < len(b):
        return True
    # Direct addition needs both columns to fit the same denominator.
    sample = a + b
    if all(_scaled_decimal(value) is not None for value in sample):
        return False
    return any(
        _fraction_count(value, _FRACTION_SCALE, 2**14) is None for value in sample
    )


def _ratios(
    values: tuple[float, ...], scale: _Affine = _IDENTITY, *, start: int = 0
) -> Iterable[tuple[int, int]]:
    if start == len(values):
        return ()
    readings = islice(values, start, None) if start else values
    if _repeated(values):
        read = _float_ratio if scale is _IDENTITY else scale.apply_float
        return map(lru_cache(_CACHE_SIZE)(read), readings)
    ratios = map(_float_ratio, readings)
    if scale is _IDENTITY:
        return ratios
    p, q = scale.scale.as_integer_ratio()
    if scale.offset:
        # Put the scale and offset over one denominator for the whole column.
        a, b = scale.offset.as_integer_ratio()
        p, a, q = p * b, a * q, q * b
        return ((n * p + d * a, d * q) for n, d in ratios)
    return ((n * p, d * q) for n, d in ratios)


# Bound each operation's cache in case only the sample repeats.
# Cache exact ratios so every result still rounds in the active
# Decimal context and sets its flags.
_CACHE_SIZE = 2048


def _cacheable(value: Numeric) -> TypeGuard[float]:
    return type(value) is float and isfinite(value)


def _repeated(values: tuple[Numeric, ...]) -> bool:
    # A short sample avoids building a cache for continuously varying readings.
    seen: set[Numeric] = set()
    for value in values[:_SAMPLE_SIZE]:
        if not _cacheable(value):
            return False
        if value in seen:
            return True
        seen.add(value)
    return False


def _adder(
    left: Unit, column: Quantities, left_values: tuple[Numeric, ...] = ()
) -> Callable[[Numeric, Numeric], Numeric]:
    right = column.unit
    repeated = _repeated(column.magnitudes)
    # Check different units even for empty columns. A shared prefix may
    # overflow when evaluated, so wait until a float needs normalization.
    same_unit = left is right
    path = None if same_unit and not repeated else _plan_conversion(right, left)

    def add(a: Numeric, b: Numeric) -> Numeric:
        nonlocal path
        if same_unit and not isinstance(a, float) and not isinstance(b, float):
            return _add(a, b)
        if path is None:
            path = _plan_conversion(right, left)
        return _combine_magnitudes(a, b, path, same_unit)

    if repeated and path and len(path) == 1 and isinstance(path[0], _Affine):
        scale = path[0]
        read = (
            lru_cache(_CACHE_SIZE)(_float_ratio)
            if _repeated(left_values)
            else _float_ratio
        )
        apply = lru_cache(_CACHE_SIZE)(scale.apply_float)

        def add_repeated(a: Numeric, b: Numeric) -> Numeric:
            if _cacheable(a) and _cacheable(b):
                return scale.combine_ratios(read(a), apply(b))
            return add(a, b)

        return add_repeated
    return add
