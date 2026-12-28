"""
Defines the U.S. [apothecaries' system][1] of weights and measures

[1]: https://en.wikipedia.org/wiki/Apothecaries%27_system

The weights divide the troy ounce into 8 drachms of 3 scruples, each of 20 grains.
The fluid measures are the U.S. ones.  The British fluid measures were redefined in
the 19th century and are not included.

`Dram` is another name for `Drachm` in this module.  The registered name "dram"
belongs to the lighter avoirdupois dram.

Examples:

    >>> from measured import Unit
    >>> from measured.apothecaries import Drachm, Ounce, Scruple
    >>> assert 1 * Ounce == 8 * Drachm == 24 * Scruple
    >>> assert Unit.parse("℥") is Ounce

Attributes: Units of mass ("weight")

    Grain (Unit): The same `Grain` as the troy system
    Scruple (Unit): 20 grains, `℈`
    Drachm (Unit): 3 scruples, `ʒ`
    Dram (Unit): Another name for `Drachm`
    Ounce (Unit): The troy `Ounce`, 8 drachms, also `℥`
    Pound (Unit): The troy `Pound`, 12 ounces

Attributes: Fluid measures

    Minim (Unit): The same `Minim` as the U.S. system
    FluidDram (Unit): The same `FluidDram` as the U.S. system
    FluidOunce (Unit): The same `FluidOunce` as the U.S. system
    Pint (Unit): The same `Pint` as the U.S. system
    Gallon (Unit): The same `Gallon` as the U.S. system

"""

from measured import Mass, troy, us

# Weights
# https://en.wikipedia.org/wiki/Apothecaries%27_system#Weight

Grain = troy.Grain

Scruple = Mass.unit("scruple", "℈")
Scruple.equals(20 * Grain)

Drachm = Mass.unit("drachm", "ʒ")
Drachm.equals(3 * Scruple)
Dram = Drachm

Ounce = troy.Ounce
Ounce.alias(symbol="℥")
Ounce.equals(8 * Drachm)

Pound = troy.Pound

# Fluid measures
# https://en.wikipedia.org/wiki/Apothecaries%27_system#Volume

Minim = us.Minim
FluidDram = us.FluidDram
FluidOunce = us.FluidOunce
Pint = us.Pint
Gallon = us.Gallon
