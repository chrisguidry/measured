"""Columns of quantities that share a unit."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from functools import reduce
from typing import overload

from measured import NUMERIC_CLASSES, Numeric, Quantity, Unit
from measured.arithmetic import _add, _div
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
        add = _adder(self.unit, other.unit)
        return Quantities(map(add, self.magnitudes, other.magnitudes), self.unit)

    def __truediv__(self, other: Quantities) -> Quantities:
        if not isinstance(other, Quantities):
            return NotImplemented
        self._check_length(other)
        return Quantities(
            map(_div, self.magnitudes, other.magnitudes), self.unit / other.unit
        )

    def sum(self) -> Quantity:
        """Add the readings from left to right, starting with zero in this unit."""
        total = reduce(_adder(self.unit, self.unit), self.magnitudes, 0)
        return Quantity(total, self.unit)


def _adder(left: Unit, right: Unit) -> Callable[[Numeric, Numeric], Numeric]:
    # Check different units even for empty columns. A shared prefix may
    # overflow when evaluated, so wait until a float needs normalization.
    same_unit = left is right
    path = None if same_unit else _plan_conversion(right, left)

    def add(a: Numeric, b: Numeric) -> Numeric:
        nonlocal path
        if same_unit and not isinstance(a, float) and not isinstance(b, float):
            return _add(a, b)
        if path is None:
            path = _plan_conversion(right, left)
        return _combine_magnitudes(a, b, path, same_unit)

    return add
