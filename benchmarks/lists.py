"""Build and validate one list operation before pyperf starts timing it."""

from collections.abc import Callable, Iterable
from decimal import Decimal
from math import fsum, isclose, ulp
from random import Random
from typing import TYPE_CHECKING, Any, NamedTuple

if TYPE_CHECKING:
    from measured import Quantity, Unit

DEFAULT_LIST_CASES = {
    f"list_{operation}_{size}": (operation, size)
    for size in (10, 1000, 100000)
    for operation in ("construct", "convert", "add", "divide", "sum")
}
FRESH_LIST_CASES = {
    f"list_{operation}_varied_fresh_{size}": (operation, size)
    for size in (10, 1000, 100000)
    for operation in ("convert", "add", "sum")
}
FRESH_LIST_CASES.update(
    {
        "list_add_fresh_1000": ("add", 1000),
        "list_convert_fresh_1000": ("convert", 1000),
        "list_sum_fresh_1000": ("sum", 1000),
        "list_sum_tenths_fresh_1000": ("sum", 1000),
        "list_sum_recurring_fresh_1000": ("sum", 1000),
        "list_sum_short_fresh_1000": ("sum", 1000),
    }
)
PROFILE_CASES = {
    "list_add_integers_1000": ("add", 1000),
    "list_add_decimals_1000": ("add", 1000),
    "list_self_add_1000": ("self_add", 1000),
    "list_add_recurring_1000": ("add", 1000),
    "list_repeat_long_1000": ("add", 1000),
    "list_add_cancel_1000": ("add", 1000),
    "list_add_thousandths_1000": ("add", 1000),
    "list_add_intermittent_1000": ("add", 1000),
    "list_add_tail_1000": ("add", 1000),
    "list_add_dense_1000": ("add", 1000),
    "list_hetero_add_1000": ("self_add", 1000),
    "list_hetero_convert_1000": ("convert", 1000),
    "list_convert_short_1000": ("convert", 1000),
    "list_convert_dyadic_1000": ("convert", 1000),
    "list_convert_repeating_1000": ("convert", 1000),
    "list_convert_scientific_1000": ("convert", 1000),
    "list_convert_offset_1000": ("convert_offset", 1000),
    "list_add_offset_1000": ("add_offset", 1000),
}
LIST_CASES = (
    DEFAULT_LIST_CASES
    | PROFILE_CASES
    | FRESH_LIST_CASES
    | {
        f"list_{operation}_varied_{size}": (operation, size)
        for operation, size in DEFAULT_LIST_CASES.values()
    }
)


def _native(
    operation: str, values: list[Any], others: list[Any], fresh: bool
) -> Callable[[], Any]:
    if fresh:
        match operation:
            case "convert":
                return lambda: [v / 1000 for v in list(values)]
            case "add":
                return lambda: [a + b for a, b in zip(list(values), list(others))]
            case "sum":
                return lambda: sum(list(values))

    match operation:
        case "self_add":
            return lambda: [a + a for a in values]
        case "convert_offset":
            return lambda: [(v - 32) * 5 / 9 for v in values]
        case "add_offset":
            return lambda: [a + (b - 32) * 5 / 9 for a, b in zip(values, others)]
        case "construct":
            return lambda: list(values)
        case "convert":
            return lambda: [v / 1000 for v in values]
        case "add":
            return lambda: [a + b for a, b in zip(values, others)]
        case "divide":
            return lambda: [a / b for a, b in zip(values, others)]
        case "sum":
            return lambda: sum(values)
    raise ValueError(operation)


