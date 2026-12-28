"""
Defines the [centimetre–gram–second system of units][1] ("CGS"), including its
electrostatic (ESU), electromagnetic (EMU), and Gaussian units, and their
conversions to SI.  Sizes follow [NIST SP 811][2].

[1]: https://en.wikipedia.org/wiki/Centimetre%E2%80%93gram%E2%80%93second_system_of_units

[2]: https://www.nist.gov/pml/special-publication-811

CGS defines electric charge through the force between two charges, which gives it
fractional dimensions such as cm³ᐟ²·g¹ᐟ²·s⁻¹.  `measured` dimensions have integer
exponents, so these units keep the SI dimensions and are declared equivalent to SI
units instead.  That means formulas must write out Coulomb's constant, `kₑ`, which
is exactly 1 in this system.  Two charges of 10 statC held 5 cm apart repel each
other with 4 dyn:

    >>> from measured.cgs import Centimeter, Dyne, Statcoulomb, kₑ
    >>> q = 10 * Statcoulomb
    >>> str((kₑ * q * q / (5 * Centimeter) ** 2).in_unit(Dyne))
    '4.0 dyn'

`measured.physics.kₑ` is the same constant in SI units.

Attributes: Base units

    Centimeter (Unit): 1/100 meter

    Gram (Unit): The SI gram

    Second (Unit): The SI second

Attributes: Mechanical units

    Gal (Unit): Acceleration, 1 cm/s², also called the galileo

    Dyne (Unit): Force, 1 g·cm/s²

    Erg (Unit): Energy, 1 dyn·cm

    Barye (Unit): Pressure, 1 dyn/cm²

    Poise (Unit): Dynamic viscosity, 1 g/(cm·s)

    Stokes (Unit): Kinematic viscosity, 1 cm²/s

    Kayser (Unit): Wavenumber, 1 cm⁻¹

Attributes: Units of light

    Stilb (Unit): Luminance, 1 cd/cm²

    Phot (Unit): Illuminance, 1 lm/cm².  Its symbol is spelled out, because `ph`
        looks like part of the speeds `mph` and `kph`.

    Lambert (Unit): Luminance, 1/π cd/cm².  Its symbol is spelled out, because
        `L` is the liter.

Attributes: Electrostatic units, shared by the Gaussian system

    Statcoulomb (Unit): Charge, also called the franklin

    Franklin (Unit): Another name for `Statcoulomb`

    Statampere (Unit): Current, 1 statC/s

    Statvolt (Unit): Potential, 1 erg/statC

    Statohm (Unit): Resistance, 1 statV/statA

    Statmho (Unit): Conductance, 1 statA/statV

    Statfarad (Unit): Capacitance, 1 statC/statV

    Stathenry (Unit): Inductance, 1 statV·s/statA

    Statweber (Unit): Magnetic flux, 1 statV·s

    Stattesla (Unit): Magnetic flux density, 1 statWb/cm²

    Debye (Unit): Electric dipole moment, 10⁻¹⁸ statC·cm

Attributes: Electromagnetic units

    Abampere (Unit): Current, 10 A, also called the biot

    Biot (Unit): Another name for `Abampere`

    Abcoulomb (Unit): Charge, 1 abA·s

    Abvolt (Unit): Potential, 1 erg/abC

    Abohm (Unit): Resistance, 1 abV/abA

    Abmho (Unit): Conductance, 1 abA/abV

    Abfarad (Unit): Capacitance, 1 abC/abV

    Abhenry (Unit): Inductance, 1 abV·s/abA

Attributes: Magnetic units, shared by the electromagnetic and Gaussian systems

    Gauss (Unit): Magnetic flux density, 1 Mx/cm²

    Maxwell (Unit): Magnetic flux, 1 abV·s

    Oersted (Unit): Magnetic field strength, 1000/(4π) A/m

    Gilbert (Unit): Magnetomotive force, 10/(4π) A.  Its symbol is spelled out,
        because `Gb` is the gigabit.

Attributes: Constants

    kₑ (Quantity): [Coulomb's constant][3], 1 dyn·cm²/statC²

        [3]: https://en.wikipedia.org/wiki/Coulomb_constant

"""

from measured.geometry import π
from measured.physics import c
from measured.si import (
    Ampere,
    Candela,
    Centi,
    Coulomb,
    Joule,
    Lux,
    Meter,
    Newton,
    Pascal,
    Second,
    Tesla,
    Volt,
    Weber,
)
from measured.si import Gram as Gram

from . import (
    Acceleration,
    Charge,
    Current,
    Energy,
    Force,
    Illuminance,
    Length,
    LuminousIntensity,
    MagneticBField,
    MagneticFlux,
    Number,
    Potential,
    Pressure,
    Time,
    Unit,
    conversions,
)

# https://en.wikipedia.org/wiki/Centimetre%E2%80%93gram%E2%80%93second_system_of_units
Centimeter = Centi * Meter

# Mechanical units
# https://en.wikipedia.org/wiki/Centimetre%E2%80%93gram%E2%80%93second_system_of_units#Definitions_and_conversion_factors_of_CGS_units_in_mechanics
# https://www.nist.gov/pml/special-publication-811/nist-guide-si-appendix-b-conversion-factors/nist-guide-si-appendix-b8

