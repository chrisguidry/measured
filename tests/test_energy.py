from decimal import Decimal

import pytest

from measured import One, Quantity, Unit, approximately
from measured.energy import (
    BoilerHorsepower,
    BritishThermalUnit,
    Calorie,
    Donkeypower,
    Horsepower,
    InternationalTableBritishThermalUnit,
    TonneOfTNT,
    TonOfRefrigeration,
)
from measured.si import ElectronVolt, Hour, Joule, Kilo, Mole, Watt
from measured.us import Foot, PoundForce


@pytest.mark.parametrize(
    "equivalent, within",
    [
        (4.184 * Joule, 0),
        (1.162e-6 * (Kilo * Watt) * Hour, 2e-4),
        (2.611e19 * ElectronVolt, 2e-4),
    ],
)
def test_calorie(equivalent: Quantity, within: float) -> None:
    assert 1 * Calorie == approximately(equivalent, within=within)
    assert equivalent == approximately(1 * Calorie, within=within)


@pytest.mark.parametrize(
    "equivalent, within",
    [
        (1.054350 * Kilo * Joule, 1e-6),
        (0.292875 * Watt * Hour, 1e-6),
        (251.9958 * Calorie, 1e-6),
        (0.2519958 * Kilo * Calorie, 1e-6),
        (777.6488 * Foot * PoundForce, 1e-6),
    ],
)
def test_thermochemical_btus(equivalent: Quantity, within: float) -> None:
    assert 1 * BritishThermalUnit == approximately(equivalent, within=within)
    assert equivalent == approximately(1 * BritishThermalUnit, within=within)


def test_international_table_btu() -> None:
    assert Unit.parse("BTU") is BritishThermalUnit
    assert Unit.parse("BTU(IT)") is InternationalTableBritishThermalUnit
    assert 1 * InternationalTableBritishThermalUnit == Decimal("1055.05585262") * Joule


@pytest.mark.parametrize("factor", [One, Mole])
def test_refrigeration_in_watts(factor: Unit) -> None:
    assert 3 * TonOfRefrigeration * factor == Decimal("10550.5585262") * Watt * factor


@pytest.mark.parametrize("factor", [One, Mole])
def test_refrigeration_in_btus(factor: Unit) -> None:
    assert 1 * TonOfRefrigeration * factor == (
        12_000 * InternationalTableBritishThermalUnit / Hour * factor
    )


def test_refrigeration_in_calories() -> None:
    assert 1 * TonOfRefrigeration == approximately(
        3025.97281 * (Kilo * Calorie) / Hour, 2e-7
    )


def test_boiler_horsepower() -> None:
    assert 1 * BoilerHorsepower == 9809.50 * Watt


@pytest.mark.parametrize(
    "equivalent, within",
    [
        (4.184e9 * Joule, 0),
        (1.0e9 * Calorie, 0),
        (3.96831e6 * BritishThermalUnit, 3e-6),
        (3.086e9 * Foot * PoundForce, 2e-5),
        (1.162e3 * Kilo * Watt * Hour, 2e-4),
    ],
)
def test_tnt_equivalent(equivalent: Quantity, within: float) -> None:
    assert 1 * TonneOfTNT == approximately(equivalent, within=within)
    assert equivalent == approximately(1 * TonneOfTNT, within=within)


def test_horsepower() -> None:
    assert 1 * Horsepower == approximately(745.69987 * Watt)


def test_donkeypower() -> None:
    assert 1 * Donkeypower == approximately(1 / 3 * Horsepower)