def _measured(
    operation: str, values: list[Any], others: list[Any], fresh: bool
) -> tuple[Callable[[], Any], "Unit"]:
    from measured.si import Kilo, Meter, Second

    if operation == "construct":
        return lambda: [v * Meter for v in values], Meter

    if fresh:

        def lengths(readings: list[float]) -> list["Quantity"]:
            return [v * Meter for v in readings]

        match operation:
            case "convert":
                km = Kilo * Meter
                return lambda: [d.in_unit(km) for d in lengths(values)], km
            case "add":
                return lambda: [
                    a + b for a, b in zip(lengths(values), lengths(others))
                ], Meter
            case "sum":
                zero = 0.0 * Meter
                return lambda: sum(lengths(values), zero), Meter

    if operation in ("convert_offset", "add_offset"):
        from measured.si import Celsius
        from measured.us import Fahrenheit

        if operation == "convert_offset":
            temperatures = [v * Fahrenheit for v in values]
            return lambda: [v.in_unit(Celsius) for v in temperatures], Celsius
        adjustments = [v * Celsius for v in values]
        temperatures = [v * Fahrenheit for v in others]
        return lambda: [a + b for a, b in zip(adjustments, temperatures)], Celsius

    distances = [v * Meter for v in values]
    match operation:
        case "self_add":
            return lambda: [d + d for d in distances], Meter
        case "convert":
            km = Kilo * Meter
            return lambda: [d.in_unit(km) for d in distances], km
        case "add":
            extra = [v * Meter for v in others]
            return lambda: [a + b for a, b in zip(distances, extra)], Meter
        case "divide":
            durations = [v * Second for v in others]
            return lambda: [d / t for d, t in zip(distances, durations)], Meter / Second
        case "sum":
            zero = 0.0 * Meter
            return lambda: sum(distances, zero), Meter
    raise ValueError(operation)


def _column(
    operation: str, values: list[Any], others: list[Any], fresh: bool
) -> tuple[Callable[[], Any], "Unit"]:
    from measured.si import Kilo, Meter, Second

    if operation == "construct":
        return lambda: values * Meter, Meter

    if fresh:
        match operation:
            case "convert":
                km = Kilo * Meter
                return lambda: (values * Meter).in_unit(km), km
            case "add":
                return lambda: values * Meter + others * Meter, Meter
            case "sum":
                return lambda: (values * Meter).sum(), Meter

    if operation in ("convert_offset", "add_offset"):
        from measured.si import Celsius
        from measured.us import Fahrenheit

        if operation == "convert_offset":
            temperatures = values * Fahrenheit
            return lambda: temperatures.in_unit(Celsius), Celsius
        adjustments, temperatures = values * Celsius, others * Fahrenheit
        return lambda: adjustments + temperatures, Celsius

    distances = values * Meter
    match operation:
        case "self_add":
            return lambda: distances + distances, Meter
        case "convert":
            km = Kilo * Meter
            return lambda: distances.in_unit(km), km
        case "add":
            extra = others * Meter
            return lambda: distances + extra, Meter
        case "divide":
            durations = others * Second
            return lambda: distances / durations, Meter / Second
        case "sum":
            return lambda: distances.sum(), Meter
    raise ValueError(operation)


def _expected(operation: str, left: list[int], right: list[int]) -> Iterable[float]:
    # Keep the original integer tenths so the reference sum never accumulates
    # rounding errors from adding floats.
    match operation:
        case "construct":
            return (v / 10 for v in left)
        case "convert":
            return (v / 10000 for v in left)
        case "add":
            return ((a + b) / 10 for a, b in zip(left, right))
        case "divide":
            return (a / b for a, b in zip(left, right))
        case "sum":
            return [sum(left) / 10]
    raise ValueError(operation)


class _Inputs(NamedTuple):
    values: list[Any]
    others: list[Any]
    expected: Iterable[float | Decimal]
    abs_tol: float = 0.0


def _tenths(operation: str, size: int, rng: Random) -> _Inputs:
    left = [rng.randrange(1, 1000) for _ in range(size)]
    right = (
        [rng.randrange(1, 1000) for _ in range(size)]
        if operation in ("add", "divide")
        else []
    )
    values = [v / 10 for v in left]
    others = [v / 10 for v in right]
    return _Inputs(values, others, _expected(operation, left, right))


