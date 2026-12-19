import pickle
import subprocess
import sys
from copy import deepcopy
from typing import Any

import pytest

from measured import Dimension, IdentityPrefix, Length, Number, Prefix, Time, Unit
from measured.si import Joule, Kilo, Meter, Second


@pytest.mark.parametrize(
    "value, field",
    [
        (Length, "exponents"),
        (Length, "name"),
        (Length, "symbol"),
        (Kilo, "base"),
        (Kilo, "exponent"),
        (Kilo, "name"),
        (Kilo, "symbol"),
        (Meter, "prefix"),
        (Meter, "factors"),
        (Meter, "dimension"),
        (Meter, "names"),
        (Meter, "symbols"),
    ],
)
def test_shared_definitions_are_read_only(value: object, field: str) -> None:
    with pytest.raises(AttributeError):
        setattr(value, field, getattr(value, field))
    with pytest.raises(AttributeError):
        delattr(value, field)


@pytest.mark.parametrize(
    "value, args",
    [
        (Length, (Time.exponents,)),
        (Kilo, (2, 10)),
        (Meter, (Kilo, {Second: 1}, Time)),
    ],
)
def test_reinitializing_a_definition_cannot_change_it(
    value: Any, args: tuple[object, ...]
) -> None:
    before = value.__json__()
    value.__init__(*args)
    assert value.__json__() == before


def test_unit_keeps_its_own_factors() -> None:
    span = Length.unit("snapshot span", "snapshot-span")
    factors = {Second: -1, span: 1}
    speed = Unit(IdentityPrefix, factors, Length / Time)
    factors.clear()

    assert list(speed.factors.items()) == [(Second, -1), (span, 1)]
    assert speed is span / Second
    assert deepcopy(speed) is speed


@pytest.mark.parametrize("unit", [Meter, Meter / Second, Kilo * Meter])
def test_unit_factors_are_read_only(unit: Unit) -> None:
    with pytest.raises(TypeError):
        unit.factors[Meter] = 1  # ty: ignore[invalid-assignment] exercise the read-only mapping at runtime


def test_rejected_unit_does_not_claim_its_factors() -> None:
    span = Length.unit("registration span", "registration-span")
    with pytest.raises(ValueError, match="spaces"):
        Unit(IdentityPrefix, {span: 2}, Length**2, "span squared", "bad symbol")

    square = Unit(IdentityPrefix, {span: 2}, Length**2, "span squared", "span-squared")
    assert square is span**2
    assert square is Unit.named("span squared")


def test_loading_a_unit_preserves_later_aliases() -> None:
    span = Length.unit("archived span", "archived-span")
    lookup = {span: 1}
    saved = pickle.dumps(span)
    span.alias("new span", "new-span")

    assert pickle.loads(saved) is span
    assert lookup[Unit.named("new span")] == 1
    assert span.names == ("archived span", "new span")
    assert span.symbols == ("archived-span", "new-span")


def test_loading_a_symbol_only_base_unit_preserves_identity() -> None:
    span = Unit(IdentityPrefix, {}, Length, symbol="symbol-only-span")
    assert pickle.loads(pickle.dumps(span)) is span
    with pytest.raises(ValueError, match="already defined"):
        Unit(IdentityPrefix, {}, Time, symbol=span.symbol)


def test_loading_a_dimension_preserves_its_registered_name() -> None:
    dimension = Length**51
    saved = pickle.dumps(dimension)
    Dimension.derive(dimension, "registered power", "L51")

    assert pickle.loads(saved) is dimension
    assert dimension.name == "registered power"
    assert dimension.symbol == "L51"


def test_multiplication_preserves_axes_from_a_wider_registry() -> None:
    axis = Dimension((0,) * (len(Length.exponents) + 1) + (1,))
    assert axis * Number is axis
    assert Length * axis is axis * Length
    assert (axis * Length) / Length is axis


def test_division_preserves_axes_from_a_wider_registry() -> None:
    axis = Dimension((0,) * (len(Length.exponents) + 1) + (1,))
    assert axis / Number is axis
    assert Number / axis is axis**-1
    assert (axis / Length).as_ratio() == (axis, Length)


