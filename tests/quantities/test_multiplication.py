import pytest
from hypothesis import HealthCheck, assume, example, given, settings
from hypothesis.strategies import integers, sampled_from

from measured import One, Quantity, Unit, approximately
from measured.hypothesis import base_units, magnitudes, quantities
from measured.iec import Byte
from measured.si import Gray, Hour, Kilo, Watt


@pytest.fixture(scope="module")
def identity() -> Quantity:
    return 1 * One


@given(a=quantities(), b=quantities(), c=quantities())
@settings(suppress_health_check=(HealthCheck.too_slow,))
def test_associativity(a: Quantity, b: Quantity, c: Quantity) -> None:
    assert (a * b) * c == approximately(a * (b * c))


@given(a=quantities())
def test_identity(identity: Quantity, a: Quantity) -> None:
    assert a * identity == a
    assert identity * a == a


@given(a=quantities())
def test_inverse(identity: Quantity, a: Quantity) -> None:
    assume(a.magnitude != 0)

    inverse = a**-1
    assert inverse * a == a * inverse
    assert inverse * a == approximately(identity)
    assert identity / a == approximately(inverse)


@given(a=quantities(), b=quantities())
def test_commutativity(a: Quantity, b: Quantity) -> None:
    # Changing a prefix's base introduces rounding through logarithms.
    bases = {a.unit.prefix.base, b.unit.prefix.base}
    assume(0 in bases or len(bases) == 1)
    assert a * b == b * a


@given(a=magnitudes(), b=magnitudes(), unit=sampled_from([Gray, Kilo * Watt * Hour]))
@example(a=1, b=1, unit=Gray)
def test_commutativity_with_binary_and_decimal_prefixes(
    a: int | float, b: int | float, unit: Unit
) -> None:
    left = a * Byte
    right = b * unit
    product = (left * right).unprefixed()
    reversed_product = (right * left).unprefixed()
    assert product.unit is reversed_product.unit
    assert product.magnitude == pytest.approx(
        reversed_product.magnitude, rel=1e-12, abs=0
    )


@given(
    factor=quantities(magnitude=integers(-1_000_000, 1_000_000), unit=base_units()),
    a=integers(-1_000_000, 1_000_000),
    b=integers(-1_000_000, 1_000_000),
    unit=base_units(),
)
def test_multiplication_distributes_over_addition(
    factor: Quantity, a: int, b: int, unit: Unit
) -> None:
    left = a * unit
    right = b * unit
    assert factor * (left + right) == factor * left + factor * right
