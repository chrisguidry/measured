import pytest

from measured import Quantity, Unit, japanese


@pytest.mark.parametrize(
    "unit, name, symbol, spellings",
    [
        (japanese.毛, "毛", "毛", ["mō", "mo"]),
        (japanese.厘, "厘", "厘", ["rin"]),
        (japanese.分, "分", "分", ["length-bu"]),
        (japanese.寸, "寸", "寸", ["sun"]),
        (japanese.尺, "尺", "尺", ["shaku"]),
        (japanese.間, "間", "間", ["ken"]),
        (japanese.尋, "尋", "尋", ["hiro"]),
        (japanese.丈, "丈", "丈", ["jō", "jo"]),
        (japanese.町, "町", "町", ["chō", "cho"]),
        (japanese.里, "里", "里", ["ri"]),
        (japanese.Area勺, "area 勺", "area-勺", ["area-shaku"]),
        (japanese.Area合, "area 合", "area-合", ["area-gō", "area-go"]),
        (japanese.畳, "畳", "畳", ["area-jō", "area-jo"]),
        (japanese.坪, "坪", "坪", ["tsubo"]),
        (japanese.歩, "歩", "歩", ["area-bu"]),
        (japanese.畝, "畝", "畝", ["se"]),
        (japanese.段, "段", "段", ["tan"]),
        (japanese.町歩, "町歩", "町歩", ["chōbu", "chobu"]),
        (japanese.才, "才", "才", ["sai"]),
        (japanese.勺, "勺", "勺", ["volume-shaku"]),
        (japanese.合, "合", "合", ["gō", "go"]),
        (japanese.升, "升", "升", ["shō", "sho"]),
        (japanese.斗, "斗", "斗", ["to"]),
        (japanese.石, "石", "石", ["koku"]),
        (japanese.Mass毛, "mass 毛", "mass-毛", ["mass-mō", "mass-mo"]),
        (japanese.Mass厘, "mass 厘", "mass-厘", ["mass-rin"]),
        (japanese.Mass分, "mass 分", "mass-分", ["fun"]),
        (japanese.匁, "匁", "匁", ["momme"]),
        (japanese.百目, "百目", "百目", ["hyakume"]),
        (japanese.斤, "斤", "斤", ["kin"]),
        (japanese.貫, "貫", "貫", ["kan"]),
        (japanese.丸, "丸", "丸", ["maru"]),
        (japanese.担, "担", "担", ["mass-tan"]),
    ],
)
def test_parsing_each_spelling(
    unit: Unit, name: str, symbol: str, spellings: list[str]
) -> None:
    assert unit.name == name
    assert str(5 * unit) == f"5 {symbol}"
    assert Unit.parse(symbol) is unit
    assert set(map(Unit.parse, spellings)) == {unit}


@pytest.mark.parametrize(
    "name, unit",
    [
        ("area shaku", japanese.Area勺),
        ("area gō", japanese.Area合),
        ("area go", japanese.Area合),
        ("area jō", japanese.畳),
        ("area jo", japanese.畳),
        ("area bu", japanese.歩),
        ("length bu", japanese.分),
        ("volume shaku", japanese.勺),
        ("mass mō", japanese.Mass毛),
        ("mass mo", japanese.Mass毛),
        ("mass rin", japanese.Mass厘),
        ("mass tan", japanese.担),
    ],
)
def test_names_with_spaces(name: str, unit: Unit) -> None:
    assert Unit.named(name) is unit


@pytest.mark.parametrize(
    "romanized, kanji",
    [
        (japanese.Mō, japanese.毛),
        (japanese.Mo, japanese.毛),
        (japanese.Rin, japanese.厘),
        (japanese.Bu, japanese.分),
        (japanese.Sun, japanese.寸),
        (japanese.Shaku, japanese.尺),
        (japanese.Ken, japanese.間),
        (japanese.Hiro, japanese.尋),
        (japanese.Jō, japanese.丈),
        (japanese.Jo, japanese.丈),
        (japanese.Chō, japanese.町),
        (japanese.Cho, japanese.町),
        (japanese.Ri, japanese.里),
        (japanese.AreaShaku, japanese.Area勺),
        (japanese.AreaGō, japanese.Area合),
        (japanese.AreaGo, japanese.Area合),
        (japanese.AreaJō, japanese.畳),
        (japanese.AreaJo, japanese.畳),
        (japanese.Tsubo, japanese.坪),
        (japanese.AreaBu, japanese.歩),
        (japanese.Se, japanese.畝),
        (japanese.Tan, japanese.段),
        (japanese.Chōbu, japanese.町歩),
        (japanese.Chobu, japanese.町歩),
        (japanese.Sai, japanese.才),
        (japanese.VolumeShaku, japanese.勺),
        (japanese.Gō, japanese.合),
        (japanese.Go, japanese.合),
        (japanese.Shō, japanese.升),
        (japanese.Sho, japanese.升),
        (japanese.To, japanese.斗),
        (japanese.Koku, japanese.石),
        (japanese.MassMō, japanese.Mass毛),
        (japanese.MassMo, japanese.Mass毛),
        (japanese.MassRin, japanese.Mass厘),
        (japanese.Fun, japanese.Mass分),
        (japanese.Momme, japanese.匁),
        (japanese.Hyakume, japanese.百目),
        (japanese.Kin, japanese.斤),
        (japanese.Kan, japanese.貫),
        (japanese.Maru, japanese.丸),
        (japanese.MassTan, japanese.担),
    ],
)
def test_romanized_attributes(romanized: Unit, kanji: Unit) -> None:
    assert romanized is kanji


def test_parsing_a_quantity() -> None:
    assert Quantity.parse("3 升") == 3 * japanese.升