def test_new_fundamental_dimensions_preserve_existing_identities() -> None:
    script = """
import pickle
from measured import Dimension, Length
saved = pickle.dumps(Length)
before = Length.exponents
lookup = {Length: 1}
axis = Dimension((0,) * (len(before) - 1) + (1,))
later = Dimension((0,) * (len(before) + 1) + (1,))
product = later * Length
ratio = later / Length
new = Dimension.define("extra dimension", "X")
assert new is axis
assert new.name == "extra dimension"
assert new.symbol == "X"
assert Dimension.named("extra dimension") is new
assert Length.exponents == before + (0,)
assert Dimension(before) is Length
assert pickle.loads(saved) is Length
assert (Length * new) / Length is new
assert lookup[Length] == 1
Dimension.define("second dimension", "Y")
assert Dimension.define("later dimension", "Z") is later
assert product / Length is later
assert ratio * Length is later
"""
    subprocess.run([sys.executable, "-c", script], check=True, timeout=10)


class SavedSlots:
    """Recreate pickles that applied slot state after construction."""

    def __init__(self, cls: type, args: tuple[object, ...], **slots: object):
        self.cls = cls
        self.args = args
        self.slots = slots

    def __reduce__(self) -> tuple[Any, ...]:
        return self.cls, self.args, (None, self.slots)


def test_loading_legacy_slots_keeps_current_aliases() -> None:
    span = Length.unit("modern span", "modern-span")
    saved = SavedSlots(
        Unit,
        (IdentityPrefix, {}, Length, span.name, span.symbol),
        names=("old span",),
        symbols=("old-span",),
        factors={},
    )
    assert pickle.loads(pickle.dumps(saved)) is span
    assert span.names == ("modern span",)
    assert span.symbols == ("modern-span",)
    assert span.factors == {span: 1}


def test_loading_legacy_slots_keeps_current_prefix() -> None:
    saved = SavedSlots(Prefix, (10, 3), name="old kilo", symbol="old-k")
    assert pickle.loads(pickle.dumps(saved)) is Kilo
    assert Kilo.name == "kilo"
    assert Kilo.symbol == "k"


def test_loading_legacy_dimension_slots_recovers_an_unknown_name() -> None:
    saved = SavedSlots(Dimension, ((0, 57),), name="legacy power", symbol="L57")
    assert pickle.loads(pickle.dumps(saved)) is Length**57
    assert Dimension.named("legacy power") is Length**57
    assert (Length**57).symbol == "L57"


def test_loading_legacy_dimension_slots_keeps_current_name() -> None:
    saved = SavedSlots(Dimension, (Length.exponents,), name="old length", symbol="X")
    assert pickle.loads(pickle.dumps(saved)) is Length
    assert Length.name == "length"
    assert Length.symbol == "L"


def test_loading_legacy_prefix_slots_recovers_an_unknown_prefix() -> None:
    saved = SavedSlots(Prefix, (13, 7), name="legacy prefix", symbol="legacy-p")
    prefix = pickle.loads(pickle.dumps(saved))

    assert prefix is Prefix(13, 7)
    assert prefix.name == "legacy prefix"
    assert Prefix.resolve_symbol("legacy-p") is prefix


@pytest.fixture(scope="module")
def saved_definitions() -> dict[str, bytes]:
    Dimension.derive(Length**61, "archived dimension", "L61")
    script = """
import pickle
import sys
from measured import Dimension, Prefix, Time
conflict = Time.unit("primary time", "primary-time")
conflict.alias("secondary time", "s")
values = {
    "unit alias": conflict,
    "dimension": Dimension((0, 62), "archived dimension", "L62"),
    "prefix name": Prefix(13, 5, "kilo", "different-k"),
    "prefix symbol": Prefix(13, 6, "different kilo", "k"),
    "unit": Time.unit("meter", "m"),
    "named dimension": Dimension((0, 64), "archived length power", "L64"),
    "named prefix": Prefix(13, 8, "archived prefix", "archived-p"),
}
sys.stdout.buffer.write(pickle.dumps({key: pickle.dumps(v) for key, v in values.items()}))
"""
    return pickle.loads(
        subprocess.check_output([sys.executable, "-c", script], timeout=10)
    )


@pytest.mark.parametrize("case", ["dimension", "prefix name", "prefix symbol", "unit"])
def test_incompatible_saved_definitions_leave_the_registry_intact(
    saved_definitions: dict[str, bytes], case: str
) -> None:
    with pytest.raises(ValueError, match="already defined"):
        pickle.loads(saved_definitions[case])

    assert Dimension.named("archived dimension") is Length**61
    assert Prefix.resolve_symbol("k") is Kilo
    assert Unit.named("meter") is Meter


