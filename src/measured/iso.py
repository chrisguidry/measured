from measured import Length, conversions
from measured.si import Hertz, Meter

# ISO 2848:1984 - Building construction — Modular coordination — Principles and rules
# https://www.iso.org/standard/7846.html

BasicModule = Length.unit("basic module", "basic-module")
conversions.equate(10 * BasicModule, 1 * Meter)

MetricInch = Length.unit("metric inch", "metric-inch")
conversions.equate(4 * MetricInch, 1 * BasicModule)

MetricFoot = Length.unit("metric foot", "metric-foot")
MetricFoot.equals(3 * BasicModule)


# ISO 16:1975 Acoustics, Standard tuning frequency (Standard musical pitch)
# http://www.iso.org/iso/iso_catalogue/catalogue_tc/catalogue_detail.htm?csnumber=3601

A440 = 440 * Hertz
