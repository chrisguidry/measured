import functools
import operator
from collections import defaultdict, deque
from decimal import Decimal
from fractions import Fraction
from functools import reduce
from math import gcd, isfinite, isqrt, ulp
from sys import float_info
from typing import Dict, Iterable, List, NamedTuple, Tuple, TypeVar

from measured import (
    Dimension,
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


Exponent = int
Path = List[Tuple[Ratio, Offset]]
RoughPlan = List[Tuple[Unit, Unit, Exponent]]
Factors = Dict[Dimension, List[Tuple[Unit, Exponent]]]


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
    start_factors = _splat(start)
    end_factors = _splat(end)

    inlined: Path = [(ratio, 0) for ratio in _replace_factors(start_factors)]
    inlined.extend((ratio**-1, 0) for ratio in _replace_factors(end_factors))

    # Dimensionless factors can still carry a ratio, as in degrees per
    # radian. Move denominator terms across the equality before pairing.
    numerators = []
    denominators = []
    for factors, side in ((start_factors, 1), (end_factors, -1)):
        for unit, sign in factors.pop(Number, []):
            if sign == side:
                numerators.append(unit)
            else:
                denominators.append(unit)
    if len(numerators) != len(denominators):
        raise ConversionNotFound(
            f"Unmatched dimensionless factors in {start} and {end}"
        )
    plan = [(a, b, 1) for a, b in zip(numerators, denominators)]

    # In feet per span, feet may convert to inches but not to spans.
    # Pair convertible units across sides before cancelling within a side.
    for dimension in list(start_factors):
        for source, sign in start_factors[dimension].copy():
            for target, target_sign in end_factors.get(dimension, []):
                if sign == target_sign and _find_path(source, target):
                    plan.append((source, target, sign))
                    _clean_remove(start_factors, dimension, (source, sign))
                    _clean_remove(end_factors, dimension, (target, sign))
                    break

    plan += _cancel_factors(end_factors)
    plan += _cancel_factors(start_factors, invert=True)
    plan += _match_factors(start_factors, end_factors)
    plan += [
        (end, start, exponent)
        for start, end, exponent in _match_factors(end_factors, start_factors)
    ]

    if start_factors or end_factors:
        raise ConversionNotFound(f"No conversion from {start} to {end}")

    # Only whole scale readings have a zero point. Factors in a rate or
    # product express intervals, so only the size of each step matters.
    for start, end, exponent in plan:
        path = _find_path(start, end)
        if not path:
            raise ConversionNotFound(f"No conversion from {start} to {end}")
        inlined.extend((scale**exponent, 0) for scale, _ in path)
    return inlined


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


def _replace_factors(factors: Factors) -> List[Ratio]:
    def largest_factor(unit: Unit) -> int:
        return max(sum(map(abs, factor.dimension.exponents)) for factor in unit.factors)

    plan: List[Ratio] = []
    pending = [pair for units in factors.values() for pair in units]
    while pending:
        unit, sign = pending.pop()
        size = sum(map(abs, unit.dimension.exponents))
        if size <= 1:
            continue

        # A quart leads to cubic inches through a gallon. Follow named
        # units, but only expand into strictly simpler factors so that
        # circular definitions cannot keep adding work.
        queue = deque([unit])
        visited = {unit}
        while queue:
            candidate = queue.popleft()
            if largest_factor(candidate) < size:
                _clean_remove(factors, unit.dimension**sign, (unit, sign))
                plan.extend(scale**sign for scale, _ in _find_path(unit, candidate))
                for dimension, units in _splat(candidate**sign).items():
                    factors.setdefault(dimension, []).extend(units)
                    pending.extend(units)
                break
            # Prefer a definition in fundamental units over another
            # derived unit that would require a second expansion.
            for neighbor in sorted(_ratios[candidate], key=largest_factor):
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)
    return plan


def _match_factors(
    start_factors: Factors,
    end_factors: Factors,
) -> RoughPlan:
    plan: RoughPlan = []

    dimensions_to_match = _by_complex_first(
        dimension for dimension, factors in end_factors.items() for _ in factors
    )

    for end_dimension in dimensions_to_match:
        # go see if you can make a complete factor of end_dimension out of the
        # dimensions available in start_factors
        dimension_factors: List[Dimension] = []
        dimensions_to_check = _by_complex_first(
            dimension for dimension, factors in start_factors.items() for _ in factors
        )

        remaining = end_dimension
        while dimensions_to_check:
            start_dimension = dimensions_to_check.pop(0)
            if start_dimension.is_factor(remaining):
                dimension_factors.append(start_dimension)
                remaining /= start_dimension

            if remaining is Number:
                break

        if not dimension_factors:
            continue

        discovered_dimension = reduce(operator.mul, dimension_factors)
        if discovered_dimension is not end_dimension:
            continue

        end_factor, exponent = _clean_pop(end_factors, end_dimension)
        combined_start_factor: Unit = reduce(
            operator.mul,
            [
                unit ** (sign * exponent)
                for unit, sign in (
                    _clean_pop(start_factors, d) for d in dimension_factors
                )
            ],
        )

        plan.append((combined_start_factor, end_factor, exponent))

    return plan


def _cancel_factors(factors: Factors, invert: bool = False) -> RoughPlan:
    plan: RoughPlan = []

    for dimension in list(factors):
        inverse = dimension**-1
        while dimension in factors and inverse in factors:
            end_factor, exponent = _clean_pop(factors, dimension)
            start_factor, _ = _clean_pop(factors, inverse)
            plan.append((start_factor, end_factor, -exponent if invert else exponent))

    return plan


def _splat(unit: Unit) -> Factors:
    splatted: Factors = defaultdict(list)
    for factor, exponent in unit.factors.items():
        if factor is One:
            continue
        # The dimension alone loses the sign for dimensionless units like radians.
        sign = -1 if exponent < 0 else 1
        splatted[factor.dimension**sign].extend([(factor, sign)] * abs(exponent))

    return dict(splatted)


def _by_complex_first(dimensions: Iterable[Dimension]) -> List[Dimension]:
    return sorted(
        dimensions, key=lambda d: sum(abs(e) for e in d.exponents), reverse=True
    )


K = TypeVar("K")
V = TypeVar("V")


def _clean_pop(dictionary: Dict[K, List[V]], key: K) -> V:
    value = dictionary[key].pop(0)
    if not dictionary[key]:
        dictionary.pop(key)
    return value


def _clean_remove(dictionary: Dict[K, List[V]], key: K, item: V) -> None:
    dictionary[key].remove(item)
    if not dictionary[key]:
        dictionary.pop(key)


@functools.lru_cache(maxsize=None)
def _find_path(start: Unit, end: Unit) -> Path:
    if start is end:
        return [(Fraction(1), 0)]

    exponent, start, end = _reduce_dimension(start, end)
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
                    # An unrelated scale may overflow at this power even
                    # when the requested conversion is representable.
                    if exponent == 1:
                        return steps
                    return [(ratio**exponent, 0) for ratio, _ in steps]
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
