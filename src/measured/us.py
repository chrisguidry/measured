"""
Defines the [United States customary units][1] and their conversions to SI

[1]: https://en.wikipedia.org/wiki/United_States_customary_units


Attributes: Human-scale units of length

    Point (Unit): 1/72 inch
    Pica (Unit): 1/6 inch
    Inch (Unit): 1/12 foot, 25.4 millimeter
    Foot (Unit): 12 inches
    Yard (Unit): 3 feet
    Mile (Unit): 5,280 feet

Attributes: Lengths based on the U.S. survey foot

    Link (Unit): 33/50 survey feet
    SurveyFoot (Unit): 1200/3937 meters
    Rod (Unit): 25 links
    Chain (Unit): 4 rods
    Furlong (Unit): 10 chains
    StatuteMile (Unit): 8 furlongs
    League (Unit): 3 statute miles

Attributes: Areas and volumes based on the international foot

    Acre (Unit): 43,560 ft²
    Section (Unit): 640 acres, 1 square mile
    SurveyTownship (Unit): 36 sections, 36 square miles
    AcreFoot (Unit): a volume of 1 acre, 1 foot deep

Attributes: Nautical units of length

    Fathom (Unit): 6 feet
    Cable (Unit): 120 fathoms
    NauticalMile (Unit): 1,852 meters

"""

from . import (
    Acceleration,
    Area,
    Force,
    Length,
    Mass,
    Temperature,
    Unit,
    Volume,
    avoirdupois,
    conversions,
)
from .si import (
    Gram,
    Hour,
    Kelvin,
    Kilo,
    Meter,
    Second,
)

# Length
# https://en.wikipedia.org/wiki/United_States_customary_units#Length

Point = Length.unit(name="point", symbol="p")
Point.alias(symbol="p.")

# "P" is the poise.
Pica = Length.unit(name="pica", symbol="pica")
Pica.alias(symbol="P.")
Pica.equals(12 * Point)

Inch = Length.unit(name="inch", symbol="in")
Inch.alias(symbol="in.")
Inch.equals(6 * Pica)
conversions.equate(5000 * Inch, 127 * Meter)

# https://en.wikipedia.org/wiki/Hand_(unit)
Hand = Length.unit(name="hand", symbol="hh")
Hand.equals(4 * Inch)

Foot = Length.unit(name="foot", symbol="ft")
Foot.alias(symbol="ft.")
Foot.equals(12 * Inch)

Yard = Length.unit(name="yard", symbol="yd")
Yard.alias(symbol="yd.")
Yard.equals(3 * Foot)
Yard.equals(36 * Inch)

Mile = Length.unit(name="mile", symbol="mi")
Mile.alias(symbol="mi.")
Mile.equals(5280 * Foot)
Mile.equals(1760 * Yard)

# US Survey Units

SurveyFoot = Length.unit("US survey foot", "US-survey-foot")
conversions.equate(3937 * SurveyFoot, 1200 * Meter)

Link = Length.unit(name="link", symbol="li")
Link.alias(symbol="li.")
conversions.equate(50 * Link, 33 * SurveyFoot)

Rod = Length.unit(name="rod", symbol="rd")
Rod.alias(symbol="rd.")
Rod.equals(25 * Link)

Chain = Length.unit(name="chain", symbol="ch")
Chain.alias(symbol="ch.")
Chain.equals(4 * Rod)

Furlong = Length.unit(name="furlong", symbol="fur")
Furlong.alias(symbol="fur.")
Furlong.equals(10 * Chain)

StatuteMile = Length.unit(name="US statute mile", symbol="US-statute-mile")
StatuteMile.equals(8 * Furlong)

League = Length.unit(name="league", symbol="lea")
League.alias(symbol="lea.")
League.equals(3 * StatuteMile)

# Nautical Units

Fathom = Length.unit(name="fathom", symbol="ftm")
Fathom.alias(symbol="ftm.")
Fathom.equals(2 * Yard)
Fathom.equals(6 * Foot)

Cable = Length.unit(name="cable", symbol="cb")
Cable.alias(symbol="cb.")
Cable.equals(120 * Fathom)

NauticalMile = Length.unit(name="nautical mile", symbol="nmi")
NauticalMile.alias(symbol="nmi.")
NauticalMile.equals(1852 * Meter)

Knot = Unit.derive(NauticalMile / Hour, name="knot", symbol="kn")
MPH = Unit.derive(Mile / Hour, name="miles per hour", symbol="mph")

# Area
# https://www.nist.gov/pml/us-surveyfoot/revised-unit-conversion-factors
# Chain, StatuteMile and League use the longer U.S. survey foot. Defining
# these areas through their squares would give the acre two different sizes.

Acre = Area.unit(name="acre", symbol="acre")
Acre.equals(43560 * Foot**2)

Section = Area.unit(name="section", symbol="section")
Section.equals(640 * Acre)

SurveyTownship = Area.unit(name="survey township", symbol="twp")
SurveyTownship.alias(symbol="twp.")
SurveyTownship.equals(36 * Section)


# Volume
# https://en.wikipedia.org/wiki/United_States_customary_units#Volume

BoardFoot = Volume.unit(name="boardfoot", symbol="FBM")
BoardFoot.equals(1 * Foot * 1 * Foot * 1 * Inch)

Rick = Volume.unit(name="rick", symbol="rick")
Rick.equals(4 * Foot * 8 * Foot * 16 * Inch)

Cord = Volume.unit(name="cord", symbol="cord")
Cord.equals(4 * Foot * 8 * Foot * 4 * Foot)

