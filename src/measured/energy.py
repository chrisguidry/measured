"""
Units and non-standardized conventions for representing `Energy` and `Power`.

Attributes: Units of Energy

    Erg (Unit):

    Calorie (Unit):

    BritishThermalUnit (Unit): The thermochemical British thermal unit.

    InternationalTableBritishThermalUnit (Unit): The International Table BTU.

    TonneOfTNT (Unit):


Attributes: Units of Power

    TonOfRefrigeration (Unit):

    Horsepower (Unit):

    Donkeypower (Unit):

    MetricHorsepower (Unit):

    ElectricalHorsepower (Unit):

    BoilerHorsepower (Unit):


Attributes: Other units

    Langley (Unit): A unit of heat transmission (`Energy/Area`), often used to express
        insolation (the amount of solar energy reaching the surface of the Earth)

"""

from measured import Area, Energy, Power, conversions
from measured.si import Hour, Joule, Kilo, Meter, Second, Watt
from measured.us import Foot, PoundForce

# watt-hour and kilowatt-hour are commonly used units in electric energy
# generation and consumption
(Watt * Hour).alias(name="watt-hour", symbol="Wh")
(Kilo * Watt * Hour).alias(name="kilowatt-hour", symbol="kWh")

# https://en.wikipedia.org/wiki/Erg
Erg = Energy.unit(name="erg", symbol="erg")
conversions.equate(10_000_000 * Erg, 1 * Joule)

# https://en.wikipedia.org/wiki/Calorie
Calorie = Energy.unit(name="calorie", symbol="cal")
Calorie.equals(4.184 * Joule)

# https://en.wikipedia.org/wiki/British_thermal_unit#Definitions
BritishThermalUnit = Energy.unit(name="British thermal unit", symbol="BTU")
BritishThermalUnit.equals(1054.350264488889 * Joule)

# Refrigeration uses International Table BTUs. NIST SP 811, Appendix B.9
# lists heat flow rates for both BTU conventions.
# https://www.nist.gov/pml/special-publication-811/nist-guide-si-appendix-b-conversion-factors/nist-guide-si-appendix-b9
InternationalTableBritishThermalUnit = Energy.unit(
    name="International Table British thermal unit", symbol="BTU(IT)"
)
conversions.equate(
    100_000_000 * InternationalTableBritishThermalUnit, 105_505_585_262 * Joule
)

TonOfRefrigeration = Power.unit(name="ton of refrigeration", symbol="TR")
TonOfRefrigeration.equals(12_000 * InternationalTableBritishThermalUnit / Hour)

# https://en.wikipedia.org/wiki/TNT_equivalent
TonneOfTNT = Energy.unit(name="ton of TNT", symbol="tₜₙₜ")
TonneOfTNT.equals(4.184e9 * Joule)
TonneOfTNT.equals(1e9 * Calorie)


# https://en.wikipedia.org/wiki/Horsepower#Definitions
Horsepower = Power.unit("horsepower", "hp")
Horsepower.equals(550 * Foot * PoundForce / Second)

Donkeypower = Power.unit("donkeypower", "donkeypower")
Donkeypower.equals(1 / 3 * Horsepower)

MetricHorsepower = Power.unit("metric horsepower", "hp(M)")
MetricHorsepower.equals(735.49875 * Watt)

ElectricalHorsepower = Power.unit("electrical horsepower", "hp(E)")
ElectricalHorsepower.equals(746 * Watt)

BoilerHorsepower = Power.unit("boiler horsepower", "hp(S)")
# NIST SP 811, Appendix B.9, Power
BoilerHorsepower.equals(9809.50 * Watt)


# https://en.wikipedia.org/wiki/Langley_(unit)
Langley = (Energy / Area).unit("langley", "Ly")
Langley.equals(41840 * Joule / Meter**2)
