"""
Defines the [traditional Japanese units][1] (shakkanhō), using the exact legal
definitions of 1891, and their conversions to SI

[1]: https://en.wikipedia.org/wiki/Japanese_units_of_measurement

Each unit is named by its kanji, and its romanized spellings are aliases, with or
without the macron. `Shō` and `Sho` are the same unit as `升`, and `升`, `shō`, and
`sho` all parse.

Unit names and symbols are unique across `measured`, but Japanese reuses some of
them for different dimensions. The best-known use has the bare kanji, and the
others are qualified, as in `Area勺` and `Mass毛`. Where only the romanization is
shared, only the romanization is qualified, as in `AreaJō` for `畳`. Qualified units
parse with a hyphen, as in `area-勺`, `area-shaku`, or `area-jo`.

The cloth measure _kujirajaku_ and other trade and regional variants are not
included.

Examples:

    >>> from measured import Unit
    >>> from measured.japanese import Sho, 升, 合
    >>> assert Sho is 升
    >>> assert 1 * 升 == 10 * 合
    >>> assert Unit.parse("sho") is Unit.parse("升")
    >>> assert Unit.parse("area-jo") is Unit.parse("畳")
    >>> str(3 * Sho)
    '3 升'

Attributes: Units of length

    毛 (Unit): Mō, 1/10 rin
    厘 (Unit): Rin, 1/10 bu
    分 (Unit): Bu, 1/10 sun.  It parses as `length-bu`, because `bu` is the bushel.
    寸 (Unit): Sun, 1/10 shaku
    尺 (Unit): Shaku, 10/33 meters
    間 (Unit): Ken, 6 shaku
    尋 (Unit): Hiro, 6 shaku, used for depth
    丈 (Unit): Jō, 10 shaku
    町 (Unit): Chō, 60 ken
    里 (Unit): Ri, 36 chō

Attributes: Units of area

    Area勺 (Unit): AreaShaku, 1/100 tsubo
    Area合 (Unit): AreaGō, 1/10 tsubo
    畳 (Unit): AreaJō, the tatami mat, 1/2 tsubo
    坪 (Unit): Tsubo, 36 square shaku
    歩 (Unit): AreaBu, 1 tsubo, the agricultural name
    畝 (Unit): Se, 30 tsubo
    段 (Unit): Tan, 10 se
    町歩 (Unit): Chōbu, 10 tan

Attributes: Units of volume

    才 (Unit): Sai, 1/1000 shō
    勺 (Unit): VolumeShaku, 1/100 shō
    合 (Unit): Gō, 1/10 shō
    升 (Unit): Shō, 2401/1331 liters
    斗 (Unit): To, 10 shō
    石 (Unit): Koku, 10 to

Attributes: Units of mass

    Mass毛 (Unit): MassMō, 1/1000 momme
    Mass厘 (Unit): MassRin, 1/100 momme
    Mass分 (Unit): Fun, 1/10 momme
    匁 (Unit): Momme, 1/1000 kan
    百目 (Unit): Hyakume, 100 momme
    斤 (Unit): Kin, 160 momme
    貫 (Unit): Kan, 15/4 kilograms
    丸 (Unit): Maru, 8 kan
    担 (Unit): MassTan, 16 kan

"""

from . import Area, Length, Mass, Volume, conversions
from .si import Kilogram, Meter

# Length
# https://en.wikipedia.org/wiki/Japanese_units_of_measurement#Length

尺 = Length.unit(name="尺", symbol="尺")
尺.alias(name="shaku")
conversions.equate(33 * 尺, 10 * Meter)
Shaku = 尺

寸 = Length.unit(name="寸", symbol="寸")
寸.alias(name="sun")
conversions.equate(10 * 寸, 1 * 尺)
Sun = 寸

分 = Length.unit(name="分", symbol="分")
# "bu" is the bushel.
分.alias(name="length bu", symbol="length-bu")
conversions.equate(10 * 分, 1 * 寸)
Bu = 分

厘 = Length.unit(name="厘", symbol="厘")
厘.alias(name="rin")
conversions.equate(10 * 厘, 1 * 分)
Rin = 厘

毛 = Length.unit(name="毛", symbol="毛")
毛.alias(name="mō")
毛.alias(name="mo")
conversions.equate(10 * 毛, 1 * 厘)
Mō = Mo = 毛

間 = Length.unit(name="間", symbol="間")
間.alias(name="ken")
間.equals(6 * 尺)
Ken = 間

尋 = Length.unit(name="尋", symbol="尋")
尋.alias(name="hiro")
尋.equals(6 * 尺)
Hiro = 尋

丈 = Length.unit(name="丈", symbol="丈")
丈.alias(name="jō")
丈.alias(name="jo")
丈.equals(10 * 尺)
Jō = Jo = 丈

町 = Length.unit(name="町", symbol="町")
町.alias(name="chō")
町.alias(name="cho")
町.equals(60 * 間)
Chō = Cho = 町

