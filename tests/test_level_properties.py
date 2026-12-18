from math import exp, hypot, log, log10
from operator import add, sub
from typing import Callable

import pytest
from hypothesis import example, given
from hypothesis.strategies import floats, integers

from measured import Bel, Level, LogarithmicUnit, Neper, Quantity, Unit
from measured.acoustics import dBSPL, dBSWL
from measured.electronics import dBW
from measured.music import ConcertPitch
from measured.si import Hertz, Milli, Pascal, Watt


@pytest.mark.parametrize(
    "unit, reference, factor",
    [(Bel[1 * Watt], 1 * Watt, 1), (dBW, 1 * Watt, 10), (dBSPL, 20e-6 * Pascal, 20)],
)
@given(ratio=floats(1e-9, 1e9))
def test_level_round_trip(
    unit: LogarithmicUnit, reference: Quantity, factor: int, ratio: float
) -> None:
    quantity = ratio * reference
    level = quantity.level(unit)
    restored = level.quantify()

    assert level.unit is unit
    assert level.magnitude == pytest.approx(factor * log10(ratio), rel=1e-12)
    assert restored.unit == quantity.unit
    assert restored.magnitude == pytest.approx(quantity.magnitude, rel=1e-12, abs=0)


power_units = [
    pytest.param(dBW, id="dBW"),
    pytest.param(dBSWL, id="dBSWL"),
    pytest.param(Bel[1 * Watt], id="bel"),
    pytest.param(Neper[1 * Watt], id="neper"),
    pytest.param((Milli * Neper)[1 * Watt], id="millineper"),
]
watts = floats(0.01, 1000)


@pytest.mark.parametrize("unit", power_units)
@given(a=watts, b=watts)
@example(a=1.0, b=1.0)
def test_level_addition_sums_power(unit: LogarithmicUnit, a: float, b: float) -> None:
    total = ((a * Watt).level(unit) + (b * Watt).level(unit)).quantify()

    assert total.unit is Watt
    assert total.magnitude == pytest.approx(a + b, rel=1e-12)


@pytest.mark.parametrize("unit", power_units)
@given(a=watts, b=watts)
@example(a=1.0, b=2.0)
def test_level_subtraction_recovers_remaining_power(
    unit: LogarithmicUnit, a: float, b: float
) -> None:
    total = ((a + b) * Watt).level(unit)
    remaining = (total - (a * Watt).level(unit)).quantify()

    assert remaining.unit is Watt
    assert remaining.magnitude == pytest.approx(b, rel=1e-8)


@given(semitones=floats(-96, 96))
def test_an_octave_doubles_the_frequency(semitones: float) -> None:
    note = (semitones * ConcertPitch).quantify()
    octave = ((semitones + 12) * ConcertPitch).quantify()

    assert note.unit is Hertz
    assert note.magnitude == pytest.approx(440 * 2 ** (semitones / 12), rel=1e-12)
    assert octave.magnitude == pytest.approx(2 * note.magnitude, rel=1e-12)


# A neper measures the log of a field ratio, or half the log of a power ratio.
# NIST SP 811 §8.7 https://www.nist.gov/pml/special-publication-811/nist-guide-si-chapter-8
@pytest.mark.parametrize(
    "unit, factor", [(Pascal, 1), (Watt, 2)], ids=["pressure", "power"]
)
@given(ratio=floats(1e-9, 1e9))
@example(ratio=2.0)
def test_quantity_to_nepers(unit: Unit, factor: int, ratio: float) -> None:
    level = (ratio * unit).level(Neper[1 * unit])

    assert level.magnitude == pytest.approx(log(ratio) / factor, rel=1e-12)


@pytest.mark.parametrize(
    "unit, factor", [(Pascal, 1), (Watt, 2)], ids=["pressure", "power"]
)
@given(nepers=floats(-10, 10))
@example(nepers=1.0)
def test_nepers_to_quantity(unit: Unit, factor: int, nepers: float) -> None:
    quantity = (nepers * Neper[1 * unit]).quantify()

    assert quantity.magnitude == pytest.approx(exp(factor * nepers), rel=1e-12, abs=0)


# Scaling both pressures by the same factor must scale their combination
# by that factor regardless of the correlation between the sources.
@pytest.mark.parametrize("combine", [add, sub])
@given(shift=integers(-60, 60))
@example(shift=10)
def test_sound_pressure_arithmetic_preserves_a_common_level_shift(
    combine: Callable[[Level, Level], Level], shift: int
) -> None:
    original = combine(60 * dBSPL, 50 * dBSPL)
    shifted = combine((60 + shift) * dBSPL, (50 + shift) * dBSPL)

    assert shifted.magnitude == pytest.approx(original.magnitude + shift)


@pytest.mark.parametrize(
    "unit", [dBSPL, Bel[1 * Pascal], Neper[1 * Pascal]], ids=["dBSPL", "bel", "neper"]
)
@given(a=floats(0.1, 10), b=floats(0.1, 10))
@example(a=3.0, b=4.0)
def test_pressure_levels_combine_squared_pressures(
    unit: LogarithmicUnit, a: float, b: float
) -> None:
    left = (a * Pascal).level(unit)
    right = (b * Pascal).level(unit)
    total = left + right

    assert total.quantify().magnitude == pytest.approx(hypot(a, b), rel=1e-12)
    assert (total - left).quantify().magnitude == pytest.approx(b, rel=1e-10)
