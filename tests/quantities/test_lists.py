from hypothesis import example, given
from hypothesis.strategies import integers, lists, tuples

from measured.si import Kilo, Meter, Second

tenths = integers(-1_000_000, 1_000_000)


@given(decimeters=lists(tenths))
@example(decimeters=[2, -1, 0, 2])
def test_construct_distances(decimeters: list[int]) -> None:
    meters = [n / 10 for n in decimeters]

    distances = [value * Meter for value in meters]

    assert [d.magnitude for d in distances] == meters
    assert [d.unit for d in distances] == [Meter] * len(meters)


@given(decimeters=lists(tenths))
@example(decimeters=[1, -3, 10_000])
def test_convert_distances_to_kilometers(decimeters: list[int]) -> None:
    distances = [n / 10 * Meter for n in decimeters]

    kilometers = [d.in_unit(Kilo * Meter) for d in distances]

    assert [d.magnitude for d in kilometers] == [n / 10_000 for n in decimeters]
    assert [d.unit for d in kilometers] == [Kilo * Meter] * len(decimeters)


@given(pairs=lists(tuples(tenths, tenths)))
@example(pairs=[(1, 2), (-3, 3), (4, -5)])
def test_add_distances_pairwise(pairs: list[tuple[int, int]]) -> None:
    left = [a / 10 * Meter for a, _ in pairs]
    right = [b / 10 * Meter for _, b in pairs]

    totals = [a + b for a, b in zip(left, right, strict=True)]

    assert [d.magnitude for d in totals] == [(a + b) / 10 for a, b in pairs]
    assert [d.unit for d in totals] == [Meter] * len(pairs)


@given(trips=lists(tuples(tenths, integers(1, 1000))))
@example(trips=[(1, 3), (-5, 2), (0, 1)])
def test_divide_distances_by_durations(trips: list[tuple[int, int]]) -> None:
    distances = [m / 10 * Meter for m, _ in trips]
    durations = [s / 10 * Second for _, s in trips]

    speeds = [d / t for d, t in zip(distances, durations, strict=True)]

    assert [v.magnitude for v in speeds] == [(m / 10) / (s / 10) for m, s in trips]
    assert [v.unit for v in speeds] == [Meter / Second] * len(trips)


@given(decimeters=lists(tenths))
@example(decimeters=[])
@example(decimeters=[1, 2, -3])
def test_sum_distances(decimeters: list[int]) -> None:
    distances = [n / 10 * Meter for n in decimeters]

    total = sum(distances, 0 * Meter)

    assert total.magnitude == sum(decimeters) / 10
    assert total.unit is Meter
