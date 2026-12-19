"""Interpret float readings as ratios of integers."""

from decimal import Decimal
from math import frexp, isqrt, nextafter, ulp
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


def _decimal_bounds(power: int, steps: int) -> _Bounds:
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
        "dyadic_mask",
        "coarse",
        "fine",
        "short_scale",
        "fives",
        "shift",
        "half",
        "remainder_mask",
        "radius",
    )

    def __init__(self, bits: int, powers: tuple[int, ...]) -> None:
        steps = 1 << bits
        self.dyadic_mask = (1 << (bits // 2 + 1)) - 1

        # At this precision a decimal interval is wider than one float
        # step. With one more decimal place it is narrower, so at least
        # one decimal will round to the reading.
        places = len(str(steps)) - 1
        self.coarse = _decimal_bounds(powers[places], steps)
        self.fine = _decimal_bounds(powers[places + 1], steps)
        self.short_scale = powers[(places + 3) // 4]
        self.fives = 5**places
        self.shift = bits - places
        self.half = 1 << (self.shift - 1)
        self.remainder_mask = (1 << self.shift) - 1
        self.radius = self.fives // 2


# Below 2**-52, steps >= 2**105. A nonzero p/q with 2*q**2 <= steps
# lies at least 2**53 steps from zero, beyond any 53-bit significand.
# At 2**-52 itself the downward step is smaller and the dyadic test
# fails, so leave decimal rounding at that endpoint to the general path.
def _decimal_grids() -> tuple[_DecimalGrid, ...]:
    max_bits = 104
    # Adjacent grids share powers up to the first one above 2**max_bits.
    max_places = len(str(1 << max_bits))
    powers = tuple(10**n for n in range(max_places + 1))
    return tuple(_DecimalGrid(bits, powers) for bits in range(1, max_bits + 1))


_DECIMAL_GRIDS = _decimal_grids()


def _float_ratio(value: float) -> tuple[int, int]:
    """Interpret a finite reading as a possibly unreduced ratio.

    Use the shortest decimal unless a simple fraction p/q rounds to the
    reading. Require 2q² × ulp(value) ≤ 1 to keep eligible fractions at
    least two steps apart. For a decimal with k places, require q³ ≤ 10**k
    to avoid coincidental matches. An exact binary ratio needs only the
    spacing test. Integers and subnormals always retain their exact values.
    """
    # For 1/7 the decimal fallback is 0.14285714285714285. We recover
    # 1/7 because it rounds to that float and passes measured's own q³
    # rule (7³ ≤ 10**17). For the next float, 0.14285714285714288, the
    # round trip fails and we keep the decimal.
    if type(value) is not float:
        return _general_float_ratio(value)
    if value.is_integer():
        return int(value), 1
    if not 2.0**-52 < (magnitude := abs(value)) < 2.0**52:
        return _general_float_ratio(value)

    # frexp gives value = fraction * 2**exponent, with 53 significant
    # bits in the fraction. Each float step is 2**(exponent - 53),
    # so bits = 53 - exponent and the first grid has bits = 1.
    fraction, exponent = frexp(value)
    grid = _DECIMAL_GRIDS[52 - exponent]
    significand = int(fraction * 2.0**53)
    # With spacing 2**-bits, a binary denominator 2**b qualifies when
    # 2*b < bits. Reducing significand / 2**bits cancels one factor of
    # two for each trailing zero.
    if (significand & grid.dyadic_mask) == 0:
        return value.as_integer_ratio()

    # For k decimal places, 10**k = 2**k * 5**k. Cancel 2**k against
    # 2**bits to get value * 10**k = product / 2**shift. For background
    # on rounding intervals and powers of five, see Ulf Adams, Ryū §2.2
    # https://doi.org/10.1145/3192366.3192369
    product = significand * grid.fives
    # The product must lie within half a float step of a multiple of
    # 2**shift. A step spans 5**k integers, an odd width. Adding radius
    # moves [-radius, radius] to [0, 5**k). The mask gives the remainder
    # to test and the right shift gives the quotient (the decimal digits).
    rounded = product + grid.radius
    if (rounded & grid.remainder_mask) < grid.fives:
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
        if digits % 10 or q**4 <= 1 << (53 - exponent):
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
    #
    # Consecutive convergents p′/q′ and p/q have determinant pq′ - p′q = ±1.
    # See Paul Loya, Real Analysis I, Cor. 7.6
    # https://people.math.binghamton.edu/dikran/478/Ch7.pdf#page=18
    #
    # Let x be the reading and Q the denominator limit. Divide remainders
    # by the initial denominator. A matching convergent p/q with q ≤ Q
    # then has remainder r = |qx - p| ≤ q × step/2 ≤ 1/(4q).
    # The nonzero errors have opposite signs, so q r′ + q′ r = 1.
    # Since q′ ≤ q, the preceding remainder r′ ≥ 1/Q - r exceeds either
    # cutoff. By the time we stop, the remainder must be ≤ r ≤ Q × step/2.
    while current > cutoff:
        previous, current = current, previous % current
    return previous if current <= tolerance else None


def _last_convergent(n: int, d: int, limit: int) -> tuple[int, int]:
    """Return the last convergent within the limit for reduced n/d with 1 ≤ limit < d."""
    # By Legendre's criterion, a reduced p/q with |n/d - p/q| < 1/(2q²)
    # is a convergent. See the converse of Thm. 7.21 in Loya, Real Analysis I
    # https://people.math.binghamton.edu/dikran/478/Ch7.pdf#page=44
    #
    # A match lies within half a step, at most 1/(4q²). Later convergents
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
