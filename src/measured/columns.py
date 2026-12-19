"""Columns of quantities that share a unit."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache, reduce
from itertools import starmap
from math import isfinite
from operator import truediv
from typing import TypeGuard, overload

from measured import NUMERIC_CLASSES, Numeric, Quantity, Unit
from measured.arithmetic import _add, _Affine, _decimal, _div, _float_ratio
from measured.conversions import (
    _combine_magnitudes,
    _convert_magnitude,
    _plan_conversion,
)


@dataclass(frozen=True, slots=True)
class Quantities(Sequence[Quantity]):
    """An immutable sequence of quantities with one unit.

    Multiply a list, tuple or range by a unit, or pass the magnitudes and
    unit to the constructor. Indexing gives one quantity. Slicing keeps
    the unit even when the slice is empty.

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

    def in_unit(self, other: Unit) -> Quantities:
        """Convert every reading to the requested unit."""
        if self.unit is other:
            return self
        path = _plan_conversion(self.unit, other)
        if len(path) == 1 and isinstance(path[0], _Affine):
            scale = path[0]
            if not scale.decimal and _floats(self.magnitudes):
                ratios = _ratios(self.magnitudes, scale)
                return Quantities(starmap(scale.round_ratio, ratios), other)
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
        left, right = self.magnitudes, other.magnitudes
        if _floats(left) and _floats(right):
            path = _plan_conversion(other.unit, self.unit)
            if len(path) == 1 and isinstance(path[0], _Affine) and not path[0].decimal:
                scale = path[0]
                totals = map(scale.combine_ratios, _ratios(left), _ratios(right, scale))
                return Quantities(totals, self.unit)
        add = _adder(self.unit, other, self.magnitudes)
        return Quantities(map(add, self.magnitudes, other.magnitudes), self.unit)

    def __truediv__(self, other: Quantities) -> Quantities:
        if not isinstance(other, Quantities):
            return NotImplemented
        self._check_length(other)
        left, right = self.magnitudes, other.magnitudes
        divide = truediv if _floats(left) and _floats(right) else _div
        return Quantities(map(divide, left, right), self.unit / other.unit)

    def sum(self) -> Quantity:
        """Add the readings from left to right, starting with zero in this unit."""
        values = self.magnitudes
        if _floats(values) and _plan_conversion(self.unit, self.unit) == [_IDENTITY]:
            total = 0.0
            for i, ratio in enumerate(_ratios(values)):
                step = _IDENTITY.combine_ratios(_float_ratio(total), ratio)
                if isinstance(step, Decimal):
                    # Overflow changes the type of every subsequent addition.
                    rest = reduce(_adder(self.unit, self), values[i + 1 :], step)
                    return Quantity(rest, self.unit)
                total = step
            return Quantity(total, self.unit)
        return Quantity(reduce(_adder(self.unit, self), values, 0), self.unit)


_IDENTITY = _Affine()


def _floats(values: tuple[Numeric, ...]) -> TypeGuard[tuple[float, ...]]:
    for value in values:
        if type(value) is not float or not isfinite(value):
            return False
    return bool(values)


def _ratios(
    values: tuple[float, ...], scale: _Affine = _IDENTITY
) -> Iterable[tuple[int, int]]:
    read = _float_ratio if scale == _IDENTITY else scale.apply_float
    if _repeated(values):
        read = lru_cache(_CACHE_SIZE)(read)
    return map(read, values)


# Bound each operation's cache in case only the sample repeats.
# Cache exact ratios so every result still rounds in the active
# Decimal context and sets its flags.
_CACHE_SIZE = 2048


def _cacheable(value: Numeric) -> TypeGuard[float]:
    return type(value) is float and isfinite(value)


def _repeated(values: tuple[Numeric, ...]) -> bool:
    # A short sample avoids building a cache for continuously varying readings.
    seen: set[Numeric] = set()
    for value in values[:128]:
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
