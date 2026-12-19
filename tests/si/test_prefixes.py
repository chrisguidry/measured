import subprocess
import sys

import pytest

from measured import Quantity
from measured.si import Meter


@pytest.mark.parametrize(
    "symbol, power, scale",
    [
        ("dm", 1, 0.1),
        ("dam", 1, 10),
        ("dm⁻²", -2, 100),
        ("dam⁻²", -2, 0.01),
    ],
)
def test_deca_and_deci_apply_before_powers(
    symbol: str, power: int, scale: float
) -> None:
    reading = Quantity.parse(f"1 {symbol}")
    assert reading.in_unit(Meter**power).magnitude == scale
    assert str(reading.unit) == symbol


def test_si_names_prefixes_created_before_import() -> None:
    script = """
from measured import Prefix
tenth = Prefix(10, -1)
ten = Prefix(10, 1)
from measured.si import Deca, Deci

assert Prefix.resolve_symbol("d") is tenth is Deci
assert Prefix.resolve_symbol("da") is ten is Deca
"""
    subprocess.run([sys.executable, "-c", script], check=True, timeout=10)


def test_importing_si_updates_an_older_pickled_deca_symbol() -> None:
    script = """
import pickle
from measured import Prefix

class SavedDeca:
    def __reduce__(self):
        return Prefix, (10, 1), (None, {"name": "deca", "symbol": "d"})

ten = pickle.loads(pickle.dumps(SavedDeca()))
assert ten.symbol == "d"
from measured.si import Deca, Deci

assert ten is Deca
assert Deca.symbol == "da"
assert Prefix.resolve_symbol("da") is Deca
assert Prefix.resolve_symbol("d") is Deci
"""
    subprocess.run([sys.executable, "-c", script], check=True, timeout=10)