def _varied(operation: str, size: int, rng: Random) -> _Inputs:
    values = [rng.uniform(-100, 100) for _ in range(size)]
    match operation:
        case "construct":
            return _Inputs(values, [], values.copy())
        case "convert":
            return _Inputs(values, [], (v * 0.001 for v in values))
        case "add":
            extra = [rng.uniform(-100, 100) for _ in range(size)]
            expected = (fsum(pair) for pair in zip(values, extra))
            # Opposite signs can cancel. Allow one float step per input
            # at the largest reading, even when the result is near zero.
            return _Inputs(values, extra, expected, 2 * ulp(100.0))
        case "divide":
            durations = [rng.uniform(0.1, 100) for _ in range(size)]
            speeds = (float(Decimal(a) / Decimal(b)) for a, b in zip(values, durations))
            return _Inputs(values, durations, speeds)
        case "sum":
            return _Inputs(values, [], [fsum(values)], size * ulp(100.0))
    raise ValueError(operation)


def _inputs(name: str, operation: str, size: int) -> _Inputs:
    rng = Random(729)
    if "_varied_" in name:
        return _varied(operation, size, rng)
    if operation in ("convert_offset", "add_offset"):
        return _temperature_inputs(name, size, rng)
    if name in PROFILE_CASES:
        if name.startswith("list_convert_"):
            return _conversion_inputs(name, size, rng)
        return _profile(name, size, rng)
    if operation == "sum" and name in FRESH_LIST_CASES:
        match name:
            case "list_sum_tenths_fresh_1000":
                counts, scale = [rng.randrange(-999, 999) for _ in range(size)], 10
            case "list_sum_recurring_fresh_1000":
                counts, scale = [rng.randrange(1, 1000) for _ in range(size)], 7
            case "list_sum_short_fresh_1000":
                counts, scale = (
                    [rng.randrange(-100000, 100000) for _ in range(size)],
                    1000,
                )
            case _:
                return _tenths(operation, size, rng)
        return _Inputs(
            [n / scale for n in counts], [], [sum(counts) / scale], size * ulp(100.0)
        )
    return _tenths(operation, size, rng)


def _temperature_inputs(name: str, size: int, rng: Random) -> _Inputs:
    temps = [rng.uniform(-100, 100) for _ in range(size)]
    celsius = ((t - 32) / 1.8 for t in temps)
    if name == "list_convert_offset_1000":
        return _Inputs(temps, [], celsius, 2 * ulp(100.0))
    extra = [rng.uniform(-100, 100) for _ in range(size)]
    return _Inputs(
        extra, temps, (a + b for a, b in zip(extra, celsius)), 4 * ulp(100.0)
    )


def _conversion_inputs(name: str, size: int, rng: Random) -> _Inputs:
    match name:
        case "list_convert_short_1000":
            counts = [rng.randrange(-(10**7), 10**7) for _ in range(size)]
            return _Inputs([v / 1000 for v in counts], [], (v / 10**6 for v in counts))
        case "list_convert_dyadic_1000":
            counts = [rng.randrange(-(10**8), 10**8) for _ in range(size)]
            return _Inputs(
                [v / 2**25 for v in counts], [], (v / (2**25 * 1000) for v in counts)
            )
        case "list_convert_repeating_1000":
            fractions = [
                (rng.randrange(-10000, 10000), rng.randrange(2, 3000))
                for _ in range(size)
            ]
            return _Inputs(
                [a / b for a, b in fractions],
                [],
                (a / (b * 1000) for a, b in fractions),
            )
        case "list_convert_scientific_1000":
            values = [rng.uniform(-1e-10, 1e-10) for _ in range(size)]
            return _Inputs(values, [], (v * 0.001 for v in values))
        case _:
            raise ValueError(name)


