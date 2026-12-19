from benchmarks.planning import speed_pairs
from measured.systems import si, us


def test_each_speed_converts_to_every_other_speed_once() -> None:
    pairs = speed_pairs()
    speeds = {value.unit for value, _ in pairs}

    assert len(speeds) == 40
    assert len(pairs) == 1560
    assert {value.magnitude for value, _ in pairs} == {42}
    assert {(value.unit, target) for value, target in pairs} == {
        (a, b) for a in speeds for b in speeds if a is not b
    }
    assert pairs[0][0].unit is si.Meter / si.Second
    assert pairs[-1][0].unit is us.SurveyFoot / si.Day
