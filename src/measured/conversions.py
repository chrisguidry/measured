import functools
from collections import defaultdict, deque
from decimal import Decimal
from fractions import Fraction
from math import gcd, isfinite, ulp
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
from measured.arithmetic import (
    _IDENTITY,
    _add_floats,
    _Affine,
    _conversion_ratio,
    _finite,
    _float_terms,
    _reading,
)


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
Path = List[Ratio]

_ratios: Dict[Unit, Dict[Unit, Ratio]] = defaultdict(dict)


def _ratio(numerator: Numeric, denominator: Numeric) -> Ratio:
    if isinstance(numerator, float) or isinstance(denominator, float):
        return _Scale(numerator, denominator)
    return _Affine(
        Fraction(numerator) / Fraction(denominator),
        decimal=isinstance(numerator, Decimal) or isinstance(denominator, Decimal),
    )


def _prefix_size(unit: Unit) -> Fraction:
    numerator, denominator = unit.prefix._ratio()
    return _reading(numerator) / _reading(denominator)


def _definition(a: Quantity, b: Quantity) -> Ratio:
    ratio = _ratio(b.magnitude, a.magnitude)
    if isinstance(ratio, _Scale):
        return _Scale(b.unprefixed().magnitude, a.unprefixed().magnitude)

    # Converting 1 mm to meters as a reading would round the definition
    # to a float before any quantity uses it.
    scale = ratio.scale * _prefix_size(b.unit) / _prefix_size(a.unit)
    return _Affine(scale, decimal=ratio.decimal)


def equate(a: Quantity, b: Quantity) -> None:
    """Defines a conversion between one Unit and another, expressed as a ratio
    between the two."""

    if a.unit == b.unit and a.unit is not One:
        raise ValueError("No need to define conversions for a unit and itself")

    source, target = a.unit._unprefixed(), b.unit._unprefixed()
    forward = _definition(a, b)
    _ratios[target][source] = forward.interval(-1)
    _ratios[source][target] = forward
    _clear_cache()


def translate(scale: Unit, zero: Quantity) -> None:
    """Defines a unit as a scale starting from the given zero point in another
    unit"""
    if scale == zero.unit:
        raise ValueError("No need to define conversions for a unit and itself")

    # One step on the new scale is one degree in the unit of the zero
    # point. The graph stores both readings in unprefixed units.
    degree = zero.unit._unprefixed()
    size = _prefix_size(zero.unit)
    step = size / _prefix_size(scale)
    offset = _reading(zero.magnitude) * size
    decimal = isinstance(zero.magnitude, Decimal)
    scale = scale._unprefixed()
    _ratios[degree][scale] = _Affine(1 / step, -offset / step, decimal)
    _ratios[scale][degree] = _Affine(step, offset, decimal)
    _clear_cache()


def _clear_cache() -> None:
    _plan_conversion.cache_clear()
    _find_path.cache_clear()


class _Plan(list[Ratio]):
    __slots__ = ("affine", "factors")

    def __init__(self, path: Path) -> None:
        super().__init__(path)
        self.affine: tuple[_Affine, int, int, int] | None = None
        self.factors: tuple[float, float] | None = None
        if len(path) == 1 and isinstance(step := path[0], _Affine):
            # Put scale and offset over one denominator once per unit pair.
            # Invalidating the path also discards its coefficients.
            p, q = step.scale.as_integer_ratio()
            a, b = step.offset.as_integer_ratio()
            self.affine = step, p * b, a * q, q * b
            if not a and abs(p) <= 2**53 and q <= 2**53:
                self.factors = float(p), float(q)


class ConversionNotFound(ValueError):
    pass


def convert(quantity: Quantity, other_unit: Unit) -> Quantity:
    """Converts the given quantity into another unit, if possible"""
    if quantity.unit is other_unit:
        return Quantity(quantity.magnitude, other_unit)

    path = _plan_conversion(quantity.unit, other_unit)
    return Quantity(_convert_magnitude(quantity.magnitude, path), other_unit)


def _integer_result(transform: _Affine, numerator: int, denominator: int) -> Numeric:
    if not transform.decimal and numerator % denominator == 0:
        return numerator // denominator
    return transform.round_ratio(numerator, denominator)


