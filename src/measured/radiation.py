"""
Defines the older [units of radioactivity and radiation dose][1] and their
conversions to SI

[1]: https://en.wikipedia.org/wiki/Ionizing_radiation#Measurement_and_studies

The rad's symbol is `rd`, and its registered name is "radiation absorbed dose",
because `rad` is the radian.  The roentgen's symbol is spelled out, because `R` is the
degree Rankine.

Examples:

    >>> from measured.radiation import Rad
    >>> from measured.si import Gray
    >>> assert 100 * Rad == 1 * Gray

Attributes: Units of activity

    Curie (Unit): 3.7×10¹⁰ becquerels

Attributes: Units of dose

    Rad (Unit): Absorbed dose, 1/100 gray
    Rem (Unit): Equivalent dose, 1/100 sievert

Attributes: Units of exposure

    Roentgen (Unit): 2.58×10⁻⁴ coulombs per kilogram

"""

from . import Charge, Frequency, Mass, RadioactiveDose, conversions
from .si import Becquerel, Coulomb, Gray, Kilogram, Sievert

# Activity
# https://en.wikipedia.org/wiki/Curie_(unit)

Curie = Frequency.unit("curie", "Ci")
Curie.equals(37_000_000_000 * Becquerel)

# Dose
# https://en.wikipedia.org/wiki/Rad_(radiation_unit)
# NIST SP 811 allows "rd" where "rad" could be confused with the radian.
# https://www.nist.gov/pml/special-publication-811/nist-guide-si-chapter-5-units-outside-si

Rad = RadioactiveDose.unit("radiation absorbed dose", "rd")
conversions.equate(100 * Rad, 1 * Gray)

# https://en.wikipedia.org/wiki/Roentgen_equivalent_man

Rem = RadioactiveDose.unit("rem", "rem")
conversions.equate(100 * Rem, 1 * Sievert)

# Exposure
# https://en.wikipedia.org/wiki/Roentgen_(unit)

Roentgen = (Charge / Mass).unit("roentgen", "roentgen")
conversions.equate(1_000_000 * Roentgen, 258 * Coulomb / Kilogram)
