"""Interpret float readings as ratios of integers."""

from decimal import Decimal
from math import isqrt, lcm, ulp
from sys import float_info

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
