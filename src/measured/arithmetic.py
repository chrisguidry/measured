"""Scalar arithmetic for quantity magnitudes and unit scales."""

from decimal import ROUND_HALF_EVEN, Decimal, localcontext
from fractions import Fraction
from math import hypot, isfinite, isqrt, lcm, ulp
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


_Bounds = tuple[int, int, float, float]


def _decimal_bounds(places: int, bits: int) -> _Bounds:
    power = 10**places
    # A floating cube root can round down just below an integer.
    limit = int(power ** (1 / 3))
    if (limit + 1) ** 3 <= power:
        limit += 1
    assert limit**3 <= power < (limit + 1) ** 3
    limit = min(limit, isqrt((1 << bits) // 2))
    return power, limit, 0.5 / limit, 0.5 * limit / (1 << bits)


def _decimal_grid(
    bits: int,
) -> tuple[float, int, _Bounds, _Bounds, int, int, int, int, int, int]:
    # At this spacing, one step is 2**-bits. Choose the last decimal
    # place where one step is still narrower than a decimal interval.
    places = len(str(1 << bits)) - 1
    fives = 5**places
    shift = bits - places
    half = 1 << (shift - 1)
    radius = fives // 2
    return (
        float(1 << bits),
        (1 << (bits // 2 + 1)) - 1,
        _decimal_bounds(places, bits),
        _decimal_bounds(places + 1, bits),
        fives,
        shift,
        half,
        (1 << shift) - 1,
        half - radius,
        half + radius,
    )


_DECIMAL_GRIDS = {1 / (1 << bits): _decimal_grid(bits) for bits in range(1, 67)}


def _float_ratio(value: float) -> tuple[int, int]:
    if type(value) is not float or not 1e-4 <= (magnitude := abs(value)) < 2.0**52:
        # Decimal rendering loses precision at the subnormal boundary.
        assert isinstance(value, float)
        if value.is_integer() or abs(value) < float_info.min:
            return value.as_integer_ratio()
        return _general_float_ratio(value)

    # The same bound as in _add_floats covers halves through eighths.
    scaled = float(value * _FRACTION_SCALE)
    if (
        scaled.is_integer()
        and magnitude < 2.0**14
        and scaled / _FRACTION_SCALE == value
    ):
        return int(scaled), _FRACTION_DENOMINATOR

    grid = _DECIMAL_GRIDS[ulp(value)]
    scale, dyadic_mask, coarse, fine, fives, shift, half, mask, low, high = grid
    significand = int(value * scale)
    # With spacing 2**-bits, a binary denominator 2**b qualifies when
    # 2*b < bits. Reducing significand / 2**bits cancels one factor of
    # two for each trailing zero.
    if (significand & dyadic_mask) == 0:
        return value.as_integer_ratio()

    # value * 10**places = product / 2**shift. After adding half
    # the denominator, the low bits must be within fives/2 of the
    # center for the nearest decimal to round back to this float.
    product = significand * fives
    rounded = product + half
    if low <= (rounded & mask) <= high:
        digits = rounded >> shift
        power, limit, cutoff, tolerance = coarse
        # With at most 19 decimal places, five trailing zeros leave at
        # most 14. The cube bound requires q < 10**5. The denominator
        # d < 1/(10**5 * step) puts any other p/q more than a step
        # away, since the gap is at least 1/(d*q).
        if digits % 100_000 == 0:
            return digits, power
    else:
        # One more decimal place always works. A tie between decimal
        # spellings selects the even one, as in the shortest float repr.
        rounded = 10 * product + half
        digits = rounded >> shift
        if (rounded & mask) == 0:
            digits &= ~1
        power, limit, cutoff, tolerance = fine

    previous = _previous_remainder(magnitude, 1.0, cutoff, tolerance)
    if previous is None:
        return digits, power

    # q * previous + q' * remainder = 1. Verify the reciprocal since
    # it can round to a neighbor.
    q = round(1.0 / previous)
    p = round(value * q)
    if q <= limit and p / q == value:
        # A different decimal with denominator d is at least 1/(d*q)
        # away. If 1/step >= q**4, then d >= q**3 even after trimming
        # trailing zeros. Otherwise verify against the shortest spelling.
        if digits % 10 or q**4 <= scale:
            return p, q
    return _general_float_ratio(value)


def _general_float_ratio(value: float) -> tuple[int, int]:
    # Subclasses can customize str(), so let Decimal interpret their readings.
    reading = Decimal(str(value))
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

    # Use the integer ratio to avoid invoking subclass arithmetic.
    # Scaling the remainders by d gives d × limit × step/2 ≤ limit/2.
    cutoff = denominator // (2 * limit)
    if _previous_remainder(numerator, denominator, cutoff, limit // 2) is None:
        return decimal

    # Fractions with denominators at most d differ by at least 1/d².
    # Require another factor of d in decimal precision to distinguish
    # recurring fractions from coincidental matches to long decimals.
    p, q = _last_convergent(numerator, denominator, limit)
    if p / q == value and q**3 <= 10**places:
        return p, q
    return decimal


def _previous_remainder(
    previous: float, current: float, cutoff: float, tolerance: float
) -> float | None:
    # Positive float remainders are exact. Both operands are multiples
    # of the smaller operand's spacing, and the remainder is smaller still.
    # In units of the initial denominator, a matching convergent p/q
    # with q ≤ Q has remainder r = |qx - p| ≤ q × step/2 ≤ 1/(4q).
    # The preceding remainder r′ satisfies
    # q r′ + q′ r = 1, so r′ ≥ 3/(4q), safely above the cutoff 1/(2Q).
    # By the time we stop, the remainder must be ≤ r ≤ Q × step/2.
    while current > cutoff:
        previous, current = current, previous % current
    return previous if current <= tolerance else None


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


_IDENTITY = _Affine()
_DECIMAL_SCALE = 10_000.0
_DECIMAL_DENOMINATOR = int(_DECIMAL_SCALE)
_FRACTION_DENOMINATOR = lcm(*range(1, 9))
_FRACTION_SCALE = float(_FRACTION_DENOMINATOR)


def _scaled_decimal(value: float) -> float | None:
    """Return the integer count of ten-thousandths for a finite built-in float."""
    scaled = float(value * _DECIMAL_SCALE)
    # Below 2**26 a step is at most 2**-27. If m/10,000 rounds to this
    # value, its shortest decimal needs at most four places. A distinct
    # fraction p/q with 2q² ≤ 1/step differs by at least 1/(10,000q),
    # more than a step. Multiplication alone can round a neighbor to m.
    if scaled.is_integer() and abs(value) < 2**26 and scaled / _DECIMAL_SCALE == value:
        return scaled
    return None


def _float_terms(
    source: float, target: float, p: int, offset: int, q: int
) -> tuple[int, int, int]:
    """Express both readings as integer counts in the target unit."""
    x = _scaled_decimal(source)
    if x is not None and (y := _scaled_decimal(target)) is not None:
        return (
            int(x) * p + _DECIMAL_DENOMINATOR * offset,
            int(y) * q,
            _DECIMAL_DENOMINATOR * q,
        )
    n, d = _float_ratio(source)
    m, f = _float_ratio(target)
    return (n * p + d * offset) * f, m * q * d, d * f * q


def _conversion_ratio(value: Numeric) -> tuple[int, int]:
    if type(value) is float:
        if (scaled := _scaled_decimal(value)) is not None:
            return int(scaled), _DECIMAL_DENOMINATOR
        return _float_ratio(value)
    if type(value) is int or type(value) is Decimal:
        return value.as_integer_ratio()
    return _reading(value).as_integer_ratio()


def _add_floats(a: float, b: float) -> float | Decimal:
    """Add finite built-in floats in the same unit."""
    x = _scaled_decimal(a)
    if x is not None and (y := _scaled_decimal(b)) is not None:
        # The sum fits in 53 bits. Exact cancellation yields positive zero.
        return (x + y) / _DECIMAL_SCALE or 0.0

    total = a + b
    # Every float is a multiple of the smallest subnormal, so only
    # opposites can sum to zero. Their inferred readings cancel too.
    if total == 0.0:
        return 0.0

    # D = 840 covers halves through eighths. Below 2**14 a step is
    # smaller than 1/D⁴. A different decimal rounding to the same float
    # needs a denominator larger than D³, so the fraction qualifies.
    # An integral product hints at a match. Check both by division.
    scale = _FRACTION_SCALE
    left_count, right_count = float(a * scale), float(b * scale)
    if (
        (left_count.is_integer() or right_count.is_integer())
        and abs(a) < 2**14
        and abs(b) < 2**14
    ):
        m, n = round(left_count), round(right_count)
        if m / scale == a and n / scale == b:
            return (m + n) / scale or 0.0

    step = ulp(total)
    left, right = ulp(a), ulp(b)
    # Crossing into a larger spacing requires equal signs. Subtracting
    # the larger operand is then exact by Sterbenz's lemma, so checking
    # both differences proves that the binary sum needed no rounding.
    # Exclude powers of two, whose smaller neighbor is closer. The two
    # half-step errors then fit inside the result's rounding interval,
    # including a possible tie only when it rounds to the even result.
    if (
        left < step
        and right < step
        and total - a == b
        and total - b == a
        and abs(total) > 2**52 * step
        and (left != right or total + step / 2 == total)
    ):
        return total
    return _IDENTITY.combine_ratios(_float_ratio(a), _float_ratio(b))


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
