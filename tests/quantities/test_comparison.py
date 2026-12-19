from math import inf, nextafter, ulp

from hypothesis import example, given
from hypothesis.strategies import integers

from measured import Length
from measured.si import (
    Celsius,
    Degree,
    Hour,
    Kelvin,
    Kilo,
    Meter,
    Minute,
    Radian,
    Second,
)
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


@given(n=integers(-(10**6), 10**6))
@example(n=1)
def test_equal_durations_hash_equally(n: int) -> None:
    hours = n * Hour
    minutes = 60 * n * Minute
    assert hours == minutes
    assert hash(hours) == hash(minutes)


@given(n=integers(1, 10**6))
@example(n=11)
def test_equality_is_symmetric_between_inches_and_miles(n: int) -> None:
    inches = n * 5280 * 12 * Inch
    miles = n * Mile
    assert (inches == miles) == (miles == inches)


@given(n=integers(1, 10**6))
@example(n=11)
def test_equality_is_transitive_from_inches_through_feet_to_miles(n: int) -> None:
    inches = n * 5280 * 12 * Inch
    feet = n * 5280 * Foot
    miles = n * Mile
    assert inches == feet == miles
    assert inches == miles


@given(n=integers(1, 10**6))
@example(n=11)
def test_reversing_the_operands_reverses_the_order(n: int) -> None:
    inches = n * 5280 * 12 * Inch
    miles = n * Mile
    assert (inches > miles) == (miles < inches)


def test_dictionary_keys_remain_valid_when_a_conversion_is_registered() -> None:
    stride = Length.unit("walking stride", "walking-stride")
    pace = Length.unit("walking pace", "walking-pace")
    readings = {1 * stride: "short", 2 * stride: "long"}

    stride.equals(2 * pace)

    assert readings[1 * stride] == readings[2 * pace] == "short"
    assert readings[2 * stride] == readings[4 * pace] == "long"


def test_comparison_and_addition_follow_a_redefined_conversion() -> None:
    step = Length.unit("adjustable step", "adjustable-step")
    step.equals(2 * Meter)
    distance = 1.25 * step
    reference = 2.5 * Meter

    assert distance == reference
    assert (reference + distance).magnitude == 5.0

    step.equals(3 * Meter)

    assert distance > reference
    assert reference < distance
    assert (reference + distance).magnitude == 6.25


def test_comparison_respects_a_float_subclass_reading() -> None:
    class Rounded(float):
        def __str__(self) -> str:
            return f"{self:.1f}"

    duration = Rounded(1.25) * Minute

    assert duration == 72 * Second
    assert duration < 73.0 * Second
    assert (73.0 * Second - duration).magnitude == 1.0


def test_infinite_durations_keep_their_order_across_units() -> None:
    assert -inf * Minute < 0.0 * Second < inf * Minute
    assert inf * Minute == inf * Second


def test_approximate_angle_conversions_preserve_order() -> None:
    assert 57.0 * Degree < 1.0 * Radian < 58.0 * Degree
    assert 58.0 * Degree > 1.0 * Radian > 57.0 * Degree


def test_cross_unit_comparison_distinguishes_adjacent_floats() -> None:
    # Multiplying the middle float by 1000 rounds just below 1001.
    km = Kilo * Meter
    distance = 1001.0 * Meter
    shorter = nextafter(1.001, -inf) * km
    longer = nextafter(1.001, inf) * km

    assert distance == 1.001 * km == distance
    assert shorter < distance < longer
    assert longer > distance > shorter


def test_order_survives_overflow_of_both_scaled_readings() -> None:
    feet = 1e308 * Foot
    meters = 1e308 * Meter

    assert feet < meters
    assert meters > feet
    assert feet != meters


def test_order_when_the_scale_exceeds_float_range() -> None:
    span = Length.unit("vast span", "vast-span")
    span.equals(10**400 * Meter)
    distance = 1e-300 * span

    assert 1e99 * Meter < distance < 1e101 * Meter


def test_equality_and_order_agree_across_a_non_integer_scale() -> None:
    customary = 1 * Foot
    metric = 0.3048 * Meter

    assert customary == metric
    assert metric == customary
    assert not metric < customary
    assert not customary < metric


@given(hours=integers(2**53, 10**100))
@example(hours=10**400)
def test_one_extra_minute_remains_distinct(hours: int) -> None:
    earlier = hours * Hour
    later = (60 * hours + 1) * Minute

    assert earlier < later
    assert later > earlier
    assert later != earlier


@given(feet=integers(-(10**6), 10**6))
@example(feet=7)
def test_rounding_does_not_depend_on_operand_order(feet: int) -> None:
    distance = feet * Foot
    converted = distance.in_unit(Meter)

    assert distance == converted
    assert converted == distance
    assert not converted < distance
    assert not distance < converted


def test_adjacent_celsius_readings_straddle_freezing_in_kelvin() -> None:
    colder = -ulp(0.0) * Celsius
    freezing = 273.15 * Kelvin
    warmer = ulp(0.0) * Celsius

    assert colder.in_unit(Kelvin) == freezing == warmer.in_unit(Kelvin)
    assert colder < freezing < warmer
    assert warmer > freezing > colder
    assert colder != freezing != warmer
    assert warmer != freezing != colder
