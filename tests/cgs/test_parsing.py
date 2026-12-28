import pytest

from measured import Unit, cgs, metric, us
from measured.iec import Bit
from measured.si import Giga, Milli


def test_eponymous_aliases() -> None:
    assert cgs.Franklin is cgs.Statcoulomb
    assert cgs.Biot is cgs.Abampere


@pytest.mark.parametrize(
    "unit, name, symbol, spellings",
    [
        (cgs.Gal, "galileo", "Gal", []),
        (cgs.Dyne, "dyne", "dyn", []),
        (cgs.Erg, "erg", "erg", []),
        (cgs.Barye, "barye", "Ba", []),
        (cgs.Poise, "poise", "P", []),
        (cgs.Stokes, "stokes", "St", []),
        (cgs.Kayser, "kayser", "kayser", []),
        (cgs.Stilb, "stilb", "sb", []),
        (cgs.Phot, "phot", "phot", []),
        (cgs.Lambert, "lambert", "lambert", []),
        (cgs.Statcoulomb, "statcoulomb", "statC", ["Fr"]),
        (cgs.Statampere, "statampere", "statA", []),
        (cgs.Statvolt, "statvolt", "statV", []),
        (cgs.Statohm, "statohm", "statΩ", []),
        (cgs.Statmho, "statmho", "statS", []),
        (cgs.Statfarad, "statfarad", "statF", []),
        (cgs.Stathenry, "stathenry", "statH", []),
        (cgs.Statweber, "statweber", "statWb", []),
        (cgs.Stattesla, "stattesla", "statT", []),
        (cgs.Debye, "debye", "D", []),
        (cgs.Abampere, "abampere", "abA", ["Bi"]),
        (cgs.Abcoulomb, "abcoulomb", "abC", []),
        (cgs.Abvolt, "abvolt", "abV", []),
        (cgs.Abohm, "abohm", "abΩ", []),
        (cgs.Abmho, "abmho", "abmho", []),
        (cgs.Abfarad, "abfarad", "abF", []),
        (cgs.Abhenry, "abhenry", "abH", []),
        (cgs.Gauss, "gauss", "G", []),
        (cgs.Maxwell, "maxwell", "Mx", []),
        (cgs.Oersted, "oersted", "Oe", []),
        (cgs.Gilbert, "gilbert", "gilbert", []),
    ],
)
def test_parsing_each_spelling(
    unit: Unit, name: str, symbol: str, spellings: list[str]
) -> None:
    assert unit.name == name
    assert str(5 * unit) == f"5 {symbol}"
    assert {Unit.parse(s) for s in [symbol, *spellings]} == {unit}


def test_named_aliases() -> None:
    assert Unit.named("franklin") is cgs.Statcoulomb
    assert Unit.named("biot") is cgs.Abampere


@pytest.mark.parametrize(
    "spelling, unit",
    [
        ("mGal", Milli * cgs.Gal),
        ("cSt", cgs.Centi * cgs.Stokes),
        ("Gb", Giga * Bit),
    ],
)
def test_prefixed_spellings(spelling: str, unit: Unit) -> None:
    assert Unit.parse(spelling) is unit


@pytest.mark.parametrize(
    "spelling, unit",
    [
        ("mph", us.MPH),
        ("kph", metric.KPH),
        ("gal", us.Gallon),
    ],
)
def test_everyday_spellings_win_over_cgs_units(spelling: str, unit: Unit) -> None:
    assert Unit.parse(spelling) is unit
