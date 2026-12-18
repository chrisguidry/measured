import pytest
from hypothesis import example, given
from hypothesis.strategies import integers

from measured.si import Hour, Minute, Second
from measured.us import Foot, Inch, Mile


@given(n=integers(-(10**6), 10**6))
def test_equivalent_durations_compare_equal(n: int) -> None:
    hours = n * Hour
    minutes = 60 * n * Minute
    seconds = 3600 * n * Second
    assert hours == minutes == seconds
    assert hours == seconds == hours


@given(hours=integers(-(10**6), 10**6), minutes=integers(-(10**6), 10**6))
@example(hours=1, minutes=60)
def test_duration_order_matches_minutes(hours: int, minutes: int) -> None:
    left = hours * Hour
    right = minutes * Minute
    assert (left < right) == (60 * hours < minutes)
    assert (left >= right) == (60 * hours >= minutes)
    assert (right > left) == (minutes > 60 * hours)
    assert (right <= left) == (minutes <= 60 * hours)


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Equal quantities hash differently in hours and minutes",
)
@given(n=integers(-(10**6), 10**6))
@example(n=1)
def test_equal_durations_hash_equally(n: int) -> None:
    hours = n * Hour
    minutes = 60 * n * Minute
    assert hours == minutes
    assert hash(hours) == hash(minutes)


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Converting 696960 inches to miles rounds up, but the reverse conversion is exact",
)
@given(n=integers(1, 10**6))
@example(n=11)
def test_equality_is_symmetric_between_inches_and_miles(n: int) -> None:
    inches = n * 5280 * 12 * Inch
    miles = n * Mile
    assert (inches == miles) == (miles == inches)


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="696960 inches and 11 miles both match 58080 feet but compare unequal",
)
@given(n=integers(1, 10**6))
@example(n=11)
def test_equality_is_transitive_from_inches_through_feet_to_miles(n: int) -> None:
    inches = n * 5280 * 12 * Inch
    feet = n * 5280 * Foot
    miles = n * Mile
    assert inches == feet == miles
    assert inches == miles


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="696960 inches compares greater than 11 miles, but 11 miles is not less",
)
@given(n=integers(1, 10**6))
@example(n=11)
def test_reversing_the_operands_reverses_the_order(n: int) -> None:
    inches = n * 5280 * 12 * Inch
    miles = n * Mile
    assert (inches > miles) == (miles < inches)
