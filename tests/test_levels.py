import pickle
import subprocess
import sys
import weakref
from copy import copy, deepcopy
from decimal import Decimal
from math import e
from typing import Any, Callable

import pytest
from pytest import approx

from measured import (
    Bel,
    Decibel,
    Level,
    Logarithm,
    LogarithmicUnit,
    Neper,
    Numeric,
    Power,
    Pressure,
    Quantity,
    approximately,
)
from measured.acoustics import dBSPL
from measured.electronics import dBW
from measured.si import Deci, Meter, Micro, Milli, Volt, Watt


def test_logarithmic_units_are_singletons() -> None:
    assert Logarithm(base=10) is Bel
    assert Logarithm(base=e) is Neper
    assert Logarithm(base=e, prefix=Milli) is Milli * Neper
    assert (Deci * Bel) is Decibel


@pytest.mark.parametrize("value", [Decibel, dBW, 10 * dBW])
def test_logarithmic_values_support_weak_references(value: object) -> None:
    assert weakref.ref(value)() is value


@pytest.mark.parametrize(
    "value, field",
    [
        (Decibel, "base"),
        (Decibel, "prefix"),
        (Decibel, "name"),
        (Decibel, "symbol"),
        (dBW, "logarithm"),
        (dBW, "reference"),
        (dBW, "name"),
        (dBW, "symbol"),
        (10 * dBW, "magnitude"),
        (10 * dBW, "unit"),
    ],
)
def test_logarithmic_fields_are_read_only(value: object, field: str) -> None:
    with pytest.raises(AttributeError):
        setattr(value, field, getattr(value, field))
    with pytest.raises(AttributeError):
        delattr(value, field)


@pytest.mark.parametrize(
    "value, args",
    [(Decibel, (2,)), (dBW, (Bel, 2 * Meter)), (10 * dBW, (3, dBSPL))],
)
def test_reinitializing_a_logarithmic_value_cannot_change_it(
    value: Any, args: tuple[object, ...]
) -> None:
    before = repr(value)
    value.__init__(*args)
    assert repr(value) == before


@pytest.mark.parametrize(
    "base, name, symbol", [(23, None, None), (29, "base 29", None), (31, None, "log31")]
)
def test_logarithmic_names_and_symbols_are_independently_optional(
    base: int, name: str | None, symbol: str | None
) -> None:
    logarithm = Logarithm(base, name=name, symbol=symbol)
    unit = LogarithmicUnit(logarithm, 1 * Watt, name=name, symbol=symbol)

    assert (logarithm.name, logarithm.symbol) == (name, symbol)
    assert (unit.name, unit.symbol) == (name, symbol)


def test_loading_logarithmic_units_preserves_later_aliases() -> None:
    logarithm = Logarithm(17)
    unit = logarithm[3 * Watt]
    saved = pickle.dumps(unit)
    logarithm.alias("base seventeen", "log17")
    unit.alias("three watts", "log17W")

    assert pickle.loads(saved) is unit
    assert unit.logarithm is logarithm
    assert (logarithm.name, logarithm.symbol) == ("base seventeen", "log17")
    assert (unit.name, unit.symbol) == ("three watts", "log17W")


def test_loading_names_for_previously_unnamed_logarithmic_units() -> None:
    script = """
import pickle
import sys
from measured import Logarithm
from measured.si import Watt

logarithm = Logarithm(67).alias("cross log", "cross-log")
unit = logarithm[23 * Watt].alias("cross level", "cross-level")
sys.stdout.buffer.write(pickle.dumps((logarithm, unit)))
"""
    saved = subprocess.check_output([sys.executable, "-c", script], timeout=10)
    logarithm = Logarithm(67)
    unit = logarithm[23 * Watt]
    loaded_logarithm, loaded_unit = pickle.loads(saved)

    assert loaded_logarithm is logarithm
    assert loaded_unit is unit
    assert (logarithm.name, logarithm.symbol) == ("cross log", "cross-log")
    assert (unit.name, unit.symbol) == ("cross level", "cross-level")