# Named in full, because "gal" is the gallon.
Gal = Acceleration.unit("galileo", "Gal")
conversions.equate(100 * Gal, 1 * Meter / Second**2)

Dyne = Force.unit("dyne", "dyn")
conversions.equate(100_000 * Dyne, 1 * Newton)

Erg = Energy.unit("erg", "erg")
conversions.equate(10_000_000 * Erg, 1 * Joule)

Barye = Pressure.unit("barye", "Ba")
conversions.equate(10 * Barye, 1 * Pascal)

Poise = (Pressure * Time).unit("poise", "P")
conversions.equate(10 * Poise, 1 * Pascal * Second)

Stokes = (Length**2 / Time).unit("stokes", "St")
conversions.equate(10_000 * Stokes, 1 * Meter**2 / Second)

Kayser = (Number / Length).unit("kayser", "kayser")
conversions.equate(1 * Kayser, 100 * Meter**-1)

# Units of light
# https://www.nist.gov/pml/special-publication-811/nist-guide-si-appendix-b-conversion-factors/nist-guide-si-appendix-b8

Stilb = (LuminousIntensity / Length**2).unit("stilb", "sb")
Stilb.equals(10_000 * Candela / Meter**2)

# The usual symbol, "ph", looks like part of "mph" and "kph", which are speeds.
Phot = Illuminance.unit("phot", "phot")
Phot.equals(10_000 * Lux)

# https://en.wikipedia.org/wiki/Lambert_(unit)
# The published symbol, "L", is the liter.
Lambert = (LuminousIntensity / Length**2).unit("lambert", "lambert")
Lambert.equals(10_000 / π * Candela / Meter**2)

# Electrostatic units.  Their sizes follow from the speed of light, so they are
# exact.
# https://en.wikipedia.org/wiki/Centimetre%E2%80%93gram%E2%80%93second_system_of_units#Electrostatic_units_(ESU)

_c = int(c.magnitude)  # meters per second

Statcoulomb = Charge.unit("statcoulomb", "statC")
conversions.equate(10 * _c * Statcoulomb, 1 * Coulomb)
Statcoulomb.alias(name="franklin", symbol="Fr")
Franklin = Statcoulomb

Statampere = Unit.derive(Statcoulomb / Second, "statampere", "statA")

Statvolt = Potential.unit("statvolt", "statV")
conversions.equate(1_000_000 * Statvolt, _c * Volt)

Statohm = Unit.derive(Statvolt / Statampere, "statohm", "statΩ")
Statmho = Unit.derive(Statampere / Statvolt, "statmho", "statS")
Statfarad = Unit.derive(Statcoulomb / Statvolt, "statfarad", "statF")
Stathenry = Unit.derive(Statvolt * Second / Statampere, "stathenry", "statH")
Statweber = Unit.derive(Statvolt * Second, "statweber", "statWb")

# statWb/cm², which is c/100 T
Stattesla = MagneticBField.unit("stattesla", "statT")
conversions.equate(100 * Stattesla, _c * Tesla)

# https://en.wikipedia.org/wiki/Debye
Debye = (Charge * Length).unit("debye", "D")
conversions.equate(10**18 * Debye, 1 * Statcoulomb * Centimeter)

# Electromagnetic units
# https://en.wikipedia.org/wiki/Centimetre%E2%80%93gram%E2%80%93second_system_of_units#Electromagnetic_units_(EMU)

Abampere = Current.unit("abampere", "abA")
Abampere.equals(10 * Ampere)
Abampere.alias(name="biot", symbol="Bi")
Biot = Abampere

Abcoulomb = Unit.derive(Abampere * Second, "abcoulomb", "abC")

Abvolt = Potential.unit("abvolt", "abV")
conversions.equate(100_000_000 * Abvolt, 1 * Volt)

Abohm = Unit.derive(Abvolt / Abampere, "abohm", "abΩ")
# The abmho has no published symbol.
Abmho = Unit.derive(Abampere / Abvolt, "abmho", "abmho")
Abfarad = Unit.derive(Abcoulomb / Abvolt, "abfarad", "abF")
Abhenry = Unit.derive(Abvolt * Second / Abampere, "abhenry", "abH")

# Magnetic units
# https://www.nist.gov/pml/special-publication-811/nist-guide-si-appendix-b-conversion-factors/nist-guide-si-appendix-b8

Gauss = MagneticBField.unit("gauss", "G")
conversions.equate(10_000 * Gauss, 1 * Tesla)

Maxwell = MagneticFlux.unit("maxwell", "Mx")
conversions.equate(100_000_000 * Maxwell, 1 * Weber)

Oersted = (Current / Length).unit("oersted", "Oe")
Oersted.equals(1000 / (4 * π) * Ampere / Meter)

# https://en.wikipedia.org/wiki/Gilbert_(unit)
Gilbert = Current.unit("gilbert", "gilbert")
Gilbert.equals(10 / (4 * π) * Ampere)

# https://en.wikipedia.org/wiki/Coulomb_constant
kₑ = 1 * Dyne * Centimeter**2 / Statcoulomb**2
