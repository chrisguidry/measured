import functools
from collections import defaultdict, deque
from decimal import Decimal
from fractions import Fraction
from math import isfinite, ulp
from typing import Dict, List, NamedTuple, Tuple

from measured import (
    IdentityPrefix,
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
    _addend_count,
    _Affine,
    _conversion_ratio,
    _finite,
    _float_terms,
    _reading,
)
from measured.conversion_factors import (
    Factors,
    Product,
    copies,
    known_product,
    match_products,
    quotient,
    roots,
)
from measured.definitions import (
    Definer,
    grounded_definitions,
    reading_chain,
    simpler_definition,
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
    _grounded_definitions.cache_clear()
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
    # Read slots directly on the common path. Subclasses can override either
    # property, so their public readings must still drive the arithmetic.
    if type(quantity) is Quantity:
        magnitude, unit = quantity._magnitude, quantity._unit
    else:
        magnitude, unit = quantity.magnitude, quantity.unit
    if unit is not other_unit:
        path = _plan_conversion(unit, other_unit)
        magnitude = _convert_magnitude(magnitude, path)
    return Quantity(magnitude, other_unit)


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
    if type(left) is Quantity and type(right) is Quantity:
        a, b = left._magnitude, right._magnitude
        left_unit, right_unit = left._unit, right._unit
    else:
        a, b = left.magnitude, right.magnitude
        left_unit, right_unit = left.unit, right.unit
    # Fractions discard significant trailing zeros in Decimal readings.
    # Only floats need normalization when the units already agree.
    same_unit = left_unit is right_unit
    if same_unit:
        if type(a) is float:
            # Approximate prefixes need binary arithmetic even in the same unit.
            if (
                type(b) is float
                and left_unit.prefix is IdentityPrefix
                and isfinite(a)
                and isfinite(b)
            ):
                return Quantity(
                    _add_floats(a, -b if subtract else b, _addend_count), left_unit
                )
        elif (type(a) is int and type(b) is int) or (
            type(a) is Decimal and type(b) is Decimal
        ):
            return Quantity(a - b if subtract else a + b, left_unit)
        elif not isinstance(a, float) and not isinstance(b, float):
            return Quantity(_sub(a, b) if subtract else _add(a, b), left_unit)

    path = _plan_conversion(right_unit, left_unit)
    magnitude = _combine_magnitudes(a, b, path, same_unit, subtract=subtract)
    return Quantity(magnitude, left_unit)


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
    if type(left) is Quantity and type(right) is Quantity:
        a, b = left._magnitude, right._magnitude
        left_unit, right_unit = left._unit, right._unit
    else:
        a, b = left.magnitude, right.magnitude
        left_unit, right_unit = left.unit, right.unit
    if left_unit is right_unit and type(a) is type(b):
        return a, b
    reverse = left_unit._order < right_unit._order
    if reverse:
        left_unit, right_unit = right_unit, left_unit
        a, b = b, a

    plan = _plan_conversion(left_unit, right_unit)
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
    source = right if reverse else left
    converted = source.in_unit(right_unit).magnitude
    return (b, converted) if reverse else (converted, b)


@functools.lru_cache(maxsize=None)
def _plan_conversion(start: Unit, end: Unit) -> _Plan:
    if start.dimension is not end.dimension:
        raise ConversionNotFound(
            f"No conversion from {start} ({start.dimension}) to {end} ({end.dimension})"
        )

    path: Path = []
    if start.factors != end.factors:
        path = _product_path(start.factors, end.factors) or _factor_path(start, end)

    # Offsets are expressed in unprefixed units. Scale the source reading
    # before applying them, and the target reading afterwards.
    if start.prefix is not IdentityPrefix:
        path = [_ratio(*start.prefix._ratio()), *path]
    if end.prefix is not IdentityPrefix:
        path = [*path, _ratio(*end.prefix._ratio()).interval(-1)]
    return _Plan(_combine_ratios(path))


def _factor_path(start: Unit, end: Unit) -> Path:
    # A prefixed spelling can list factors in another order. Use the
    # unprefixed order when available, since an approximate scale can
    # overflow if applied before a compensating scale.
    if start.prefix is not IdentityPrefix:
        start = known_product(start.factors) or start
    if end.prefix is not IdentityPrefix:
        end = known_product(end.factors) or end

    # A conversion between two areas can still apply when both are
    # divided by the same unit, even if their lengths have no conversion.
    factors = quotient(start, end)
    positive = {f: p for f, p in factors.items() if p > 0}
    negative = {f: -p for f, p in factors.items() if p < 0}
    direct = _product_path(positive, negative)
    if direct:
        return [scale.interval() for scale in direct]

    # Moving the target across the equality gives each factor a signed
    # power, even when its dimension has no exponents (degrees per radian).
    # Approximate definitions can round differently in another order.
    # Retain the factor order of a quotient the caller has already built.
    existing = known_product(factors)
    if existing is not None:
        factors = existing.factors
    simpler = functools.partial(simpler_definition, known=_ratios)
    for define in (simpler, lambda unit: _grounded_definitions().get(unit)):
        # Factors express intervals. A whole reading keeps the zero point of
        # its scale until a definition turns it into a product.
        source, target = reading_chain(start, define), reading_chain(end, define)
        opening, closing = _follow(source), _follow(target[::-1])
        if any(isinstance(step, _Affine) and step.offset for step in opening + closing):
            path = _reduce(quotient(source[-1], target[-1]), define)
        else:
            path, opening, closing = _reduce(factors, define), [], []
        if path is not None:
            return [*opening, *path, *closing]
    raise ConversionNotFound(f"No conversion from {start} to {end}")


def _follow(chain: List[Unit]) -> Path:
    return [step for a, b in zip(chain, chain[1:]) for step in _search(a, b)]


@functools.lru_cache(maxsize=None)
def _grounded_definitions() -> Dict[Unit, Unit]:
    return grounded_definitions(_ratios)


def _reduce(factors: Factors, define: Definer) -> Path | None:
    path: Path = []
    pending = list(factors.items())
    powers: Dict[Unit, int] = defaultdict(int)
    while pending:
        factor, power = pending.pop()
        definition = define(factor)
        if definition is not None:
            path.extend(scale.interval(power) for scale in _search(factor, definition))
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
            steps = _search(source, target)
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
            return None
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
    matches: dict[Product, Path] = {}
    for source in candidates:
        for target in candidates:
            if source is target or source.dimension is not target.dimension:
                continue
            ratio = frozenset(quotient(source, target).items())
            if copies(powers, ratio) > 0 and (steps := _search(source, target)):
                matches[ratio] = steps
    products = match_products(powers, matches)
    if products is None:
        return None
    return [step.interval(count) for r, count in products for step in matches[r]]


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


def _product_path(left: Factors, right: Factors) -> Path:
    start, end = known_product(left), known_product(right)
    if start is not None and end is not None and (direct := _search(start, end)):
        return direct

    reduced = roots(left, right)
    if reduced is None:
        return []
    exponent, start, end = reduced
    # An unrelated scale may overflow at this power even when the
    # requested conversion is representable.
    return [ratio.interval(exponent) for ratio in _search(start, end)]


def _search(start: Unit, end: Unit) -> Path:
    if start not in _ratios or end not in _ratios:
        return []
    return _find_path(start, end)


@functools.lru_cache(maxsize=None)
def _find_path(start: Unit, end: Unit) -> Path:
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