def test_reconstructing_logarithmic_units_keeps_registered_aliases() -> None:
    logarithm = Logarithm(71).alias("local log", "local-log")
    unit = logarithm[5 * Watt].alias("local level", "local-level")

    assert Logarithm(71, name="other", symbol="x") is logarithm
    assert LogarithmicUnit(logarithm, 5 * Watt, "other", "y") is unit
    assert (logarithm.name, logarithm.symbol) == ("local log", "local-log")
    assert (unit.name, unit.symbol) == ("local level", "local-level")


def test_logarithmic_units_can_be_loaded_before_their_modules() -> None:
    script = """
import pickle
import sys
import measured.si

power, pressure = pickle.load(sys.stdin.buffer)

from measured.electronics import dBW
from measured.acoustics import dBSPL

assert power is dBW
assert pressure is dBSPL
"""
    subprocess.run(
        [sys.executable, "-c", script],
        input=pickle.dumps((dBW, dBSPL)),
        check=True,
        timeout=10,
    )


@pytest.mark.parametrize("name, symbol", [("other", "dBSPL"), ("dBSPL", "other")])
def test_logarithmic_units_reject_conflicting_aliases(name: str, symbol: str) -> None:
    with pytest.raises(ValueError, match="already"):
        dBSPL.alias(name, symbol)

    assert (dBSPL.name, dBSPL.symbol) == ("dBSPL", "dBSPL")


def pickle_round_trip(value: object) -> object:
    return pickle.loads(pickle.dumps(value))


@pytest.mark.parametrize("restore", [copy, deepcopy, pickle_round_trip])
@pytest.mark.parametrize("value", [Decibel, Milli * Neper, dBW, dBSPL])
def test_logarithmic_copies_preserve_identity(
    value: Logarithm | LogarithmicUnit, restore: Callable[[object], object]
) -> None:
    assert restore(value) is value


@pytest.mark.parametrize("restore", [copy, deepcopy, pickle_round_trip])
def test_level_copies_preserve_the_reading(restore: Callable[[Level], Level]) -> None:
    level = Decimal("1.20") * dBW
    restored = restore(level)

    assert restored is not level
    assert restored.unit is dBW
    assert isinstance(restored.magnitude, Decimal)
    assert restored.magnitude.as_tuple() == Decimal("1.20").as_tuple()


def test_logarithmic_units_are_not_compatible_with_linear_units() -> None:
    with pytest.raises(TypeError):
        assert Meter * Bel  # ty: ignore[unsupported-operator] the test applies the operator to a type it rejects


def test_logarithmic_units_can_be_multiplied_by_prefixes() -> None:
    decibel = Deci * Bel
    assert decibel is Decibel
    assert decibel.base == 10
    assert decibel.prefix == Deci

    millibel = Milli * Bel
    assert millibel.base == 10
    assert millibel.prefix == Milli

    microbel = Milli * (Milli * Bel)
    assert microbel.base == 10
    assert microbel.prefix == Micro


def test_logarithmic_units_do_not_produce_levels() -> None:
    with pytest.raises(TypeError):
        assert 10 * Bel  # ty: ignore[unsupported-operator] the test applies the operator to a type it rejects


def test_logarithmic_units_have_names_and_symbols() -> None:
    assert Bel.name == "bel"
    assert Bel.symbol == "bel"

    assert Decibel.name == "decibel"
    assert Decibel.symbol == "dB"

    assert Neper.name == "neper"
    assert Neper.symbol == "Np"


@pytest.mark.parametrize(
    "power, level",
    [
        (1 * Watt, 0 * dBW),
        (10 * Watt, 10 * dBW),
        (100 * Watt, 20 * dBW),
        (0.1 * Watt, -10 * dBW),
        (0.01 * Watt, -20 * dBW),
    ],
)
def test_quantity_to_level_comparisons(power: Quantity, level: Level) -> None:
    assert power == level
    assert level == power


@pytest.mark.parametrize(
    "power, level",
    [
        (1 * Watt, 0 * dBW),
        (10 * Watt, 10 * dBW),
        (100 * Watt, 20 * dBW),
        (0.1 * Watt, -10 * dBW),
        (0.01 * Watt, -20 * dBW),
    ],
)
def test_producing_level(power: Quantity, level: Level) -> None:
    assert power.level(dBW).unit is dBW
    assert power.level(dBW).magnitude == approx(level.magnitude)


