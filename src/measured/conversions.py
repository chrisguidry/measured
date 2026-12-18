import functools
from collections import defaultdict, deque
from decimal import Decimal
from fractions import Fraction
from math import gcd
from typing import Dict, List, NamedTuple, Tuple

from measured import (
    FractionalDimensionError,
    Number,
    Numeric,
    One,
    Quantity,
    Unit,
    _add,
    _div,
    _mul,
    _sub,
)
from measured.arithmetic import _Affine, _finite, _reading


class _Scale(NamedTuple):
    numerator: Numeric
    denominator: Numeric

    def interval(self, power: int = 1) -> "_Scale":
        if power < 0:
            return _Scale(self.denominator, self.numerator).interval(-power)
        return _Scale(self.numerator**power, self.denominator**power)

    def convert(self, magnitude: Numeric) -> Numeric:
        return _div(_mul(magnitude, self.numerator), self.denominator)


Ratio = _Scale | _Affine

_ratios: Dict[Unit, Dict[Unit, Ratio]] = defaultdict(dict)


def _ratio(numerator: Numeric, denominator: Numeric) -> Ratio:
    if isinstance(numerator, float) or isinstance(denominator, float):
        return _Scale(numerator, denominator)
    return _Affine(
        Fraction(numerator) / Fraction(denominator),
        decimal=isinstance(numerator, Decimal) or isinstance(denominator, Decimal),
    )


def equate(a: Quantity, b: Quantity) -> None:
    """Defines a conversion between one Unit and another, expressed as a ratio
    between the two."""

    if a.unit == b.unit and a.unit is not One:
        raise ValueError("No need to define conversions for a unit and itself")

    a = a.unprefixed()
    b = b.unprefixed()

    _ratios[a.unit][b.unit] = _ratio(b.magnitude, a.magnitude)
    _ratios[b.unit][a.unit] = _ratio(a.magnitude, b.magnitude)
    _clear_cache()


def translate(scale: Unit, zero: Quantity) -> None:
    """Defines a unit as a scale starting from the given zero point in another
    unit"""
    if scale == zero.unit:
        raise ValueError("No need to define conversions for a unit and itself")

    degree = zero.unit
    offset = _reading(zero.magnitude)
    decimal = isinstance(zero.magnitude, Decimal)
    _ratios[degree][scale] = _Affine(offset=-offset, decimal=decimal)
    _ratios[scale][degree] = _Affine(offset=offset, decimal=decimal)
    _clear_cache()


def _clear_cache() -> None:
    _plan_conversion.cache_clear()
    _find_path.cache_clear()


class ConversionNotFound(ValueError):
    pass


def convert(quantity: Quantity, other_unit: Unit) -> Quantity:
    """Converts the given quantity into another unit, if possible"""
    if quantity.unit is other_unit:
        return Quantity(quantity.magnitude, other_unit)

    magnitude = quantity.magnitude
    for step in _plan_conversion(quantity.unit, other_unit):
        magnitude = step.convert(magnitude)
    return Quantity(magnitude, other_unit)


def convert_interval(quantity: Quantity, other_unit: Unit) -> Quantity:
    """Convert the distance between readings without shifting the zero point."""
    magnitude = quantity.magnitude
    for step in _plan_conversion(quantity.unit, other_unit):
        magnitude = step.interval().convert(magnitude)
    return Quantity(magnitude, other_unit)


def _exact(left: Quantity, right: Quantity) -> _Affine | None:
    path = _plan_conversion(left.unit, right.unit)
    if (
        len(path) == 1
        and isinstance(path[0], _Affine)
        and _finite(left.magnitude)
        and _finite(right.magnitude)
    ):
        return path[0]
    return None


def combine(left: Quantity, right: Quantity, *, subtract: bool) -> Quantity:
    """Add or subtract in the left unit, rounding only the final reading."""
    a, b = left.magnitude, right.magnitude
    # Fractions discard significant trailing zeros in Decimal readings.
    # Only floats need normalization when the units already agree.
    if (
        left.unit is right.unit
        and not isinstance(a, float)
        and not isinstance(b, float)
    ):
        return Quantity(_sub(a, b) if subtract else _add(a, b), left.unit)

    transform = _exact(right, left)
    if transform is not None:
        # A converted operand can round to the other operand, losing the
        # entire difference even when it is representable in the result.
        x, y = _reading(a), transform.apply(b)
        magnitude = transform.rounded(x - y if subtract else x + y, a, b)
    else:
        converted = right.in_unit(left.unit).magnitude
        magnitude = _sub(a, converted) if subtract else _add(a, converted)
    return Quantity(magnitude, left.unit)


def comparable(left: Quantity, right: Quantity) -> tuple[Numeric, Numeric]:
    """Express both magnitudes on the same scale in either operand order."""
    # Always compare in the earlier unit. Converting a rounded value back
    # through a reciprocal can otherwise make a == b disagree with b == a.
    if left.unit._order < right.unit._order:
        second, first = comparable(right, left)
        return first, second

    transform = _exact(left, right)
    if transform is not None:
        a = transform.apply(left.magnitude)
        b = _reading(right.magnitude)
        return a.numerator * b.denominator, b.numerator * a.denominator

    return left.in_unit(right.unit).magnitude, right.magnitude


