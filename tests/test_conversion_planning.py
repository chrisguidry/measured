import pytest

from measured import Area, Force, Length, Mass, Pressure, Time, Unit, conversions
from measured.si import Centi, Gram, Hour, Kilo, Meter, Minute, Pascal, Second
from measured.us import PSI, AcreFoot, Foot, Inch, PoundForce


def test_converting_a_rate_leaves_the_unit_catalogue_unchanged() -> None:
    rate = 60 * (Foot / Hour)
    target = Inch / Minute
    known = len(Unit._known)
    nodes = set(conversions._ratios)

    assert rate.in_unit(target).magnitude == 12
    assert len(Unit._known) == known
    assert set(conversions._ratios) == nodes


def test_failed_search_leaves_the_conversion_graph_unchanged() -> None:
    edge = Length.unit("unconnected edge", "unconnected-edge")
    rate = 1 * ((Kilo * edge) / Hour)
    target = Inch / Minute
    nodes = set(conversions._ratios)
    known = len(Unit._known)

    with pytest.raises(conversions.ConversionNotFound):
        rate.in_unit(target)

    assert set(conversions._ratios) == nodes
    assert len(Unit._known) == known


@pytest.mark.parametrize("power", [1, 3])
def test_registered_product_applies_before_expanding_the_area(power: int) -> None:
    panel = Area.unit(f"panel {power}", f"panel-{power}")
    edge = Length.unit(f"panel edge {power}", f"panel-edge-{power}")
    panel.equals(9 * Meter**2)
    (panel * Minute).equals(3 * edge**2 * Second)
    rate = 1 * (panel**power / Second**power)
    target = edge ** (2 * power) / Minute**power
    known = len(Unit._known)

    assert rate.in_unit(target).magnitude == 3**power
    assert len(Unit._known) == known


def test_matching_whole_squares_does_not_register_their_ratio() -> None:
    tile = Length.unit("tile edge", "tile-edge") ** 2
    block = Length.unit("block edge", "block-edge") ** 2
    block.equals(4 * tile)
    rate = 1 * (block / Second)
    target = tile / Minute
    known = len(Unit._known)

    assert rate.in_unit(target).magnitude == 240
    assert len(Unit._known) == known


def test_prefix_preserves_the_factor_order_of_a_known_product() -> None:
    span = Length.unit("planning span", "planning-span")
    step = Length.unit("short step", "short-step")
    tick = Time.unit("short tick", "short-tick")
    period = Time.unit("long period", "long-period")
    span.equals(1e308 * step)
    tick.equals(1e-308 * period)
    Unit.derive(span * tick, "span tick", "span-tick")

    reading = 1e305 * ((Kilo * tick) * span)
    assert reading.in_unit(period * step).magnitude == pytest.approx(1e308)


def test_a_definition_may_contain_a_unit_as_complex_as_its_own() -> None:
    technical = Pressure.unit("planning pressure", "planning-pressure")
    technical.equals(1 * PoundForce / (Centi * Meter) ** 2)

    assert (1 * technical).in_unit(PSI).magnitude == pytest.approx(6.4516)
    assert (1 * technical).in_unit(Pascal).magnitude == pytest.approx(44482.216152605)
    assert (44482.216152605 * Pascal).in_unit(technical).magnitude == pytest.approx(1)


def test_a_definition_may_contain_a_more_complex_unit() -> None:
    plot = Area.unit("planning plot", "planning-plot")
    plot.equals(1 * AcreFoot / Foot)

    assert (1 * plot).in_unit(Meter**2).magnitude == pytest.approx(4046.87, rel=1e-5)


def test_a_definition_may_contain_a_unit_with_no_definition() -> None:
    push = Force.unit("planning push", "planning-push")
    press = Pressure.unit("planning press", "planning-press")
    squeeze = Pressure.unit("planning squeeze", "planning-squeeze")
    press.equals(1 * push / (Centi * Meter) ** 2)
    squeeze.equals(1 * push / Meter**2)

    assert (1 * press).in_unit(squeeze).magnitude == 10_000


def test_units_defined_only_by_each_other_have_no_conversion() -> None:
    push = Force.unit("circular push", "circular-push")
    press = Pressure.unit("circular press", "circular-press")
    press.equals(1 * push / Meter**2)
    push.equals(1 * press * Meter**2)

    with pytest.raises(conversions.ConversionNotFound):
        (1 * press).in_unit(Pascal)


def test_a_reading_keeps_its_zero_point_through_a_definition() -> None:
    gauge = Pressure.scale(14.7 * PSI, "planning gauge", "planning-gauge")
    atmospheric = (14.7 * PSI).in_unit(Pascal).magnitude

    assert (0 * gauge).in_unit(Pascal).magnitude == pytest.approx(atmospheric)
    assert (atmospheric * Pascal).in_unit(gauge).magnitude == pytest.approx(0, abs=1e-9)
    assert 0 * gauge != 0 * Pascal


def test_a_rate_of_readings_ignores_their_zero_point() -> None:
    gauge = Pressure.scale(14.7 * PSI, "rate gauge", "rate-gauge")

    rate = (1 * gauge / Second).in_unit(Pascal / Second)
    assert rate.magnitude == pytest.approx((1 * PSI).in_unit(Pascal).magnitude)


def test_an_area_reading_keeps_its_zero_point() -> None:
    strip = Area.unit("planning strip", "planning-strip")
    strip.equals(3 * Foot * Inch)
    survey = Area.scale(5 * strip, "planning survey", "planning-survey")

    expected = (15 * Foot * Inch).in_unit(Meter**2).magnitude
    assert (0 * survey).in_unit(Meter**2).magnitude == pytest.approx(expected)
    assert (expected * Meter**2).in_unit(survey).magnitude == pytest.approx(0, abs=1e-9)


def test_a_mass_may_be_defined_by_a_force() -> None:
    lump = Mass.unit("planning lump", "planning-lump")
    lump.equals(1 * PoundForce * Second**2 / Foot)

    assert (1 * lump).in_unit(Kilo * Gram).magnitude == pytest.approx(14.593903)