@pytest.mark.parametrize(
    "power, level",
    [
        (1 * Watt, 0 * dBW),
        (10 * Watt, 10 * dBW),
        (100 * Watt, 20 * dBW),
        (0.1 * Watt, -10 * dBW),
        (0.01 * Watt, -20 * dBW),
    ],
)
def test_producing_quantity(power: Quantity, level: Level) -> None:
    assert level.quantify().unit is Watt
    assert level.quantify().magnitude == power.magnitude


@pytest.mark.parametrize(
    "bels, decibels",
    [
        (10, 100),
        (2, 20),
        (1, 10),
        (0.1, 1),
        (0.01, 0.1),
        (0, 0),
        (-1, -10),
        (-2, -20),
        (-10, -100),
    ],
)
def test_comparing_bels_to_decibels(bels: Numeric, decibels: Numeric) -> None:
    assert bels * Bel[1 * Watt] == decibels * dBW
    assert decibels * dBW == bels * Bel[1 * Watt]


@pytest.mark.parametrize(
    "decibels, nepers",
    [
        (10, 1.1512925465),
        (8.685889638, 1),
        (2, 0.2302585093),
        (1, 0.1151292546),
        (0.1, 0.0115129255),
        (0.01, 0.0011512925),
        (0, 0),
        (-1, -0.1151292546),
        (-2, -0.2302585093),
        (-8.685889638, -1),
        (-10, -1.1512925465),
    ],
)
def test_comparing_decibels_to_nepers(decibels: Numeric, nepers: Numeric) -> None:
    assert nepers * Neper[1 * Watt] == approximately(decibels * dBW)
    assert decibels * dBW == approximately(nepers * Neper[1 * Watt])
    assert 1000 * nepers * (Milli * Neper)[1 * Watt] == approximately(decibels * dBW)


def test_logarithmic_addition() -> None:
    # Example adapted from
    # https://en.wikipedia.org/wiki/Decibel#Representation_of_addition_operations
    # But switched to the less controversial unit dBW for simplicity
    assert 70 * dBW + 90 * dBW == 90.04321373782642 * dBW


def test_addition_and_subtraction_only_by_levels() -> None:
    with pytest.raises(TypeError):
        (10 * dBW) + (1 * Watt)  # ty: ignore[unsupported-operator] the test applies the operator to a type it rejects

    with pytest.raises(TypeError):
        (10 * dBW) - (1 * Watt)  # ty: ignore[unsupported-operator] the test applies the operator to a type it rejects


def test_addition_and_subtraction_only_within_same_unit() -> None:
    with pytest.raises(TypeError):
        _ = 10 * dBW + 1 * Decibel[1 * Volt]

    with pytest.raises(TypeError):
        _ = 10 * dBW - 1 * Decibel[1 * Volt]


def test_logarithmic_subtraction() -> None:
    # Example adapted from
    # https://en.wikipedia.org/wiki/Decibel#Representation_of_addition_operations
    # But switched to the less controversial unit dBW for simplicity
    assert 87 * dBW - 83 * dBW == 84.79519169458092 * dBW


def test_logarithmic_multiplication() -> None:
    assert (10 * dBW) * 2 == 12 * dBW


def test_logarithmic_division() -> None:
    assert (10 * dBW) / 2 == 8 * dBW


def test_logarithmic_multiplication_only_by_numerics() -> None:
    with pytest.raises(TypeError):
        (10 * dBW) * (2 * dBW)  # ty: ignore[unsupported-operator] the test applies the operator to a type it rejects

    with pytest.raises(TypeError):
        (10 * dBW) / (2 * dBW)  # ty: ignore[unsupported-operator] the test applies the operator to a type it rejects


def test_power_ratios() -> None:
    # https://en.wikipedia.org/wiki/Power,_root-power,_and_field_quantities

    assert dBW.reference.unit.dimension is Power
    assert dBW.power_ratio == 1

    assert dBSPL.reference.unit.dimension is Pressure
    assert dBSPL.power_ratio == 2


def test_decibel_watts_are_written_with_a_capital_b() -> None:
    assert str(10 * dBW) == "10 dBW"
    assert dBW.name == dBW.symbol == "dBW"