AcreFoot = Volume.unit(name="acre-foot", symbol="acre-ft")
AcreFoot.alias(symbol="acre-ft.")
AcreFoot.equals(43560 * Foot**3)

# Fluid Volume
# https://en.wikipedia.org/wiki/United_States_customary_units#Fluid_volume

# "min" is the minute.
Minim = Volume.unit(name="minim", symbol="minim")
Minim.alias(symbol="min.")

FluidDram = Volume.unit(name="fluid dram", symbol="fl-dr")
FluidDram.alias(symbol="fl.dr.")
FluidDram.equals(60 * Minim)

Teaspoon = Volume.unit(name="teaspoon", symbol="tsp")
Teaspoon.alias(symbol="tsp.")
Teaspoon.equals(80 * Minim)

Tablespoon = Volume.unit(name="tablespoon", symbol="tbsp")
Tablespoon.alias(symbol="tbsp.")
Tablespoon.equals(3 * Teaspoon)
Tablespoon.equals(4 * FluidDram)

FluidOunce = Volume.unit(name="fluid ounce", symbol="fl-oz")
FluidOunce.alias(symbol="fl.oz.")
FluidOunce.equals(2 * Tablespoon)

Shot = Volume.unit(name="shot", symbol="jig")
Shot.alias(symbol="jig.")
Shot.equals(3 * Tablespoon)

Gill = Volume.unit(name="gill", symbol="gi")
Gill.alias(symbol="gi.")
Gill.equals(4 * FluidOunce)

# "c" would read "cc" as hundredths of a cup.
Cup = Volume.unit(name="cup", symbol="cup")
Cup.alias(symbol="c.")
Cup.equals(2 * Gill)
Cup.equals(8 * FluidOunce)

Pint = Volume.unit(name="pint", symbol="pt")
Pint.alias(symbol="pt.")
Pint.equals(2 * Cup)

Quart = Volume.unit(name="quart", symbol="qt")
Quart.alias(symbol="qt.")
Quart.equals(2 * Pint)

Pottle = Volume.unit(name="pottle", symbol="pot")
Pottle.alias(symbol="pot.")
Pottle.equals(2 * Quart)

Gallon = Volume.unit(name="gallon", symbol="gal")
Gallon.alias(symbol="gal.")
Gallon.equals(4 * Quart)
Gallon.equals(231 * Inch**3)

Barrel = Volume.unit(name="barrel", symbol="bbl")
Barrel.alias(symbol="bbl.")
Barrel.equals(42 * Gallon)

Hogshead = Volume.unit(name="hogshead", symbol="hogshead")
Hogshead.equals(63 * Gallon)

# Dry Volumes
# https://www.nist.gov/system/files/documents/2026/12/08/appc-27-HB44-20261202.pdf#page=14

DryPint = Volume.unit(name="dry pint", symbol="dry-pint")

DryQuart = Volume.unit(name="dry quart", symbol="dry-quart")
DryQuart.equals(2 * DryPint)

DryGallon = Volume.unit(name="dry gallon", symbol="dry-gallon")
DryGallon.equals(4 * DryQuart)

Peck = Volume.unit(name="peck", symbol="pk")
Peck.alias(symbol="pk.")
Peck.equals(2 * DryGallon)

Bushel = Volume.unit(name="bushel", symbol="bu")
Bushel.alias(symbol="bu.")
Bushel.equals(4 * Peck)
conversions.equate(100 * Bushel, 215_042 * Inch**3)

DryBarrel = Volume.unit(name="dry barrel", symbol="dry-barrel")
DryBarrel.equals(7056 * Inch**3)


# Mass
# https://en.wikipedia.org/wiki/United_States_customary_units#Mass_and_weight

# The US uses the avoirdupois system of masses, with some adjustments
Dram = avoirdupois.Dram
Grain = avoirdupois.Grain
Ounce = avoirdupois.Ounce
Pound = avoirdupois.Pound

Hundredweight = Mass.unit("US hundredweight", "cwt")
Hundredweight.alias(symbol="cwt.")
Hundredweight.equals(100 * Pound)
Hundredweight.equals(45.359237 * Kilo * Gram)

Ton = Mass.unit("short ton", "ton")
Ton.equals(20 * Hundredweight)
Ton.equals(907.18474 * Kilo * Gram)

GForce = Acceleration.unit("g-force", "g-force")
# The exact standard gravity keeps compound conversions through pound-force
# consistent with the same acceleration expressed in feet per second squared.
conversions.equate(100_000 * GForce, 980_665 * Meter / Second**2)

PoundForce = Force.unit("pound-force", "lbf")
PoundForce.equals(1 * Pound * GForce)

# https://en.wikipedia.org/wiki/Slug_(unit)
# The mass that one pound-force accelerates at 1 ft/s², which is standard gravity
# in ft/s² times one pound: 9.80665 / 0.3048 = 196133 / 6096
Slug = Mass.unit("slug", "slug")
conversions.equate(6096 * Slug, 196_133 * Pound)

PSI = Unit.derive(PoundForce / Inch**2, "pounds per square inch", "psi")

# Temperature
# https://en.wikipedia.org/wiki/Rankine_scale
# https://en.wikipedia.org/wiki/Fahrenheit

Rankine = Temperature.unit("Rankine", "R")
conversions.equate(9 * Rankine, 5 * Kelvin)

Fahrenheit = Temperature.scale(+459.67 * Rankine, name="fahrenheit", symbol="°F")
Fahrenheit.alias(symbol="degF")