def test_a_registered_product_cannot_change_dimension() -> None:
    speed = Meter / Second
    with pytest.raises(ValueError, match="dimension"):
        Unit(IdentityPrefix, speed.factors, Length)


def test_loading_a_name_for_a_previously_unnamed_dimension(
    saved_definitions: dict[str, bytes],
) -> None:
    power = Length**64
    assert pickle.loads(saved_definitions["named dimension"]) is power
    assert Dimension.named("archived length power") is power


def test_loading_a_name_for_a_previously_unnamed_prefix(
    saved_definitions: dict[str, bytes],
) -> None:
    prefix = Prefix(13, 8)
    assert pickle.loads(saved_definitions["named prefix"]) is prefix
    assert Prefix.resolve_symbol("archived-p") is prefix


def test_importing_si_after_loading_quantities_registers_each_unit_once() -> None:
    script = """
import pickle
import sys

distance, energy = pickle.load(sys.stdin.buffer)
assert "measured.si" not in sys.modules

from measured import Unit
from measured.si import Joule, Meter

assert distance.unit is Meter
assert energy.unit is Joule
assert Meter in Unit.base()
assert Meter.names == ("meter",)
assert Meter.symbols == ("m",)
assert Joule.names == ("joule",)
assert Joule.symbols == ("J",)
"""
    subprocess.run(
        [sys.executable, "-c", script],
        input=pickle.dumps((2 * Meter, 3 * Joule)),
        check=True,
        timeout=10,
    )


def test_a_base_unit_can_be_defined_only_once() -> None:
    with pytest.raises(ValueError, match="already defined"):
        Unit.define(Length, "meter", "m")


def test_unregistered_units_must_match_their_full_base_definition() -> None:
    span = Unit(IdentityPrefix, {}, Length, "pending span", "pending-span")
    with pytest.raises(ValueError, match="already defined"):
        Unit.define(Time, "pending span", "pending-span")
    with pytest.raises(ValueError, match="already defined"):
        Unit.define(Length, "pending span", "different-span")

    assert Unit.define(Length, "pending span", "pending-span") is span


def test_registering_an_alias_twice_keeps_one_name_and_symbol() -> None:
    span = Length.unit("aliased span", "aliased-span")
    span.alias("second name", "second-symbol")
    span.alias("second name", "second-symbol")

    assert span.names == ("aliased span", "second name")
    assert span.symbols == ("aliased-span", "second-symbol")


def test_a_conflicting_saved_alias_does_not_register_the_unit(
    saved_definitions: dict[str, bytes],
) -> None:
    with pytest.raises(ValueError, match="already defined"):
        pickle.loads(saved_definitions["unit alias"])

    with pytest.raises(KeyError):
        Unit.named("primary time")
    with pytest.raises(KeyError):
        Unit.named("secondary time")
    assert Unit.resolve_symbol("s") is Second


def test_loading_a_custom_unit_restores_all_its_aliases() -> None:
    span = Length.unit("custom yard", "c-yd")
    span.alias("new yard", "new-yd")
    span.alias(symbol="more-yd")
    script = """
import pickle
import sys
from measured import Unit

span = pickle.load(sys.stdin.buffer)
assert span.names == ("custom yard", "new yard")
assert span.symbols == ("c-yd", "new-yd", "more-yd")
assert Unit.named("new yard") is span
assert Unit.resolve_symbol("more-yd") is span
"""
    subprocess.run(
        [sys.executable, "-c", script], input=pickle.dumps(span), check=True, timeout=10
    )


def test_loading_a_name_for_a_previously_unnamed_unit() -> None:
    script = """
import pickle
import sys
from measured import Unit
from measured.si import Meter

power = Unit.derive(Meter**45, "power of meters", "m-45")
sys.stdout.buffer.write(pickle.dumps(power))
"""
    power = Meter**45
    saved = subprocess.check_output([sys.executable, "-c", script], timeout=10)
    assert pickle.loads(saved) is power
    assert Unit.named("power of meters") is power
    assert Unit.resolve_symbol("m-45") is power


@pytest.mark.parametrize(
    "name, symbol", [("", "unnamed-span"), ("unsymbolized span", "")]
)
def test_a_base_unit_can_have_a_single_identifier(name: str, symbol: str) -> None:
    span = Unit.define(Length, name, symbol)
    assert span.name == (name or None)
    assert span.symbol == (symbol or None)
    assert span in Unit.base()
    with pytest.raises(ValueError, match="already defined"):
        Unit.define(Length, name, symbol)
