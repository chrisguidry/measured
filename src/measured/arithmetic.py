"""Scalar arithmetic for quantity magnitudes and unit scales."""

from decimal import ROUND_HALF_EVEN, Decimal, localcontext
from fractions import Fraction
from functools import cache
from math import hypot, isfinite, isqrt, ulp
from sys import float_info
from typing import NamedTuple, Union

NUMERIC_CLASSES = (int, float, Decimal)
Numeric = Union[int, float, Decimal]


def _mixed_readings(left: Numeric, right: Numeric) -> bool:
    """Given a Decimal operand, does the other supply a float for exact arithmetic?"""
    return (
        (isinstance(left, float) or isinstance(right, float))
        and _finite(left)
        and _finite(right)
    )


def _reading_ratio(value: Numeric) -> tuple[int, int]:
    if isinstance(value, float):
        return _float_ratio(value)
    return value.as_integer_ratio()


def _decimal(value: Fraction) -> Decimal:
    return Decimal(value.numerator) / value.denominator


def _add(left: Numeric, right: Numeric) -> Numeric:
    if isinstance(left, Decimal) or isinstance(right, Decimal):
        return Decimal(left) + Decimal(right)
    return left + right


def _sub(left: Numeric, right: Numeric) -> Numeric:
    if isinstance(left, Decimal) or isinstance(right, Decimal):
        return Decimal(left) - Decimal(right)
    return left - right


def _mul(left: Numeric, right: Numeric) -> Numeric:
    if isinstance(left, Decimal) or isinstance(right, Decimal):
        if _mixed_readings(left, right):
            x, dx = _reading_ratio(left)
            y, dy = _reading_ratio(right)
            return _decimal(Fraction(x * y, dx * dy))
        return Decimal(left) * Decimal(right)
    return left * right


def _div(left: Numeric, right: Numeric) -> Numeric:
    if isinstance(left, Decimal) or isinstance(right, Decimal):
        if right and _mixed_readings(left, right):
            x, dx = _reading_ratio(left)
            y, dy = _reading_ratio(right)
            return _decimal(Fraction(x * dy, dx * y))
        return Decimal(left) / Decimal(right)
    try:
        return left / right
    except OverflowError:
        # Mixed division converts the integer to float before dividing.
        # Its ratio to the float can still fit, even in the subnormal range.
        return float(Fraction(left) / Fraction(right))


def _pow(base: Numeric, exponent: Numeric) -> Numeric:
    if isinstance(base, Decimal) or isinstance(exponent, Decimal):
        return Decimal(base) ** Decimal(exponent)
    if isinstance(base, int) and isinstance(exponent, int) and exponent < 0:
        # Avoid constructing an unbounded denominator once the reciprocal
        # is at most half the smallest subnormal float.
        bits = (base.bit_length() - 1) * -exponent
        if bits > float_info.mant_dig - float_info.min_exp:
            return -0.0 if base < 0 and exponent % 2 else 0.0
        return 1 / base**-exponent
    return base**exponent


def _root(value: Numeric, degree: int) -> Numeric:
    if degree == 1:
        return value

    if value < 0 and degree % 2 == 0:
        raise ValueError("A negative magnitude has no real even root")

    if isinstance(value, int) and degree == 2:
        side = isqrt(value)
        if side * side == value:
            return side

    if isinstance(value, Decimal) or (
        isinstance(value, int) and abs(value) > float_info.max
    ):
        # Extra digits in the exponent keep a rounded 1/3 from pushing
        # an exact cube root below a boundary under directed rounding.
        with localcontext() as context:
            context.rounding = ROUND_HALF_EVEN
            context.prec = max(context.prec, float_info.dig) + 20
            exponent = Decimal(1) / degree
            context.prec -= 10
            magnitude = Decimal(value)
            root = magnitude.copy_abs() ** exponent
        signed = root.copy_sign(magnitude)
        if isinstance(value, Decimal) or root > float_info.max:
            return +signed
        return float(signed)

    if value < 0:
        return -_root(-value, degree)
    return value ** (1 / degree)


