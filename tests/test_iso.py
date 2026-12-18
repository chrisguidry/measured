import pytest

from measured import One, Unit
from measured.iso import BasicModule, MetricFoot, MetricInch
from measured.si import Meter, Mole


@pytest.mark.parametrize("factor", [One, Mole])
def test_modular_lengths(factor: Unit) -> None:
    assert 4 * MetricInch * factor == 1 * BasicModule * factor
    assert 3 * BasicModule * factor == 1 * MetricFoot * factor
    assert 40 * MetricInch * factor == 1 * Meter * factor
    assert 10 * MetricFoot * factor == 3 * Meter * factor


def test_modular_length_symbols() -> None:
    assert Unit.parse("metric-inch") is MetricInch
    assert Unit.parse("metric-foot") is MetricFoot