Path = List[Ratio]


@functools.lru_cache(maxsize=None)
def _plan_conversion(start: Unit, end: Unit) -> Path:
    if start.dimension is not end.dimension:
        raise ConversionNotFound(
            f"No conversion from {start} ({start.dimension}) to {end} ({end.dimension})"
        )

    source = start._unprefixed()
    target = end._unprefixed()
    path = _find_path(source, target) or _factor_path(source, target)
    # Offsets are expressed in unprefixed units. Scale the source reading
    # before applying them, and the target reading afterwards.
    return _combine_ratios(
        [
            _ratio(*start.prefix._ratio()),
            *path,
            _ratio(*end.prefix._ratio()).interval(-1),
        ]
    )


def _factor_path(start: Unit, end: Unit) -> Path:
    # A conversion between two areas can still apply when both are
    # divided by the same unit, even if their lengths have no conversion.
    quotient = start / end
    numerator, denominator = quotient.as_ratio()
    direct = _find_path(numerator, denominator)
    if direct:
        return [scale.interval() for scale in direct]

    path: Path = []

    # Moving the target across the equality gives each factor a signed
    # power, even when its dimension has no exponents (degrees per radian).
    pending = list(quotient.factors.items())
    powers: Dict[Unit, int] = defaultdict(int)
    while pending:
        factor, power = pending.pop()
        definition = _simpler_definition(factor)
        if definition is not None:
            path.extend(
                scale.interval(power) for scale in _find_path(factor, definition)
            )
            pending.extend((f, p * power) for f, p in definition.factors.items())
        else:
            powers[factor] += power

    # Independent families can measure the same dimension. Cancel powers
    # only within a family connected by a conversion path.
    for source, power in powers.items():
        if power <= 0:
            continue
        for target, remaining in powers.items():
            if remaining >= 0 or source.dimension is not target.dimension:
                continue
            steps = _find_path(source, target)
            if not steps:
                continue
            count = min(power, -remaining)
            # Factors express intervals. Only whole readings have offsets.
            path.extend(scale.interval(count) for scale in steps)
            powers[target] += count
            power -= count
            if not power:
                break
        powers[source] = power

    if any(powers.values()):
        raise ConversionNotFound(f"No conversion from {start} to {end}")
    return path


def _combine_ratios(path: Path) -> Path:
    # Combine rational steps before applying them to a reading. An
    # approximate definition still requires floating-point arithmetic.
    combined: Path = []
    exact = _Affine()
    for step in path:
        if isinstance(step, _Affine):
            exact = exact.then(step)
        else:
            if exact != _Affine():
                combined.append(exact)
                exact = _Affine()
            combined.append(step)
    if exact != _Affine() or not combined:
        combined.append(exact)
    return combined


def _complexity(unit: Unit) -> tuple[int, bool]:
    # An inverse dimension like frequency can expand into a reciprocal
    # of a fundamental unit without increasing the number of exponents.
    exponents = unit.dimension.exponents
    return sum(map(abs, exponents)), any(e < 0 for e in exponents)


def _simpler_definition(unit: Unit) -> Unit | None:
    size = _complexity(unit)
    if size <= (1, False):
        return None

    def largest_factor(candidate: Unit) -> tuple[int, bool]:
        return max(map(_complexity, candidate.factors))

    # A quart leads to cubic inches through a gallon. Follow aliases but
    # require a strict decrease at each expansion to rule out cycles.
    queue = deque([unit])
    visited = {unit}
    while queue:
        candidate = queue.popleft()
        if largest_factor(candidate) < size:
            return candidate
        for neighbor in sorted(_ratios[candidate], key=largest_factor):
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append(neighbor)
    return None


@functools.lru_cache(maxsize=None)
def _find_path(start: Unit, end: Unit) -> Path:
    if start is end:
        return [_Affine()]

    path = _search(start, end)
    if path:
        return path

    exponent, start, end = _reduce_dimension(start, end)
    if exponent == 1:
        return []

    # An unrelated scale may overflow at this power even when the
    # requested conversion is representable.
    return [ratio.interval(exponent) for ratio in _search(start, end)]


def _search(start: Unit, end: Unit) -> Path:
    # Prefer a chain of exact definitions over a rounded shortcut.
    for exact in (True, False):
        queue: deque[Tuple[Unit, Path]] = deque([(start, [])])
        visited = {start}
        while queue:
            current, path = queue.popleft()
            for neighbor, scale in _ratios[current].items():
                if neighbor in visited or (exact and not isinstance(scale, _Affine)):
                    continue
                steps = path + [scale]
                if neighbor is end:
                    return steps
                visited.add(neighbor)
                queue.append((neighbor, steps))

    return []


def _reduce_dimension(start: Unit, end: Unit) -> Tuple[int, Unit, Unit]:
    """Reduce the dimension of the given units to their lowest common exponents"""
    assert start.dimension is end.dimension, (
        f"{start} ({start.dimension}) and {end} ({end.dimension}) measure "
        "different dimensions"
    )

    if start.dimension is Number:
        return 1, start, end

    exponent = gcd(*start.dimension.exponents)

    try:
        start_root = start.root(exponent)
        end_root = end.root(exponent)
    except FractionalDimensionError:
        return 1, start, end

    return exponent, start_root, end_root
