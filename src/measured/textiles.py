"""
Defines the [textile units of linear density][1] and their conversions to SI

[1]: https://en.wikipedia.org/wiki/Units_of_textile_measurement

Both measure how heavy a fiber or yarn is for its length.

Examples:

    >>> from measured import Unit
    >>> from measured.textiles import Denier, Tex
    >>> assert 9 * Denier == 1 * Tex
    >>> assert 10 * Unit.parse("dtex") == 1 * Tex

Attributes: Units of linear density

    Tex (Unit): 1 gram per kilometer
    Denier (Unit): 1 gram per 9 kilometers

"""

from . import Length, Mass, conversions
from .si import Gram, Meter

# https://en.wikipedia.org/wiki/Units_of_textile_measurement#Tex_and_decitex

Tex = (Mass / Length).unit("tex", "tex")
conversions.equate(1000 * Tex, 1 * Gram / Meter)

# https://en.wikipedia.org/wiki/Units_of_textile_measurement#Denier

Denier = (Mass / Length).unit("denier", "den")
conversions.equate(9 * Denier, 1 * Tex)