def _convert_magnitude(magnitude: Numeric, path: _Plan) -> Numeric:
    if path.affine is not None:
        transform, p, offset, q = path.affine
        if type(magnitude) is float and isfinite(magnitude):
            n, d = _conversion_ratio(magnitude)
            return transform.round_ratio(n * p + d * offset, d * q)
        if type(magnitude) is int:
            return _integer_result(transform, magnitude * p + offset, q)
        if type(magnitude) is Decimal and magnitude.is_finite():
            n, d = magnitude.as_integer_ratio()
            return transform.rounded(Fraction(n * p + d * offset, d * q), magnitude)
    for step in path:
        magnitude = step.convert(magnitude)
    return magnitude


def convert_interval(quantity: Quantity, other_unit: Unit) -> Quantity:
    """Convert the distance between readings without shifting the zero point."""
    magnitude = quantity.magnitude
    for step in _plan_conversion(quantity.unit, other_unit):
        magnitude = step.interval().convert(magnitude)
    return Quantity(magnitude, other_unit)


def combine(left: Quantity, right: Quantity, *, subtract: bool) -> Quantity:
    """Add or subtract in the left unit, rounding only the final reading."""
    a, b = left.magnitude, right.magnitude
    # Fractions discard significant trailing zeros in Decimal readings.
    # Only floats need normalization when the units already agree.
    same_unit = left.unit is right.unit
    if same_unit and not isinstance(a, float) and not isinstance(b, float):
        return Quantity(_sub(a, b) if subtract else _add(a, b), left.unit)

    path = _plan_conversion(right.unit, left.unit)
    magnitude = _combine_magnitudes(a, b, path, same_unit, subtract=subtract)
    return Quantity(magnitude, left.unit)


def _combine_magnitudes(
    a: Numeric, b: Numeric, path: _Plan, same_unit: bool, *, subtract: bool = False
) -> Numeric:
    affine = path.affine
    if affine is not None:
        transform, p, offset, q = affine
        # A converted operand can round to the other operand, losing the
        # entire difference even when it is representable in the result.
        if type(a) is float and type(b) is float:
            if isfinite(a) and isfinite(b):
                if transform is _IDENTITY:
                    return _add_floats(a, -b if subtract else b)
                right, left, denominator = _float_terms(b, a, p, offset, q)
                return transform.round_ratio(
                    left - right if subtract else left + right, denominator
                )
        elif type(a) is int and type(b) is int:
            right = b * p + offset
            return _integer_result(
                transform, a * q - right if subtract else a * q + right, q
            )
        elif _finite(b) and _finite(a):
            x, dx = _conversion_ratio(a)
            y, dy = _conversion_ratio(b)
            left, right = x * dy * q, (y * p + dy * offset) * dx
            numerator = left - right if subtract else left + right
            denominator = dx * dy * q
            if type(a) in (int, float) and type(b) in (int, float):
                return transform.round_ratio(numerator, denominator)
            return transform.rounded(Fraction(numerator, denominator), a, b)

    converted = b if same_unit else _convert_magnitude(b, path)
    return _sub(a, converted) if subtract else _add(a, converted)


def comparable(left: Quantity, right: Quantity) -> tuple[Numeric, Numeric]:
    """Express both magnitudes on the same scale in either operand order."""
    # Always compare in the earlier unit. Converting a rounded value back
    # through a reciprocal can otherwise make a == b disagree with b == a.
    reverse = left.unit._order < right.unit._order
    if reverse:
        left, right = right, left

    a, b = left.magnitude, right.magnitude
    plan = _plan_conversion(left.unit, right.unit)
    affine = plan.affine
    if affine is not None:
        _, p, offset, q = affine
        if type(a) is float and type(b) is float:
            if isfinite(a) and isfinite(b):
                if plan.factors is not None:
                    first, second = plan.factors
                    ax, by = a * first, b * second
                    # Normal readings have relative error at most 2**-53.
                    # Subnormals are exact. With exact factors, scaling and
                    # rounding cost less than two steps per product. Allow
                    # twice that for subtraction. Overflow gives an infinite
                    # bound. Only the exact path can establish equality.
                    if ax != by and abs(ax - by) > 4.0 * (ulp(ax) + ulp(by)):
                        return (by, ax) if reverse else (ax, by)
                x, y, _ = _float_terms(a, b, p, offset, q)
                return (y, x) if reverse else (x, y)
        elif _finite(a) and _finite(b):
            if type(a) is int and type(b) is int:
                x, y = a * p + offset, b * q
            else:
                n, d = _conversion_ratio(a)
                m, f = _conversion_ratio(b)
                x, y = (n * p + d * offset) * f, m * q * d
            return (y, x) if reverse else (x, y)
    converted = left.in_unit(right.unit).magnitude
    return (b, converted) if reverse else (converted, b)


