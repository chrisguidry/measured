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
LIST_CASES = (
    DEFAULT_LIST_CASES
    | FRESH_LIST_CASES
    | {
        f"list_{operation}_varied_{size}": (operation, size)
        for operation, size in DEFAULT_LIST_CASES.values()
    }
)


def _native(
    operation: str, values: list[float], others: list[float], fresh: bool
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
    operation: str, values: list[float], others: list[float], fresh: bool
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

    distances = [v * Meter for v in values]
    match operation:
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
    operation: str, values: list[float], others: list[float], fresh: bool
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

    distances = values * Meter
    match operation:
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
    values: list[float]
    others: list[float]
    expected: Iterable[float]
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


def list_workload(library: str, name: str) -> Callable[[], object]:
    operation, size = LIST_CASES[name]
    inputs = _tenths if name in DEFAULT_LIST_CASES else _varied
    values, others, expected, abs_tol = inputs(operation, size, Random(729))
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
        if not isclose(result, target, rel_tol=1e-12, abs_tol=abs_tol):
            raise ValueError(
                f"{library} {name}[{i}] returned {result}, expected {target}"
            )
    return workload