里 = Length.unit(name="里", symbol="里")
里.alias(name="ri")
里.equals(36 * 町)
Ri = 里

# Area
# https://en.wikipedia.org/wiki/Japanese_units_of_measurement#Area

坪 = Area.unit(name="坪", symbol="坪")
坪.alias(name="tsubo")
坪.equals(36 * 尺**2)
Tsubo = 坪

Area勺 = Area.unit(name="area 勺", symbol="area-勺")
Area勺.alias(name="area shaku", symbol="area-shaku")
conversions.equate(100 * Area勺, 1 * 坪)
AreaShaku = Area勺

Area合 = Area.unit(name="area 合", symbol="area-合")
Area合.alias(name="area gō", symbol="area-gō")
Area合.alias(name="area go", symbol="area-go")
conversions.equate(10 * Area合, 1 * 坪)
AreaGō = AreaGo = Area合

畳 = Area.unit(name="畳", symbol="畳")
畳.alias(name="area jō", symbol="area-jō")
畳.alias(name="area jo", symbol="area-jo")
conversions.equate(2 * 畳, 1 * 坪)
AreaJō = AreaJo = 畳

歩 = Area.unit(name="歩", symbol="歩")
歩.alias(name="area bu", symbol="area-bu")
歩.equals(1 * 坪)
AreaBu = 歩

畝 = Area.unit(name="畝", symbol="畝")
畝.alias(name="se")
畝.equals(30 * 坪)
Se = 畝

段 = Area.unit(name="段", symbol="段")
段.alias(name="tan")
段.equals(10 * 畝)
Tan = 段

町歩 = Area.unit(name="町歩", symbol="町歩")
町歩.alias(name="chōbu")
町歩.alias(name="chobu")
町歩.equals(10 * 段)
Chōbu = Chobu = 町歩

# Volume
# https://en.wikipedia.org/wiki/Japanese_units_of_measurement#Volume

升 = Volume.unit(name="升", symbol="升")
升.alias(name="shō")
升.alias(name="sho")
conversions.equate(1000 * 升, 64_827 * 寸**3)
Shō = Sho = 升

才 = Volume.unit(name="才", symbol="才")
才.alias(name="sai")
conversions.equate(1000 * 才, 1 * 升)
Sai = 才

勺 = Volume.unit(name="勺", symbol="勺")
勺.alias(name="volume shaku", symbol="volume-shaku")
conversions.equate(100 * 勺, 1 * 升)
VolumeShaku = 勺

合 = Volume.unit(name="合", symbol="合")
合.alias(name="gō")
合.alias(name="go")
conversions.equate(10 * 合, 1 * 升)
Gō = Go = 合

斗 = Volume.unit(name="斗", symbol="斗")
斗.alias(name="to")
斗.equals(10 * 升)
To = 斗

石 = Volume.unit(name="石", symbol="石")
石.alias(name="koku")
石.equals(10 * 斗)
Koku = 石

# Mass
# https://en.wikipedia.org/wiki/Japanese_units_of_measurement#Mass

貫 = Mass.unit(name="貫", symbol="貫")
貫.alias(name="kan")
conversions.equate(4 * 貫, 15 * Kilogram)
Kan = 貫

匁 = Mass.unit(name="匁", symbol="匁")
匁.alias(name="momme")
conversions.equate(1000 * 匁, 1 * 貫)
Momme = 匁

Mass毛 = Mass.unit(name="mass 毛", symbol="mass-毛")
Mass毛.alias(name="mass mō", symbol="mass-mō")
Mass毛.alias(name="mass mo", symbol="mass-mo")
conversions.equate(1000 * Mass毛, 1 * 匁)
MassMō = MassMo = Mass毛

Mass厘 = Mass.unit(name="mass 厘", symbol="mass-厘")
Mass厘.alias(name="mass rin", symbol="mass-rin")
conversions.equate(100 * Mass厘, 1 * 匁)
MassRin = Mass厘

Mass分 = Mass.unit(name="mass 分", symbol="mass-分")
Mass分.alias(name="fun")
conversions.equate(10 * Mass分, 1 * 匁)
Fun = Mass分

百目 = Mass.unit(name="百目", symbol="百目")
百目.alias(name="hyakume")
百目.equals(100 * 匁)
Hyakume = 百目

斤 = Mass.unit(name="斤", symbol="斤")
# Without the symbol, "kin" would parse as a thousand inches.
斤.alias(name="kin", symbol="kin")
斤.equals(160 * 匁)
Kin = 斤

丸 = Mass.unit(name="丸", symbol="丸")
丸.alias(name="maru")
丸.equals(8 * 貫)
Maru = 丸

担 = Mass.unit(name="担", symbol="担")
担.alias(name="mass tan", symbol="mass-tan")
担.equals(16 * 貫)
MassTan = 担
