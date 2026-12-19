import pickle
from typing import Any

import pytest
from hypothesis import assume, given
from hypothesis.strategies import floats, integers, one_of

from measured import Length, Numeric, One, Quantity, Unit, approximately
from measured.hypothesis import quantities
from measured.si import Meter, Ohm, Second


@pytest.mark.parametrize("unit", [Meter, Ohm])
def test_constructing_equal_quantities(unit: Unit) -> None:
    quantity = Quantity(1_000_001, unit)
    assert quantity.magnitude == 1_000_001
    assert quantity.unit is unit
    assert quantity == Quantity(1_000_001, unit)


@pytest.mark.parametrize("field, value", [("magnitude", 7), ("unit", Second)])
def test_quantity_fields_cannot_be_reassigned(field: str, value: object) -> None:
    length = 5 * Meter
    with pytest.raises(AttributeError):
        setattr(length, field, value)

    assert length == 5 * Meter


@pytest.mark.parametrize("field", ["magnitude", "unit"])
def test_quantity_fields_cannot_be_deleted(field: str) -> None:
    length = 5 * Meter
    with pytest.raises(AttributeError):
        delattr(length, field)

    assert length == 5 * Meter


class SavedQuantity:
    """A quantity pickled with public slots."""

    def __reduce__(self) -> tuple[Any, ...]:
        return object.__new__, (Quantity,), (None, {"magnitude": 5, "unit": Meter})


def test_loading_a_quantity_with_public_slots() -> None:
    restored = pickle.loads(pickle.dumps(SavedQuantity()))

    assert restored.magnitude == 5
    assert restored.unit is Meter


def test_slot_state_cannot_replace_a_live_quantity() -> None:
    length = 5 * Meter
    with pytest.raises(AttributeError):
        length.__setstate__((None, {"magnitude": 8, "unit": Second}))

    assert length == 5 * Meter


@given(value=one_of(floats(allow_nan=False, allow_infinity=False), integers()))
def test_constructing_quantities_by_multiplying_units(value: Numeric) -> None:
    assert Meter * value == value * Meter
    assert value * Meter * Meter == value * Meter**2
    assert value * Meter / Second == value * (Meter / Second)


@pytest.mark.parametrize("value", ["nope", b"nah"])
def test_construction_by_multiplication_only_with_number_types(value: Any) -> None:
    with pytest.raises(TypeError):
        _ = Meter * value

    with pytest.raises(TypeError):
        _ = value * Meter


@pytest.mark.parametrize("value", ["nope", b"nah"])
def test_construction_by_division_only_with_number_types(value: Any) -> None:
    with pytest.raises(TypeError):
        _ = Meter / value

    with pytest.raises(TypeError):
        _ = value / Meter


def test_equality_only_with_quantities() -> None:
    assert 5 * One != 5
    assert 5 * Meter != 5
    assert 5 * Meter != Meter


def test_equality_only_in_same_dimension() -> None:
    assert 5 * Meter != 5 * Second


def test_addition_only_with_quantities() -> None:
    with pytest.raises(TypeError):
        (5 * Meter) + 10  # ty: ignore[unsupported-operator] the test applies the operator to a type it rejects

    with pytest.raises(TypeError):
        10 + (5 * Meter)  # ty: ignore[unsupported-operator] the test applies the operator to a type it rejects


def test_subtraction_only_with_quantities() -> None:
    with pytest.raises(TypeError):
        (5 * Meter) - 10  # ty: ignore[unsupported-operator] the test applies the operator to a type it rejects

    with pytest.raises(TypeError):
        10 - (5 * Meter)  # ty: ignore[unsupported-operator] the test applies the operator to a type it rejects


def test_multiplication_by_scalar() -> None:
    assert 10 * (5 * Meter) == 50 * Meter


def test_division_by_scalar() -> None:
    assert (500 * Meter) / 10 == 50 * Meter


def test_exponentation_by_scalar() -> None:
    assert (5 * Meter) ** 2 == 25 * Meter**2


def test_roots() -> None:
    assert (10 * Meter).root(0) == 1 * One
    assert ((10 * Meter) ** 2).root(2) == 10 * Meter
    assert (100 * Meter**2).root(2) == 10 * Meter
    assert (64 * Meter**3).root(3) == approximately(4 * Meter)


