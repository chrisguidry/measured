import pytest

from measured import Mass, Unit, apothecaries, avoirdupois, troy, us


@pytest.mark.parametrize(
    "unit, grains",
    [
        (apothecaries.Scruple, 20),
        (apothecaries.Drachm, 60),
        (apothecaries.Ounce, 480),
        (apothecaries.Pound, 5760),
    ],
)
def test_weights_are_exact(unit: Unit, grains: int) -> None:
    assert unit.dimension is Mass
    assert 1 * unit == grains * apothecaries.Grain


def test_a_drachm_is_three_scruples_and_an_eighth_of_an_ounce() -> None:
    assert 1 * apothecaries.Drachm == 3 * apothecaries.Scruple
    assert 8 * apothecaries.Drachm == 1 * apothecaries.Ounce


@pytest.mark.parametrize(
    "unit, shared",
    [
        (apothecaries.Grain, troy.Grain),
        (apothecaries.Ounce, troy.Ounce),
        (apothecaries.Pound, troy.Pound),
        (apothecaries.Dram, apothecaries.Drachm),
        (apothecaries.Minim, us.Minim),
        (apothecaries.FluidDram, us.FluidDram),
        (apothecaries.FluidOunce, us.FluidOunce),
        (apothecaries.Pint, us.Pint),
        (apothecaries.Gallon, us.Gallon),
    ],
)
def test_shared_units_are_the_same_objects(unit: Unit, shared: Unit) -> None:
    assert unit is shared


@pytest.mark.parametrize(
    "unit, text, symbol",
    [
        (apothecaries.Scruple, "℈", "℈"),
        (apothecaries.Drachm, "ʒ", "ʒ"),
        (apothecaries.Ounce, "oz-t", "℥"),
    ],
)
def test_symbols(unit: Unit, text: str, symbol: str) -> None:
    assert str(unit) == text
    assert Unit.parse(symbol) is unit
    assert Unit.parse(text) is unit


def test_the_name_dram_still_means_the_avoirdupois_dram() -> None:
    assert Unit.named("drachm") is apothecaries.Drachm
    assert avoirdupois.Dram is not apothecaries.Drachm
