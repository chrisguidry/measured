"""
Defines the [Avoirdupois system of weights][1] and their conversions to SI

[1]: https://en.wikipedia.org/wiki/Avoirdupois_system

Attributes: Base units

    Pound (Unit): The base unit for the Avoirdupois system

Attributes: Units of mass ("weight")

    Grain (Unit): 1/7000 lb.

    Dram (Unit): 1/256 lb.

    Ounce (Unit): 1/16 lb.

    LongHundredweight (Unit): 112 lb.

    LongTon (Unit): 2240 lb.

"""

from measured import Mass, conversions
from measured.si import Gram

Grain = Mass.unit("grain", "gr")
Grain.alias(symbol="gr.")
conversions.equate(100_000_000 * Grain, 6_479_891 * Gram)

Dram = Mass.unit("dram", "dr")
Dram.alias(symbol="dr.")
conversions.equate(32 * Dram, 875 * Grain)

Ounce = Mass.unit("ounce", "oz")
Ounce.equals(16 * Dram)

Pound = Mass.unit("pound", "lb")
Pound.alias(symbol="lb.")
Pound.equals(16 * Ounce)

LongHundredweight = Mass.unit("long hundredweight", "long-hundredweight")
LongHundredweight.equals(112 * Pound)

LongTon = Mass.unit("long ton", "long-ton")
LongTon.equals(20 * LongHundredweight)
LongTon.equals(2240 * Pound)
