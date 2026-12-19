import json
import pickle

import pytest
from hypothesis import example, given

from measured import IdentityPrefix, One, Prefix, Quantity, approximately
from measured.hypothesis import prefixes
from measured.iec import Bit, Kibi, Mebi
from measured.json import codecs_installed
from measured.si import Ampere, Deci, Kilo, Mega, Meter, Micro, Milli, Ohm, Second, Volt


@pytest.fixture(scope="module")
def identity() -> Prefix:
    return IdentityPrefix


@given(a=prefixes())
def test_abelian_identity(identity: Prefix, a: Prefix) -> None:
    assert identity * a == a


@given(a=prefixes())
@example(a=IdentityPrefix)
def test_abelian_inverse(identity: Prefix, a: Prefix) -> None:
    inverse = a**-1
    assert inverse * a == a * inverse
    assert inverse * a == identity
    assert identity / a == inverse


@given(prefix=prefixes())
def test_repr(prefix: Prefix) -> None:
    assert repr(prefix) == f"Prefix(base={prefix.base!r}, exponent={prefix.exponent!r})"


@given(prefix=prefixes())
def test_repr_roundtrips(prefix: Prefix) -> None:
    assert eval(repr(prefix)) is prefix


def test_prefixes_scale_quantities_up() -> None:
    length = 3 * (Kilo * Meter)
    assert length == 3000 * Meter


def test_prefixes_scale_quantities_down() -> None:
    length = 3 * (Micro * Meter)
    assert length == 0.000003 * Meter


def test_equal_prefixes_cancel() -> None:
    speed = (15 * (Kilo * Meter)) / (3 * (Kilo * Second))
    assert speed == (5 * (Kilo * Meter)) / (Kilo * Second)
    assert speed == (5000 * Meter) / (1000 * Second)
    assert speed == 5 * Meter / Second


def test_different_prefixes_cancel() -> None:
    speed = (15 * (Mega * Meter)) / (3 * (Kilo * Second))
    assert speed == (15 * (Kilo * Meter)) / (3 * Second)
    assert speed == (5 * (Kilo * Meter)) / Second
    assert speed == 5000 * Meter / Second


def test_can_compare_quantities_with_different_prefixes() -> None:
    assert 1.0 * (Kibi * Bit) == 1.024 * (Kilo * Bit)


def test_can_multiply_prefixes_with_same_base() -> None:
    assert 5 * ((Kilo * Mega) * Meter) == 5000000000 * Meter


def test_can_multiply_prefixes_with_different_bases() -> None:
    iec_first = 5 * (Kibi * Mega) * Meter
    si_first = 5 * (Mega * Kibi) * Meter
    assert iec_first == approximately(si_first)
    assert iec_first == approximately(5120000000 * Meter)
    assert si_first == approximately(5120000000 * Meter)


@given(a=prefixes(), b=prefixes(), c=prefixes())
@example(a=Kibi, b=Mega, c=Milli)
def test_prefix_products_are_associative(a: Prefix, b: Prefix, c: Prefix) -> None:
    assert (a * b) * c is a * (b * c)


@given(a=prefixes(), b=prefixes())
@example(a=Mega, b=Kibi)
def test_prefix_division_cancels(a: Prefix, b: Prefix) -> None:
    assert (a * b) / a is b
    assert (a / b) * b is a


def test_mixed_prefix_scales_are_exact() -> None:
    assert (Kibi * Mega).quantify() == 1_024_000_000
    assert (Mega / Kibi).quantify() == 976.5625


def test_mixed_prefix_roots() -> None:
    assert (Mebi / Mega).root(2) is Kibi / Kilo
    assert (Kibi / Kilo) ** 2 is Mebi / Mega


def test_mixed_prefix_roots_require_all_exponents_to_divide() -> None:
    with pytest.raises(ValueError):
        (Mebi * Kilo).root(2)


def test_mixed_prefix_serialization() -> None:
    prefix = Kibi / Kilo
    assert eval(repr(prefix)) is prefix
    assert pickle.loads(pickle.dumps(prefix)) is prefix
    with codecs_installed():
        assert json.loads(json.dumps(prefix)) is prefix


