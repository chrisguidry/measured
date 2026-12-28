"""
Defines common non-SI [units of pressure][1] and their conversions to SI

[1]: https://en.wikipedia.org/wiki/Pressure#Units

The torr and the millimeter of mercury differ by less than one part in a million, but
they are not the same unit: the torr is a fraction of the standard atmosphere, and
the millimeter of mercury is the weight of a column of mercury.

Examples:

    >>> from measured import Unit
    >>> from measured.pressure import Atmosphere, Torr
    >>> assert 1 * Atmosphere == 760 * Torr
    >>> str(1013 * Unit.parse("mbar"))
    '1013 mbar'

Attributes: Units of pressure

    Bar (Unit): 100,000 pascals
    Atmosphere (Unit): The standard atmosphere, 101,325 pascals
    Torr (Unit): 1/760 atmosphere
    MillimeterOfMercury (Unit): The conventional millimeter of mercury,
        133.322387415 pascals
    InchOfMercury (Unit): 25.4 millimeters of mercury

"""

from . import Pressure, conversions
from .si import Pascal

# https://en.wikipedia.org/wiki/Bar_(unit)

Bar = Pressure.unit("bar", "bar")
Bar.equals(100_000 * Pascal)

# https://en.wikipedia.org/wiki/Standard_atmosphere_(unit)

Atmosphere = Pressure.unit("atmosphere", "atm")
Atmosphere.equals(101_325 * Pascal)

# https://en.wikipedia.org/wiki/Torr

Torr = Pressure.unit("torr", "Torr")
conversions.equate(760 * Torr, 101_325 * Pascal)

# https://en.wikipedia.org/wiki/Millimetre_of_mercury
# 1 mm of mercury of density 13595.1 kg/m³ under standard gravity, 9.80665 m/s²

MillimeterOfMercury = Pressure.unit("millimeter of mercury", "mmHg")
conversions.equate(1_000_000_000 * MillimeterOfMercury, 133_322_387_415 * Pascal)

# https://en.wikipedia.org/wiki/Inch_of_mercury
# An inch is exactly 25.4 millimeters

InchOfMercury = Pressure.unit("inch of mercury", "inHg")
conversions.equate(10 * InchOfMercury, 254 * MillimeterOfMercury)