def _profile(name: str, size: int, rng: Random) -> _Inputs:
    match name:
        case "list_add_integers_1000":
            return _Inputs(
                list(range(size)),
                list(range(10, size + 10)),
                (2 * i + 10 for i in range(size)),
            )
        case "list_add_decimals_1000":
            return _Inputs(
                [Decimal("1.25")] * size,
                [Decimal("2.75")] * size,
                [Decimal("4.00")] * size,
            )
        case "list_hetero_add_1000" | "list_hetero_convert_1000":
            mixed = [0.2, Decimal("3.1"), 2, 1.25] * (size // 4)
            if name == "list_hetero_add_1000":
                return _Inputs(mixed, [], [0.4, Decimal("6.2"), 4, 2.5] * (size // 4))
            return _Inputs(
                mixed, [], [0.0002, Decimal("0.0031"), 0.002, 0.00125] * (size // 4)
            )
        case "list_add_thousandths_1000":
            first = [rng.randrange(-(10**7), 10**7) for _ in range(size)]
            second = [rng.randrange(-(10**7), 10**7) for _ in range(size)]
            return _Inputs(
                [v / 1000 for v in first],
                [v / 1000 for v in second],
                ((a + b) / 1000 for a, b in zip(first, second)),
                2 * ulp(10000.0),
            )
        case "list_add_recurring_1000":
            thirds = [rng.randrange(1, 1000) for _ in range(size)]
            sevenths = [rng.randrange(1, 1000) for _ in range(size)]
            return _Inputs(
                [v / 3 for v in thirds],
                [v / 7 for v in sevenths],
                ((a * 7 + b * 3) / 21 for a, b in zip(thirds, sevenths)),
            )
        case "list_add_tail_1000":
            # The initial 128 readings repeat before the fractions change.
            return _Inputs(
                [0.1] * 128 + [1 / 3] * (size - 128),
                [0.3] * 128 + [1 / 7] * (size - 128),
                [0.4] * 128 + [10 / 21] * (size - 128),
            )
        case "list_add_dense_1000":
            return _Inputs([0.1] * size, [0.3] * size, [0.4] * size)

    values = [rng.uniform(-100, 100) for _ in range(size)]
    match name:
        case "list_self_add_1000":
            return _Inputs(values, [], (2 * v for v in values))
        case "list_add_cancel_1000":
            return _Inputs(values, [-v for v in values], [0.0] * size)
        case "list_repeat_long_1000":
            left, right = values[:10] * (size // 10), values[-10:] * (size // 10)
        case "list_add_intermittent_1000":
            half = (size - 8) // 2
            left = [0.1] * 8 + values[:half] * 2
            right = [0.2] * 8 + values[-half:] * 2
        case _:
            raise ValueError(name)
    return _Inputs(
        left, right, (fsum(pair) for pair in zip(left, right)), 2 * ulp(100.0)
    )


def list_workload(library: str, name: str) -> Callable[[], object]:
    operation, size = LIST_CASES[name]
    values, others, expected, abs_tol = _inputs(name, operation, size)
    fresh = name in FRESH_LIST_CASES
    if library == "native":
        workload, unit = _native(operation, values, others, fresh), None
    elif library == "measured":
        workload, unit = _measured(operation, values, others, fresh)
    elif library == "column":
        workload, unit = _column(operation, values, others, fresh)
    else:
        raise ValueError(f"{library} does not support list workloads")

    results = [workload()] if operation == "sum" else workload()
    for i, (result, target) in enumerate(zip(results, expected, strict=True)):
        if unit is not None:
            if result.unit != unit:
                raise ValueError(f"{name}[{i}] returned {result.unit}, expected {unit}")
            result = result.magnitude
        if isinstance(target, Decimal) and not isinstance(result, Decimal):
            raise ValueError(f"{library} {name}[{i}] lost the Decimal reading")
        if not isclose(result, target, rel_tol=1e-12, abs_tol=abs_tol):
            raise ValueError(
                f"{library} {name}[{i}] returned {result}, expected {target}"
            )
    return workload
