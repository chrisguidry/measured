from typing import cast

import pytest

from benchmarks.workloads import workloads
from measured import Quantity
from measured.si import Meter


def test_native_and_measured_validate_the_same_operations() -> None:
    native = workloads("native")
    measured = workloads("measured")

    assert native
    assert measured.keys() == native.keys()


@pytest.mark.parametrize(
    "case, first, second, last",
    [
        ("add_varied", 0.57041628065525, -0.5065185316271892, -0.33977469223203993),
        ("add_tenths", -108.5, -9.6, 103.6),
        ("add_repeating", 411, 40 / 3 + 253 / 7, 596 / 3 + 852 / 7),
    ],
)
def test_addition_cycles_through_the_same_pairs(
    case: str, first: float, second: float, last: float
) -> None:
    native = workloads("native")[case]
    measured = workloads("measured")[case]

    sums = [native() for _ in range(1025)]
    lengths = [cast(Quantity, measured()) for _ in range(1025)]

    assert sums[:2] == pytest.approx([first, second])
    assert sums[-2:] == pytest.approx([last, first])
    assert [length.magnitude for length in lengths] == pytest.approx(sums, rel=1e-12)
    assert all(length.unit == Meter for length in lengths)
