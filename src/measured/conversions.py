import functools
from collections import defaultdict, deque
from decimal import Decimal
from fractions import Fraction
from math import gcd, isfinite, isqrt, ulp
from sys import float_info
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
)


class _Scale(NamedTuple):
    numerator: Numeric
    denominator: Numeric

    def __pow__(self, exponent: int) -> "_Scale":
        if exponent < 0:
            return _Scale(self.denominator, self.numerator) ** -exponent
        return _Scale(self.numerator**exponent, self.denominator**exponent)


Ratio = _Scale | Fraction
Offset = Numeric

_ratios: Dict[Unit, Dict[Unit, Ratio]] = defaultdict(dict)
_offsets: Dict[Unit, Dict[Unit, Offset]] = defaultdict(dict)


def _ratio(numerator: Numeric, denominator: Numeric) -> Ratio:
    if isinstance(numerator, int) and isinstance(denominator, int):
        return Fraction(numerator, denominator)
    return _Scale(numerator, denominator)


def equate(a: Quantity, b: Quantity) -> None:
    """Defines a conversion between one Unit and another, expressed as a ratio
    between the two."""

    if a.unit == b.unit and a.unit is not One:
        raise ValueError("No need to define conversions for a unit and itself")

    a = a.unprefixed()
    b = b.unprefixed()

    _ratios[a.unit][b.unit] = _ratio(b.magnitude, a.magnitude)
    _ratios[b.unit][a.unit] = _ratio(a.magnitude, b.magnitude)
    _offsets[a.unit].pop(b.unit, None)
    _offsets[b.unit].pop(a.unit, None)
    _clear_cache()


def translate(scale: Unit, zero: Quantity) -> None:
    """Defines a unit as a scale starting from the given zero point in another
    unit"""
    if scale == zero.unit:
        raise ValueError("No need to define conversions for a unit and itself")

    degree = zero.unit
    offset = zero.magnitude

    _ratios[degree][scale] = Fraction(1)
    _ratios[scale][degree] = Fraction(1)

    _offsets[degree][scale] = -offset
    _offsets[scale][degree] = +offset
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

    if quantity.unit.dimension != other_unit.dimension:
        raise ConversionNotFound(
            "No conversion from "
            f"{quantity.unit} ({quantity.unit.dimension}) to "
            f"{other_unit} ({other_unit.dimension})"
        )

    magnitude = quantity.magnitude
    for ratio, offset in _plan_conversion(quantity.unit, other_unit):
        magnitude = _scale(magnitude, ratio)
        if offset:
            magnitude = _add(magnitude, offset)

    return Quantity(magnitude, other_unit)


def comparable(left: Quantity, right: Quantity) -> tuple[Numeric, Numeric]:
    """Express both magnitudes on the same scale in either operand order."""
    if left.unit.dimension is not right.unit.dimension:
        raise ConversionNotFound

    # Always compare in the earlier unit. Converting a rounded value back
    # through a reciprocal can otherwise make a == b disagree with b == a.
    if left.unit._order < right.unit._order:
        second, first = comparable(right, left)
        return first, second

    path = _plan_conversion(left.unit, right.unit)
    if not path or (len(path) == 1 and not path[0][1]):
        ratio = path[0][0] if path else Fraction(1)
        a, b = left.magnitude, right.magnitude
        if isinstance(ratio, Fraction) and _finite(a) and _finite(b):
            n, d = _reading_ratio(a)
            m, e = _reading_ratio(b)
            return n * ratio.numerator * e, m * ratio.denominator * d

    return left.in_unit(right.unit).magnitude, right.magnitude


def _finite(value: Numeric) -> bool:
    if isinstance(value, Decimal):
        return value.is_finite()
    return isinstance(value, int) or isfinite(value)