def test_can_divide_prefixes_with_same_base() -> None:
    assert 5 * (Mega / Kilo) * Meter == 5000 * Meter


def test_can_divide_prefixes_with_different_bases() -> None:
    assert 5 * (Mebi / Kilo) * Meter == approximately(5242.88 * Meter)
    assert 5 * (Mega / Kibi) * Meter == approximately(4882.8125 * Meter)


def test_multiplying_produces_number_quantities() -> None:
    assert 5 * Kilo == 5000 * One
    assert 5 * Milli == 0.005 * One


def test_associative_with_multiplication() -> None:
    assert (5 * Kilo) * Meter == 5 * (Kilo * Meter)


def test_associative_in_denominator() -> None:
    assert 10000 * Meter / (5 * Kilo * Second) == 2 * Meter / Second


def test_multiplying_by_random_things() -> None:
    with pytest.raises(TypeError):
        "hello" * Kilo  # ty: ignore[unsupported-operator] the test applies the operator to a type it rejects

    with pytest.raises(TypeError):
        Kilo * "hello"  # ty: ignore[unsupported-operator] the test applies the operator to a type it rejects


def test_dividing_by_random_things() -> None:
    with pytest.raises(TypeError):
        "hello" / Kilo  # ty: ignore[unsupported-operator] the test applies the operator to a type it rejects

    with pytest.raises(TypeError):
        Kilo / "hello"  # ty: ignore[unsupported-operator] the test applies the operator to a type it rejects


def test_prefixed_complex_units() -> None:
    voltage = 5 * Kilo * Volt
    current = 2 * Milli * Ampere
    resistance = voltage / current
    assert resistance == 2.5 * Mega * Ohm
    assert resistance == 2500000 * Ohm


@pytest.mark.parametrize(
    "root, prefix_squared, squared",
    [
        (
            (5 * Kilo * Meter),
            25 * ((Kilo * Meter) ** 2),
            25000000 * Meter**2,
        ),
        (
            (100 * Kilo * Meter) / (10 * Second),
            (10000 * ((Kilo * Meter) ** 2)) / (100 * Second**2),
            (10000000000 * Meter**2) / (100 * Second**2),
        ),
    ],
)
def test_prefixed_unit_exponentation(
    root: Quantity, prefix_squared: Quantity, squared: Quantity
) -> None:
    assert root**2 == prefix_squared
    assert root**2 == squared


def test_roots() -> None:
    assert Mega.root(0) == IdentityPrefix
    assert Mega.root(2) == Kilo
    assert Mebi.root(2) == Kibi


def test_only_integer_roots() -> None:
    with pytest.raises(TypeError):
        Deci.root(0.5)  # ty: ignore[invalid-argument-type] the test passes a type the call rejects


def test_whole_power_roots_only() -> None:
    with pytest.raises(ValueError):
        Deci.root(3)


def test_prefixes_invert_properly() -> None:
    assert Mega * (Meter**-1) == (Micro * Meter) ** -1
    assert (Micro * Meter) ** -1 == Mega * (Meter**-1)


@pytest.mark.parametrize("magnitude", [5, 5.0])
def test_prefix_scaling_matches_conversion_without_intermediate_rounding(
    magnitude: int | float,
) -> None:
    value = magnitude * (Micro * Meter)
    assert value.unprefixed().magnitude == 5 / 1_000_000
    assert (magnitude * Micro * Meter).magnitude == value.in_unit(Meter).magnitude


def test_registering_just_a_symbol_for_an_anonymous_prefix() -> None:
    prefix = Prefix(17, 2)
    assert Prefix(17, 2, symbol="seventeen-squared") is prefix
    assert Prefix.resolve_symbol("seventeen-squared") is prefix
    assert prefix.name is None


def test_the_first_explicit_prefix_name_is_preserved() -> None:
    prefix = Prefix(17, 3)
    assert Prefix(17, 3, name="seventeen cubed") is prefix
    assert Prefix(17, 3, name="another name", symbol="another-symbol") is prefix
    assert prefix.name == "seventeen cubed"
    assert prefix.symbol is None
