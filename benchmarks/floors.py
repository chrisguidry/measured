"""Throughput relative to the last main revision before exact float readings."""

from typing import NamedTuple

BASELINE = "9ad95a428e3e93839884f13d585fd74a8a72cebf"


class Reference(NamedTuple):
    calls: int
    python315: float
    python311: float


# Median paired throughput ratios of src/measured tree 6afe4b339a33 to
# BASELINE on CPython 3.15.1 and 3.11.13. Keep scalar batches in whole
# cycles of 1,024 input pairs so both workers see the same distribution.
REFERENCES = {
    "construct": Reference(65_536, 1.146, 1.053),
    "equal": Reference(32_768, 6.663, 6.743),
    "equal_length": Reference(8_192, 1.179, 1.132),
    "order_cross": Reference(8_192, 1.998, 2.021),
    "order_temperature": Reference(4_096, 4.882, 4.500),
    "add_int": Reference(8_192, 4.471, 4.613),
    "add_decimal": Reference(8_192, 6.265, 6.202),
    "add_mixed": Reference(8_192, 1.748, 1.691),
    "add_tenths": Reference(8_192, 2.007, 2.192),
    "add_repeating": Reference(8_192, 1.608, 1.655),
    "add_varied": Reference(4_096, 0.452, 0.509),
    "add_cross": Reference(4_096, 0.415, 0.475),
    "multiply_float_int": Reference(32_768, 1.129, 0.961),
    "resistance": Reference(32_768, 1.069, 0.936),
    "convert_varied": Reference(8_192, 0.619, 0.702),
    "convert_tenths": Reference(8_192, 2.191, 2.177),
    "trip_speed": Reference(4_096, 1.072, 1.078),
    "list_construct_1000": Reference(64, 4.581, 5.688),
    "list_divide_1000": Reference(32, 3.468, 3.600),
    "list_add_1000": Reference(12, 4.232, 5.049),
    "list_convert_1000": Reference(16, 4.913, 6.269),
    "list_add_varied_1000": Reference(6, 0.524, 0.595),
    "list_convert_varied_1000": Reference(8, 0.799, 0.973),
    "list_add_recurring_1000": Reference(12, 2.749, 3.021),
    "list_sum_tenths_fresh_1000": Reference(16, 7.681, 8.747),
    "list_sum_recurring_fresh_1000": Reference(16, 6.912, 6.627),
    "list_sum_varied_fresh_1000": Reference(6, 0.527, 0.630),
}


def floors_for(version: tuple[int, int]) -> dict[str, float]:
    match version:
        case (3, 15):
            return {k: round(v.python315 * 0.78, 3) for k, v in REFERENCES.items()}
        case (3, 11):
            return {k: round(v.python311 * 0.68, 3) for k, v in REFERENCES.items()}
        case major, minor:
            raise ValueError(f"No throughput floors for Python {major}.{minor}")