def test_cannot_multiply_by_random_types() -> None:
    with pytest.raises(TypeError):
        "hi" * (5 * Meter)  # ty: ignore[unsupported-operator] the test applies the operator to a type it rejects

    with pytest.raises(TypeError):
        (5 * Meter) * "hi"  # ty: ignore[unsupported-operator] the test applies the operator to a type it rejects


def test_cannot_divide_by_random_types() -> None:
    with pytest.raises(TypeError):
        (5 * Meter) / "hi"  # ty: ignore[unsupported-operator] the test applies the operator to a type it rejects


def test_negative() -> None:
    assert -(5 * Meter) == -5 * Meter


def test_positive() -> None:
    assert +(5 * Meter) == +5 * Meter


def test_absolute_value() -> None:
    assert abs(-5 * Meter) == 5 * Meter


def test_ordering() -> None:
    assert (-5 * Meter) < (1 * Meter)
    assert (1 * Meter) > (-5 * Meter)
    assert (1 * Meter) >= (1 * Meter)
    assert (1 * Meter) <= (1 * Meter)


def test_ordering_only_with_quantities() -> None:
    with pytest.raises(TypeError):
        _ = 1 * Meter <= 1


def test_ordering_only_within_dimension() -> None:
    with pytest.raises(TypeError):
        _ = 1 * Meter < 1 * Second

    with pytest.raises(TypeError):
        _ = 1 * Meter <= 1 * Second

    with pytest.raises(TypeError):
        _ = 1 * Meter > 1 * Second

    with pytest.raises(TypeError):
        _ = 1 * Meter >= 1 * Second


def test_ordering_requires_types_with_a_conversion() -> None:
    Bogie = Unit.define(Length, name="bogie", symbol="bogie")

    one = 1 * Meter
    other = 1 * Bogie

    with pytest.raises(TypeError):
        _ = one < other

    with pytest.raises(TypeError):
        _ = one <= other

    with pytest.raises(TypeError):
        _ = one > other

    with pytest.raises(TypeError):
        _ = one >= other


def test_ordering_requires_types_in_the_same_dimension() -> None:
    one = 1 * Meter
    other = 1 * Second

    with pytest.raises(TypeError):
        _ = one < other

    with pytest.raises(TypeError):
        _ = one <= other

    with pytest.raises(TypeError):
        _ = one > other

    with pytest.raises(TypeError):
        _ = one >= other


def test_sorting() -> None:
    unsorted = [1 * Meter, 0 * Meter, 5 * Meter]
    assert sorted(unsorted) == [0 * Meter, 1 * Meter, 5 * Meter]


def test_approximating() -> None:
    assert 1 * Meter == approximately(1.0 * Meter)
    assert 1 * Meter == approximately(1 * Meter)
    assert 1.0 * Meter == approximately(1.0 * Meter)
    assert 1 * Meter == approximately(1.0000000001 * Meter)
    assert 1 * Meter != approximately(1.01 * Meter)
    assert 1 * Meter != approximately(1.0 * Second)


@given(quantity=quantities())
def test_repr(quantity: Quantity) -> None:
    assert (
        repr(quantity)
        == f"Quantity(magnitude={quantity.magnitude!r}, unit={quantity.unit!r})"
    )


@given(quantity=quantities())
def test_repr_roundtrips(quantity: Quantity) -> None:
    from measured import Dimension, Prefix, Unit  # noqa: F401

    assert eval(repr(quantity)) == quantity


@given(quantity=quantities())
def test_hashing(quantity: Quantity) -> None:
    assert isinstance(hash(quantity), int)

    equal = Quantity(quantity.magnitude, quantity.unit)
    assert quantity is not equal
    assert hash(quantity) == hash(equal)

    unequal = Quantity(quantity.magnitude + 1, quantity.unit)
    assert quantity is not unequal
    assume(quantity.magnitude != unequal.magnitude)
    assert quantity != unequal

    assert {quantity, equal, unequal} == {quantity, unequal}
    assert {quantity: "hi"}[quantity] == "hi"
    assert {quantity: "hi"}[equal] == "hi"
    assert {quantity: "hi"}.get(unequal) is None


def test_unprefixed_quantity_keeps_its_magnitude() -> None:
    original = 5 * Meter
    result = original.unprefixed()
    with pytest.raises(AttributeError):
        result.magnitude = 8  # ty: ignore[invalid-assignment] tests immutability

    assert original.magnitude == 5
    assert result.magnitude == 5
