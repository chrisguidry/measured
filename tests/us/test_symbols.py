import pytest

from measured import Quantity, Unit, avoirdupois, us
from measured.si import Minute


# https://www.nist.gov/pml/special-publication-811
# https://en.wikipedia.org/wiki/United_States_customary_units
@pytest.mark.parametrize(
    "unit, symbol, dotted",
    [
        (avoirdupois.Grain, "gr", "gr."),
        (avoirdupois.Dram, "dr", "dr."),
        (avoirdupois.Pound, "lb", "lb."),
        (us.Hundredweight, "cwt", "cwt."),
        (us.Point, "p", "p."),
        (us.Pica, "pica", "P."),
        (us.Inch, "in", "in."),
        (us.Foot, "ft", "ft."),
        (us.Yard, "yd", "yd."),
        (us.Mile, "mi", "mi."),
        (us.Link, "li", "li."),
        (us.Rod, "rd", "rd."),
        (us.Chain, "ch", "ch."),
        (us.Furlong, "fur", "fur."),
        (us.League, "lea", "lea."),
        (us.Fathom, "ftm", "ftm."),
        (us.Cable, "cb", "cb."),
        (us.NauticalMile, "nmi", "nmi."),
        (us.SurveyTownship, "twp", "twp."),
        (us.AcreFoot, "acre-ft", "acre-ft."),
        (us.Minim, "minim", "min."),
        (us.FluidDram, "fl-dr", "fl.dr."),
        (us.Teaspoon, "tsp", "tsp."),
        (us.Tablespoon, "tbsp", "tbsp."),
        (us.FluidOunce, "fl-oz", "fl.oz."),
        (us.Shot, "jig", "jig."),
        (us.Gill, "gi", "gi."),
        (us.Cup, "cup", "c."),
        (us.Pint, "pt", "pt."),
        (us.Quart, "qt", "qt."),
        (us.Pottle, "pot", "pot."),
        (us.Gallon, "gal", "gal."),
        (us.Barrel, "bbl", "bbl."),
        (us.Peck, "pk", "pk."),
        (us.Bushel, "bu", "bu."),
    ],
)
def test_symbols_need_no_dot(unit: Unit, symbol: str, dotted: str) -> None:
    assert str(5 * unit) == f"5 {symbol}"
    assert Unit.parse(symbol) is unit
    assert Unit.parse(dotted) is unit


def test_feet_and_inches() -> None:
    assert Quantity.parse("6 ft") == Quantity.parse("72 in")


def test_min_is_the_minute() -> None:
    assert Unit.parse("min") is Minute


def test_cc_is_not_a_hundredth_of_a_cup() -> None:
    with pytest.raises(KeyError):
        Unit.parse("cc")
