"""Scalar arithmetic for quantity magnitudes and unit scales."""

from decimal import ROUND_HALF_EVEN, Decimal, getcontext, localcontext
from fractions import Fraction
from math import gcd, hypot, isfinite, isqrt, lcm, ulp
from sys import float_info
from typing import Callable, NamedTuple, Union

from .float_readings import (
    _DECIMAL_DENOMINATOR,
    _DECIMAL_SCALE,
    _float_ratio,
    _scaled_decimal,
)

NUMERIC_CLASSES = (int, float, Decimal)
Numeric = Union[int, float, Decimal]


def _coefficient(value: Decimal) -> tuple[int, int]:
    # Expanding 1e-500000 into a ratio would allocate a 500001-digit integer.
    sign, digits, exponent = value.as_tuple()
    return int(Decimal((sign, digits, 0))), int(exponent)


def _mixed_decimal(left: Numeric, right: Numeric, divide: bool) -> Decimal:
    # Use the float exponent range as a cutoff for expanding powers of ten.
    # Subclasses can supply their own ratios, so keep calling their methods.
    exponent = 0
    if (
        isinstance(left, Decimal)
        and isinstance(right, float)
        and left.is_finite()
        and isfinite(right)
    ):
        if (
            type(left) is Decimal
            and abs(left.adjusted()) > float_info.max_10_exp
            and type(right) is float
        ):
            left, exponent = _coefficient(left)
        x, dx = left.as_integer_ratio()
        y, dy = _float_ratio(right)
    elif (
        isinstance(left, float)
        and isinstance(right, Decimal)
        and isfinite(left)
        and right.is_finite()
    ):
        x, dx = _float_ratio(left)
        if (
            type(right) is Decimal
            and abs(right.adjusted()) > float_info.max_10_exp
            and type(left) is float
        ):
            right, exponent = _coefficient(right)
            if divide:
                exponent = -exponent
        y, dy = right.as_integer_ratio()
    elif divide:
        return Decimal(left) / Decimal(right)
    else:
        return Decimal(left) * Decimal(right)
    if divide:
        return _decimal_ratio(x * dy, dx * y, exponent)
    return _decimal_ratio(x * y, dx * dy, exponent)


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


def _decimal_ratio(numerator: int, denominator: int, exponent: int) -> Decimal:
    if type(numerator) is not int or type(denominator) is not int or not denominator:
        # Let Fraction validate subclass ratios. A nonzero float subclass
        # can render as zero and leave us with a zero denominator.
        return _decimal(Fraction(numerator, denominator))

    if exponent < 0:
        # A float can contribute at most 1074 bits. A smaller numerator
        # can cancel at most one factor of two or five per bit.
        places = min(
            -exponent, numerator.bit_length(), float_info.mant_dig - float_info.min_exp
        )
        denominator *= 10**places
        exponent += places
    elif exponent > 0:
        # Three bits fit in one digit. Retain a precision's worth of
        # integer digits so exact quotients still signal Rounded.
        places = min(exponent, getcontext().prec + denominator.bit_length() // 3 + 1)
        numerator *= 10**places
        exponent -= places

    # PyPy converts integers through strings. Reducing first can bring
    # the operands below its digit limit.
    divisor = gcd(numerator, denominator)
    if denominator < 0:
        # A positive denominator keeps an exact zero positive.
        divisor = -divisor
    n, d = numerator // divisor, denominator // divisor
    if not exponent or not n:
        return Decimal(n) / d

    # Construct the scaled operand exactly. Only the division rounds.
    if exponent < 0:
        # Cancel trailing zeros in the numerator to match the preferred
        # exponent of integer division without expanding the denominator.
        while exponent < 0 and n % 10 == 0:
            n //= 10
            exponent += 1
        sign, digits, _ = Decimal(n).as_tuple()
        return Decimal((sign, digits, exponent)) / d
    sign, digits, _ = Decimal(d).as_tuple()
    return Decimal(n) / Decimal((sign, digits, -exponent))


def _mul(left: Numeric, right: Numeric) -> Numeric:
    if isinstance(left, Decimal) or isinstance(right, Decimal):
        # Exact types keep both operations from invoking subclass overrides.
        if type(left) is Decimal and (type(right) is Decimal or type(right) is int):
            return left * right
        if type(left) is int and type(right) is Decimal:
            # PyPy's reflected multiplication reverses the operands in the
            # InvalidOperation message for zero times infinity.
            return Decimal(left) * right
        return _mixed_decimal(left, right, False)
    return left * right


def _div(left: Numeric, right: Numeric) -> Numeric:
    if isinstance(left, Decimal) or isinstance(right, Decimal):
        if type(left) is Decimal and (type(right) is Decimal or type(right) is int):
            return left / right
        if type(left) is int and type(right) is Decimal:
            return Decimal(left) / right
        if right:
            return _mixed_decimal(left, right, True)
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


_FRACTION_SCALE = float(lcm(*range(1, 9)))


def _addend_count(value: float) -> int | float | None:
    # A miss here can require finding two ratios, so try the nearest count
    # even when multiplication falls short (0.0003 * 10_000). As in
    # _scaled_decimal, the bound and exact round trip protect nearby floats.
    if abs(value) < 2**26:
        scaled = float(value * _DECIMAL_SCALE)
        count = scaled if scaled.is_integer() else round(scaled)
        if count / _DECIMAL_SCALE == value:
            return count
    return None


def _add_floats(
    a: float,
    b: float,
    count: Callable[[float], int | float | None] = _scaled_decimal,
) -> float | Decimal:
    """Add finite built-in floats in the same unit."""
    # Scalar addition can try the nearest count. In a column of recurring
    # fractions that would pay for round() on every row without a match.
    x = count(a)
    if x is not None and (y := count(b)) is not None:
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
