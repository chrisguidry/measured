"""Build and validate one list operation before pyperf starts timing it."""

from collections.abc import Callable, Iterable
from math import isclose
from random import Random
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from measured import Unit

LIST_CASES = {
    f"list_{operation}_{size}": (operation, size)
    for size in (10, 1000, 100000)
    for operation in ("construct", "convert", "add", "divide", "sum")
}


def _native(
    operation: str, values: list[float], others: list[float]
) -> Callable[[], Any]:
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
    operation: str, values: list[float], others: list[float]
) -> tuple[Callable[[], Any], "Unit"]:
    from measured.si import Kilo, Meter, Second

    if operation == "construct":
        return lambda: [v * Meter for v in values], Meter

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
    operation: str, values: list[float], others: list[float]
) -> tuple[Callable[[], Any], "Unit"]:
    from measured.si import Kilo, Meter, Second

    if operation == "construct":
        return lambda: values * Meter, Meter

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


def list_workload(library: str, name: str) -> Callable[[], object]:
    operation, size = LIST_CASES[name]
    rng = Random(729)
    left = [rng.randrange(1, 1000) for _ in range(size)]
    right = (
        [rng.randrange(1, 1000) for _ in range(size)]
        if operation in ("add", "divide")
        else []
    )
    values = [v / 10 for v in left]
    others = [v / 10 for v in right]
    if library == "native":
        workload, unit = _native(operation, values, others), None
    elif library == "measured":
        workload, unit = _measured(operation, values, others)
    elif library == "column":
        workload, unit = _column(operation, values, others)
    else:
        raise ValueError(f"{library} does not support list workloads")

    results = [workload()] if operation == "sum" else workload()
    expected = _expected(operation, left, right)
    for i, (result, target) in enumerate(zip(results, expected, strict=True)):
        if unit is not None:
            if result.unit != unit:
                raise ValueError(f"{name}[{i}] returned {result.unit}, expected {unit}")
            result = result.magnitude
        if not isclose(result, target, rel_tol=1e-12):
            raise ValueError(
                f"{library} {name}[{i}] returned {result}, expected {target}"
            )
    return workload