@functools.lru_cache(maxsize=None)
def _plan_conversion(start: Unit, end: Unit) -> _Plan:
    if start.dimension is not end.dimension:
        raise ConversionNotFound(
            f"No conversion from {start} ({start.dimension}) to {end} ({end.dimension})"
        )

    source = start._unprefixed()
    target = end._unprefixed()
    path = _find_path(source, target) or _factor_path(source, target)
    # Offsets are expressed in unprefixed units. Scale the source reading
    # before applying them, and the target reading afterwards.
    path = _combine_ratios(
        [
            _ratio(*start.prefix._ratio()),
            *path,
            _ratio(*end.prefix._ratio()).interval(-1),
        ]
    )
    return _Plan(path)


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
        compound = _compound_path(powers)
        if compound is None:
            raise ConversionNotFound(f"No conversion from {start} to {end}")
        path.extend(compound)
    return path


def _compound_path(powers: Dict[Unit, int]) -> Path | None:
    # A conversion registered for a product only applies to whole copies
    # of that product. A ratio of squares says nothing about single edges.
    candidates = [
        unit
        for unit, edges in _ratios.items()
        if edges and unit.factors.keys() <= powers.keys()
    ]
    matches: dict[Unit, Path] = {}
    for source in candidates:
        for target in candidates:
            if source is target or source.dimension is not target.dimension:
                continue
            ratio = source / target
            if _copies(powers, ratio) > 0 and (steps := _search(source, target)):
                matches[ratio] = steps
    return _match_products(powers, matches)


def _copies(powers: Dict[Unit, int], ratio: Unit) -> int:
    return min(powers.get(f, 0) // p for f, p in ratio.factors.items())


def _match_products(powers: Dict[Unit, int], matches: dict[Unit, Path]) -> Path | None:
    if not any(powers.values()):
        return []

    available = {r: path for r, path in matches.items() if _copies(powers, r) > 0}
    options = {
        f: [r for r in available if f in r.factors] for f, p in powers.items() if p
    }
    for f, ratios in options.items():
        if not ratios or powers[f] % gcd(*(r.factors[f] for r in ratios)):
            return None

    # Reserve scarce factors first. If only one product contains this
    # factor, it must cover the entire power. Otherwise seven edges may
    # need two squares and a cube instead of three squares.
    factor = min(options, key=lambda f: len(options[f]))
    for ratio in options[factor]:
        steps = available.pop(ratio)
        maximum = _copies(powers, ratio)
        minimum = 1 if any(factor in r.factors for r in available) else maximum
        for count in range(maximum, minimum - 1, -1):
            remainder = powers.copy()
            for f, p in ratio.factors.items():
                remainder[f] -= count * p
            tail = _match_products(remainder, available)
            if tail is not None:
                return [scale.interval(count) for scale in steps] + tail
    return None


def _combine_ratios(path: Path) -> Path:
    # Combine rational steps before applying them to a reading. An
    # approximate definition still requires floating-point arithmetic.
    combined: Path = []
    exact = _IDENTITY
    for step in path:
        if isinstance(step, _Affine):
            exact = exact.then(step)
        else:
            if exact != _IDENTITY:
                combined.append(exact)
                exact = _IDENTITY
            combined.append(step)
    if exact != _IDENTITY:
        combined.append(exact)
    return combined or [_IDENTITY]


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
