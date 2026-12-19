from decimal import Decimal
from fractions import Fraction
from math import inf, isqrt, nextafter, ulp
from sys import float_info

from hypothesis import example, given
from hypothesis.strategies import floats, integers

from measured.arithmetic import _reading


def expected_reading(value: float) -> Fraction:
    binary = Fraction(value)
    if binary.denominator == 1 or abs(value) < float_info.min:
        return binary

    # Fractions within this denominator bound differ by at least two float
    # steps. If any rounds to the reading, it must be the nearest one.
    steps = ulp(value).as_integer_ratio()[1]
    nearest = binary.limit_denominator(isqrt(steps // 2))
    if nearest == binary:
        return binary

    decimal = Decimal(str(value))
    places = -int(decimal.as_tuple().exponent)
    if nearest.denominator**3 <= 10**places and float(nearest) == value:
        return nearest
    return Fraction(decimal)


@given(value=floats(allow_nan=False, allow_infinity=False))
@example(value=nextafter(float_info.min, 0.0))
@example(value=float_info.min)
@example(value=2**-51)
# The same binary denominator fits the spacing bound only at the smaller value.
@example(value=2**-13 + 2**-32)
@example(value=2**-12 + 2**-32)
@example(value=0.123456789)
# A step here is a quarter. The shortest spelling chooses the even tenth.
@example(value=2**50 + 0.25)
@example(value=-(2**50 + 0.75))
def test_float_readings_agree_with_a_bounded_fraction_search(value: float) -> None:
    assert _reading(value) == expected_reading(value)


@given(n=integers(-(10**6), 10**6), d=integers(1, 10**6))
@example(n=1, d=7)
@example(n=1, d=2**52)
@example(n=-1, d=2**52)
# On a 17-place grid, 0.0532008382343 ends in four zeros. The fraction
# still qualifies with those zeros removed because 14_793**3 < 10**13.
@example(n=787, d=14_793)
# This decimal is less than 2e-11 float steps from the rounding midpoint.
@example(n=500_013_485_317_577, d=10**15)
@example(n=366_823, d=196_772)
@example(n=-4855, d=215_443)
@example(n=-4855, d=215_444)
# A cutoff of 1/q stops one remainder too early at this denominator limit.
@example(n=229, d=2_154_434)
@example(n=5, d=46_415_888)
@example(n=5, d=46_415_889)
def test_fraction_and_its_neighbors_have_distinct_readings(n: int, d: int) -> None:
    value = n / d
    below = nextafter(value, -inf)
    above = nextafter(value, inf)

    assert _reading(below) == expected_reading(below)
    assert _reading(value) == expected_reading(value)
    assert _reading(above) == expected_reading(above)


def test_scientific_notation_preserves_an_exact_binary_reading() -> None:
    class Scientific(float):
        def __str__(self) -> str:
            return f"{self:.16e}"

    value = Scientific(2**-51)
    assert _reading(value) == Fraction(1, 2**51)