def _reading_ratio(value: Numeric) -> tuple[int, int]:
    # Decimal rendering loses relative precision at the subnormal boundary.
    if (
        not isinstance(value, float)
        or value.is_integer()
        or abs(value) < float_info.min
    ):
        return value.as_integer_ratio()

    # Fractions with denominators at most d differ by at least 1/d².
    # Require another factor of d in decimal precision to distinguish
    # recurring fractions from coincidental matches to long decimals.
    reading = Decimal(str(value))
    decimal = reading.as_integer_ratio()
    steps = ulp(value).as_integer_ratio()[1]
    limit = isqrt(steps // 2)
    # A different fraction is at least 1/(decimal denominator × limit)
    # away. Skip the search when that exceeds one float step.
    if decimal[1] * limit >= steps:
        fraction = Fraction(value).limit_denominator(limit)
        # An exact binary fraction within the bound needs no inference.
        # Its shortest decimal can omit digits, as with gigabits in gibibits.
        precision = 10 ** -int(reading.as_tuple().exponent)
        if fraction == value or (
            fraction.denominator**3 <= precision and float(fraction) == value
        ):
            return fraction.as_integer_ratio()
    return decimal


def _scale(magnitude: Numeric, ratio: Ratio) -> Numeric:
    # Apply rational scales before rounding. Either an intermediate
    # product or the reciprocal alone can exceed the range of a float.
    if (
        isinstance(ratio, Fraction)
        and not isinstance(magnitude, int)
        and _finite(magnitude)
    ):
        n, d = _reading_ratio(magnitude)
        if isinstance(magnitude, Decimal):
            return Decimal(n * ratio.numerator) / (d * ratio.denominator)
        return (n * ratio.numerator) / (d * ratio.denominator)

    numerator = _mul(magnitude, ratio.numerator)
    denominator = ratio.denominator
    if isinstance(numerator, int) and isinstance(denominator, int):
        if numerator % denominator == 0:
            return numerator // denominator
        try:
            return numerator / denominator
        except OverflowError:
            return Decimal(numerator) / denominator
    return _div(numerator, denominator)


Path = List[Tuple[Ratio, Offset]]


@functools.lru_cache(maxsize=None)
def _plan_conversion(start: Unit, end: Unit) -> Path:
    source = start._unprefixed()
    target = end._unprefixed()
    path = _find_path(source, target) or _factor_path(source, target)
    # Offsets are expressed in unprefixed units. Scale the source reading
    # before applying them, and the target reading afterwards.
    return _combine_ratios(
        [
            (_ratio(*start.prefix._ratio()), 0),
            *path,
            (_ratio(*end.prefix._ratio()) ** -1, 0),
        ]
    )


def _factor_path(start: Unit, end: Unit) -> Path:
    # A conversion between two areas can still apply when both are
    # divided by the same unit, even if their lengths have no conversion.
    quotient = start / end
    numerator, denominator = quotient.as_ratio()
    direct = _find_path(numerator, denominator)
    if direct:
        return [(scale, 0) for scale, _ in direct]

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
                (scale**power, 0) for scale, _ in _find_path(factor, definition)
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
            path.extend((scale**count, 0) for scale, _ in steps)
            powers[target] += count
            power -= count
            if not power:
                break
        powers[source] = power

    if any(powers.values()):
        raise ConversionNotFound(f"No conversion from {start} to {end}")
    return path


def _combine_ratios(path: Path) -> Path:
    # Keep intermediate values like one twelfth of a foot exact until
    # the complete ratio can be applied to the original magnitude.
    combined: Path = []
    ratio = Fraction(1)
    for scale, offset in path:
        if isinstance(scale, Fraction) and not offset:
            ratio *= scale
        else:
            if ratio != 1:
                combined.append((ratio, 0))
                ratio = Fraction(1)
            combined.append((scale, offset))
    if ratio != 1:
        combined.append((ratio, 0))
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
        return [(Fraction(1), 0)]

    path = _search(start, end)
    if path:
        return path

    exponent, start, end = _reduce_dimension(start, end)
    if exponent == 1:
        return []

    # An unrelated scale may overflow at this power even when the
    # requested conversion is representable.
    return [(ratio**exponent, 0) for ratio, _ in _search(start, end)]


def _search(start: Unit, end: Unit) -> Path:
    # Prefer an exact chain of integer definitions over a rounded shortcut.
    for exact in (True, False):
        queue: deque[Tuple[Unit, Path]] = deque([(start, [])])
        visited = {start}
        while queue:
            current, path = queue.popleft()
            for neighbor, scale in _ratios[current].items():
                if neighbor in visited or (exact and not isinstance(scale, Fraction)):
                    continue
                steps = path + [(scale, _offsets[current].get(neighbor, 0))]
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
