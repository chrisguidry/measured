"""Interpret float readings as ratios of integers."""

from decimal import Decimal
from math import isqrt, nextafter, ulp
from sys import float_info

_DECIMAL_SCALE = 10_000.0
_DECIMAL_DENOMINATOR = int(_DECIMAL_SCALE)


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


_Bounds = tuple[int, int, float, float]


def _decimal_bounds(places: int, steps: int) -> _Bounds:
    power = 10**places
    # A floating cube root can round down just below an integer.
    limit = int(power ** (1 / 3))
    if (limit + 1) ** 3 <= power:
        limit += 1
    assert limit**3 <= power < (limit + 1) ** 3
    limit = min(limit, isqrt(steps // 2))
    tolerance = 0.5 * limit / steps
    # A match has a preceding remainder of at least 1/limit - tolerance.
    # Form that bound as a single quotient of integers and step down
    # to keep the cutoff strictly smaller even if division rounds up.
    cutoff = nextafter((2 * steps - limit**2) / (2 * steps * limit), 0.0)
    return power, limit, cutoff, tolerance


class _DecimalGrid:
    """The two decimal precisions to try for a given float spacing."""

    __slots__ = (
        "scale",
        "dyadic_mask",
        "coarse",
        "fine",
        "short_scale",
        "fives",
        "shift",
        "half",
        "remainder_mask",
        "low",
        "high",
    )

    def __init__(self, bits: int) -> None:
        steps = 1 << bits
        self.scale = float(steps)
        self.dyadic_mask = (1 << (bits // 2 + 1)) - 1

        # At this precision a decimal interval is wider than one float
        # step. With one more decimal place it is narrower, so at least
        # one decimal will round to the reading.
        places = len(str(steps)) - 1
        self.coarse = _decimal_bounds(places, steps)
        self.fine = _decimal_bounds(places + 1, steps)
        self.short_scale = 10 ** ((places + 3) // 4)
        self.fives = 5**places
        self.shift = bits - places
        self.half = 1 << (self.shift - 1)
        self.remainder_mask = (1 << self.shift) - 1
        radius = self.fives // 2
        self.low = self.half - radius
        self.high = self.half + radius


# Below 2**-52, steps >= 2**105. A nonzero p/q with 2*q**2 <= steps
# lies at least 2**53 steps from zero, beyond any 53-bit significand.
# At 2**-52 itself the downward step is smaller and the dyadic test
# fails, so leave decimal rounding at that endpoint to the general path.
_DECIMAL_GRIDS = {1 / (1 << bits): _DecimalGrid(bits) for bits in range(1, 105)}


def _float_ratio(value: float) -> tuple[int, int]:
    if type(value) is not float:
        return _general_float_ratio(value)
    if value.is_integer():
        return int(value), 1
    if not 2.0**-52 < (magnitude := abs(value)) < 2.0**52:
        return _general_float_ratio(value)

    grid = _DECIMAL_GRIDS[ulp(value)]
    significand = int(value * grid.scale)
    # With spacing 2**-bits, a binary denominator 2**b qualifies when
    # 2*b < bits. Reducing significand / 2**bits cancels one factor of
    # two for each trailing zero.
    if (significand & grid.dyadic_mask) == 0:
        return value.as_integer_ratio()

    # value * 10**places = product / 2**shift. Adding half the
    # denominator rounds to the nearest integer. One float step changes
    # product by 5**places, so the remainder must be within half that
    # distance of the center for the decimal to round back to value.
    product = significand * grid.fives
    rounded = product + grid.half
    if grid.low <= (rounded & grid.remainder_mask) <= grid.high:
        digits = rounded >> grid.shift
        power, limit, cutoff, tolerance = grid.coarse
        # With k trailing zeros and 4k >= places, the decimal denominator
        # d <= 10**(places - k) and the cube bound gives q <= 10**k.
        # A different p/q lies at least 1/(d*q) away, more than a step.
        if digits % grid.short_scale == 0:
            return digits, power
    else:
        # One more decimal place always works. A tie between decimal
        # spellings selects the even one, as in the shortest float repr.
        rounded = 10 * product + grid.half
        digits = rounded >> grid.shift
        if (rounded & grid.remainder_mask) == 0:
            digits &= ~1
        power, limit, cutoff, tolerance = grid.fine

    previous = _previous_remainder(1.0, magnitude % 1.0, cutoff, tolerance)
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
        if digits % 10 or q**4 <= grid.scale:
            return p, q
    return _general_float_ratio(value)


def _general_float_ratio(value: float) -> tuple[int, int]:
    # A float annotation accepts ints, which lack is_integer() on Python 3.11.
    assert isinstance(value, float)
    # Decimal rendering loses precision at the subnormal boundary.
    if value.is_integer() or abs(value) < float_info.min:
        return value.as_integer_ratio()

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
    # The preceding remainder r′ satisfies q r′ + q′ r = 1. Since q′ ≤ q,
    # r′ ≥ 1/Q - r, strictly above either cutoff.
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
