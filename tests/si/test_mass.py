import pytest

from measured import One, Quantity, Unit
from measured.si import (
    Dalton,
    Giga,
    Gram,
    Kilo,
    Kilogram,
    Mega,
    Milli,
    Mole,
    UnifiedAtomicMass,
)


@pytest.mark.parametrize(
    "grams, kilograms",
    [
        (1 * Gram, 0.001 * Kilogram),
        (1 * Kilo * Gram, 1 * Kilogram),
        (1 * (Kilo * Gram), 1 * Kilogram),
        (1000 * (Kilo * Gram), 1000 * Kilogram),
        (1000 * (Kilo * Gram), 1 * (Mega * Gram)),
        (1000 * (Kilo * Gram), 1 * Kilo * Kilogram),
        (1 * Milli * Kilogram, 1 * Gram),
        (1 * Mega * Kilogram, 1 * (Giga * Gram)),
    ],
)
def test_kilogram_and_gram_equivalent(grams: Quantity, kilograms: Quantity) -> None:
    """Give special consideration to the equivalence between grams and kilograms, as
    they are derived as separate units in order to simplify the energy-related units"""
    assert grams == kilograms
    assert kilograms == grams


@pytest.mark.parametrize("factor", [One, Mole])
def test_dalton_and_unified_atomic_mass(factor: Unit) -> None:
    assert 1 * Dalton * factor == 1 * UnifiedAtomicMass * factor
    assert (1 * Dalton * factor).in_unit(Kilogram * factor) == (
        1 * UnifiedAtomicMass * factor
    ).in_unit(Kilogram * factor)


def test_atomic_mass_symbols() -> None:
    assert Unit.parse("Da") is Dalton
    assert Unit.parse("u") is UnifiedAtomicMass