def _finite(value: Numeric) -> bool:
    if isinstance(value, Decimal):
        return value.is_finite()
    return isinstance(value, int) or isfinite(value)


def _reading(value: Numeric) -> Fraction:
    if not isinstance(value, float):
        return Fraction(value)
    return Fraction(*_float_ratio(value))


# Only the number of places in a built-in float's fixed-point spelling
# is cached. No readings or user-defined spellings enter this cache.
@cache
def _decimal_bounds(places: int) -> tuple[int, int, int]:
    # Round the cube root up for the search and check the exact bound below.
    limit = 10 ** ((places + 2) // 3)
    return 10**places, limit, 2 * limit * limit


def _float_ratio(value: float) -> tuple[int, int]:
    # A float annotation accepts ints, which lack is_integer() on Python 3.11.
    assert isinstance(value, float)
    # Decimal rendering loses relative precision at the subnormal boundary.
    if value.is_integer() or abs(value) < float_info.min:
        return value.as_integer_ratio()

    # Only built-in floats guarantee this spelling. Subclasses can
    # customize str(), so let Decimal interpret their readings.
    text = str(value)
    if type(value) is float and isfinite(value) and "e" not in text:
        whole, _, tail = text.partition(".")
        places = len(tail)
        numerator = int(whole + tail)
        # For d = 10**places, d² × ulp(value) < 10**(len(whole) + 2*places) / 2**52.
        # Below one, d < sqrt(steps), so d × limit < steps without computing either.
        if len(whole) + 2 * places <= float_info.dig:
            return numerator, 10**places

        power, limit, threshold = _decimal_bounds(places)
        decimal = numerator, power
        numerator, denominator = value.as_integer_ratio()
        # For reduced n/d, d is a power of two and steps = 1/ulp(value)
        # is d × 2**(mant_dig - n.bit_length()). Thus 2d² ≤ steps iff
        # the bit lengths fit. The shortest decimal can omit binary digits.
        if numerator.bit_length() + denominator.bit_length() <= float_info.mant_dig:
            return numerator, denominator

        # The cube-root bound already implies 2 × limit² ≤ steps when
        # it fits the smaller denominator, so we rarely need the square root.
        if denominator < threshold:
            limit = min(limit, isqrt(ulp(value).as_integer_ratio()[1] // 2))
    else:
        reading = Decimal(text)
        decimal = reading.as_integer_ratio()
        places = -int(reading.as_tuple().exponent)
        steps = ulp(value).as_integer_ratio()[1]
        limit = isqrt(steps // 2)
        # A different fraction is at least 1/(decimal denominator × limit)
        # away. Skip the search when that exceeds one float step.
        if decimal[1] * limit < steps:
            return decimal
        numerator, denominator = value.as_integer_ratio()
        if denominator <= limit:
            return numerator, denominator
        limit = min(limit, 10 ** ((places + 2) // 3))

    # Fractions with denominators at most d differ by at least 1/d².
    # Require another factor of d in decimal precision to distinguish
    # recurring fractions from coincidental matches to long decimals.
    if not _may_round(numerator, denominator, limit):
        return decimal
    p, q = _last_convergent(numerator, denominator, limit)
    if p / q == value and q**3 <= 10**places:
        return p, q
    return decimal


def _may_round(n: int, d: int, limit: int) -> bool:
    # Euclid's remainders are the errors |nq - dp| of successive convergents,
    # even for negative n since Python uses floor division. If p/q rounds
    # to n/d, its error r ≤ dq/(2 steps) ≤ d/(4 limit) and r ≤ limit/2
    # since d ≤ steps. For the previous convergent, q r′ + q′ r = d, so
    # r′ ≥ d/q - r > d/(2 limit). The first remainder at or below that
    # cutoff must therefore be r if a match exists.
    cutoff = d // (2 * limit)
    while d > cutoff:
        n, d = d, n % d
    return d <= limit // 2


def _last_convergent(n: int, d: int, limit: int) -> tuple[int, int]:
    """Return the last convergent within the limit for reduced n/d with 1 ≤ limit < d."""
    # A p/q rounding to the float is within half a step, at most 1/(4q²),
    # so it must be a convergent by Legendre's theorem. Later convergents
    # are closer, but fractions within the limit are at least two steps apart.
    p0, q0, p, q = 0, 1, 1, 0
    while True:
        a, remainder = divmod(n, d)
        denominator = q0 + a * q
        if denominator > limit:
            return p, q
        p0, p = p, p0 + a * p
        q0, q = q, denominator
        n, d = d, remainder


class _Affine(NamedTuple):
    scale: Fraction = Fraction(1)
    offset: Fraction = Fraction(0)
    decimal: bool = False

    def interval(self, power: int = 1) -> "_Affine":
        # A rate or product measures steps along the scale. Only a reading
        # of the whole unit refers to its zero point.
        return _Affine(self.scale**power, decimal=self.decimal)

    def then(self, other: "_Affine") -> "_Affine":
        return _Affine(
            self.scale * other.scale,
            self.offset * other.scale + other.offset,
            self.decimal or other.decimal,
        )

    def apply(self, value: Numeric) -> Fraction:
        result = _reading(value)
        if self.scale.numerator != self.scale.denominator:
            result *= self.scale
        if self.offset:
            result += self.offset
        return result

    def apply_float(self, value: float) -> tuple[int, int]:
        return self.apply_ratio(_float_ratio(value))

    def apply_ratio(self, ratio: tuple[int, int]) -> tuple[int, int]:
        # Division rounds the final ratio directly, so we can skip
        # reducing each intermediate fraction to lowest terms.
        n, d = ratio
        n *= self.scale.numerator
        d *= self.scale.denominator
        if self.offset:
            p, q = self.offset.as_integer_ratio()
            return n * q + p * d, d * q
        return n, d

    def combine_ratios(
        self, left: tuple[int, int], right: tuple[int, int], subtract: bool = False
    ) -> float | Decimal:
        x, dx = left
        y, dy = right
        numerator = x * dy - y * dx if subtract else x * dy + y * dx
        return self.round_ratio(numerator, dx * dy)

    def round_ratio(self, numerator: int, denominator: int) -> float | Decimal:
        if not self.decimal:
            try:
                return numerator / denominator
            except OverflowError:
                pass
        # PyPy converts integers to decimal through strings. Reduction can
        # bring the operands below the interpreter's digit limit.
        return _decimal(Fraction(numerator, denominator))

    def convert(self, value: Numeric) -> Numeric:
        if not _finite(value):
            return _mul(value, self.scale.numerator)
        if type(value) is float:
            n, d = self.apply_ratio(_float_ratio(value))
            return self.round_ratio(n, d)
        return self.rounded(self.apply(value), value)

    def rounded(self, result: Fraction, *inputs: Numeric) -> Numeric:
        if self.decimal:
            return _decimal(result)
        integers = True
        for value in inputs:
            if isinstance(value, Decimal):
                return _decimal(result)
            integers = integers and isinstance(value, int)
        if integers and result.denominator == 1:
            return result.numerator
        try:
            return float(result)
        except OverflowError:
            return _decimal(result)


def _hypot(left: Numeric, right: Numeric) -> Numeric:
    if not left or not right:
        return abs(left or right)
    if not isinstance(left, Decimal) and not isinstance(right, Decimal):
        try:
            return hypot(left, right)
        except OverflowError:
            pass

    # Scale before squaring to keep the intermediate values in range.
    a, b = sorted(
        abs(Decimal(str(x)) if isinstance(x, float) else Decimal(x))
        for x in (left, right)
    )
    if b.is_infinite():
        return b
    return b * (1 + (a / b) ** 2).sqrt()


def _power_term(
    coefficient: Numeric, base: Numeric, power: int, uncertainty: Numeric
) -> Numeric:
    # For a reciprocal, x**-2 can underflow or overflow even when
    # the complete change dx / x**2 is representable.
    if all(map(_finite, (coefficient, base, uncertainty))):
        result = _reading(coefficient) * _reading(base) ** power * _reading(uncertainty)
        return _Affine().rounded(result, coefficient, base, uncertainty)
    return _mul(_mul(coefficient, _pow(base, power)), uncertainty)
