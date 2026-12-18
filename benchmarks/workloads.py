"""Warm scalar operations with one untimed correctness check per operation."""

from collections.abc import Callable
from decimal import Decimal
from importlib import import_module
from itertools import cycle
from math import isclose
from random import Random
from typing import Any

Workload = Callable[[], object]


def _constructors(library: str) -> tuple[Callable[..., Any], Callable[[str], Any]]:
    if library == "native":
        return (lambda value, unit: value), (lambda symbol: 1)
    if library == "measured":
        from measured import Quantity
        from measured.si import Ampere, Centi, Hour, Kilo, Meter, Ohm, Second, Volt

        units = {
            "m": Meter,
            "cm": Centi * Meter,
            "km": Kilo * Meter,
            "s": Second,
            "hour": Hour,
            "V": Volt,
            "A": Ampere,
            "ohm": Ohm,
        }
        return Quantity, units.__getitem__
    if library == "pint":
        registry = import_module("pint").UnitRegistry()
        return registry.Quantity, registry.Unit
    if library == "unyt":
        unyt = import_module("unyt")
        return unyt.unyt_quantity, unyt.Unit
    if library == "astropy":
        astropy = import_module("astropy.units")
        return astropy.Quantity, astropy.Unit
    raise ValueError(f"Unknown library {library!r}")


def _check(
    library: str, name: str, result: Any, expected: float | Decimal, unit: Any
) -> None:
    if isinstance(expected, bool):
        if result is not expected:
            raise ValueError(f"{library} {name} returned {result}, expected {expected}")
        return

    # Division can produce V/A even in libraries where ohms are a separate unit.
    if library == "native":
        magnitude = result
    else:
        if name == "resistance":
            result = result.in_unit(unit) if library == "measured" else result.to(unit)
        actual = result.unit if library in ("measured", "astropy") else result.units
        if actual != unit:
            raise ValueError(f"{library} {name} returned {actual}, expected {unit}")
        magnitude = (
            result.magnitude if library in ("measured", "pint") else result.value
        )
    if isinstance(expected, Decimal):
        correct = isinstance(magnitude, Decimal) and magnitude == expected
    else:
        correct = isclose(magnitude, expected, rel_tol=1e-12)
    if not correct:
        raise ValueError(f"{library} {name} returned {magnitude}, expected {expected}")


def _addition(
    library: str,
    name: str,
    quantity: Callable[..., Any],
    meter: Any,
    values: list[tuple[float, float]],
) -> Workload:
    pairs = cycle((quantity(a, meter), quantity(b, meter)) for a, b in values)

    def operation() -> Any:
        a, b = next(pairs)
        return a + b

    # Fill cycle's cache before timing. Checking the last pair leaves the
    # first pair ready for the first timed call.
    for _ in range(len(values) - 1):
        next(pairs)
    _check(library, name, operation(), sum(values[-1]), meter)
    return operation


def workloads(library: str) -> dict[str, Workload]:
    quantity, unit = _constructors(library)
    if library == "measured":
        # Register all conversions before warming any caches.
        from measured import One
        from measured.astronomical import JulianYear
        from measured.us import Ounce, Ton

    m, cm, km = unit("m"), unit("cm"), unit("km")
    s, ampere, ohm = unit("s"), unit("A"), unit("ohm")
    mps, kph = m / s, km / unit("hour")
    value = 1.25
    length = quantity(value, m)
    equal_length = quantity(value, m)
    extra = quantity(2.75, m)
    short = quantity(27.5, cm)
    resistance = quantity(5.0, ohm)
    equal_resistance = quantity(5.0, ohm)
    voltage = quantity(12.5, unit("V"))
    current = quantity(2.5, ampere)
    distance = quantity(value, km)
    last_leg = quantity(250.5, m)
    duration = quantity(90.5, s)
    speed = quantity(72.9, kph)

    cases: dict[str, Workload] = {}

    def add(
        name: str, operation: Workload, expected: float | Decimal, unit: Any = None
    ) -> None:
        _check(library, name, operation(), expected, unit)
        cases[name] = operation

    if library == "native":
        add("construct", lambda: float(value), value, m)
    else:
        add("construct", lambda: quantity(value, m), value, m)

    add("equal", lambda: bool(length == equal_length), True)
    add("equal_ohm", lambda: bool(resistance == equal_resistance), True)
    add("add_same", lambda: length + extra, 4.0, m)
    if library == "native":
        add("add_mixed", lambda: length + short / 100, 1.525, m)
    else:
        add("add_mixed", lambda: length + short, 1.525, m)
    add("resistance", lambda: voltage / current, 5.0, ohm)

    # Keep the public conversion calls in the timed expressions. An adapter
    # adds a Python call that can dominate the cheapest operations.
    if library == "native":
        add("convert_length", lambda: distance * 1000, 1250.0, m)
        add("convert_speed", lambda: speed / 3.6, 20.25, mps)
        add(
            "trip_speed",
            lambda: (distance + last_leg / 1000) / duration * 3600,
            1500.5 / 90.5 * 3.6,
            kph,
        )
    elif library == "measured":
        add("convert_length", lambda: distance.in_unit(m), 1250.0, m)
        add("convert_speed", lambda: speed.in_unit(mps), 20.25, mps)
        add(
            "trip_speed",
            lambda: ((distance + last_leg) / duration).in_unit(kph),
            1500.5 / 90.5 * 3.6,
            kph,
        )
    else:
        add("convert_length", lambda: distance.to(m), 1250.0, m)
        add("convert_speed", lambda: speed.to(mps), 20.25, mps)
        add(
            "trip_speed",
            lambda: ((distance + last_leg) / duration).to(kph),
            1500.5 / 90.5 * 3.6,
            kph,
        )

    if library in ("native", "measured"):
        a, b = quantity(1250, m), quantity(2750, m)
        add("add_int", lambda: a + b, 4000, m)
        x, y = quantity(Decimal("1.25"), m), quantity(Decimal("2.75"), m)
        add("add_decimal", lambda: x + y, Decimal("4.00"), m)

        rng = Random(729)
        for name, values in {
            "add_varied": [
                (rng.uniform(-10, 10), rng.uniform(-10, 10)) for _ in range(1024)
            ],
            "add_tenths": [
                (rng.randrange(-999, 999) / 10, rng.randrange(-999, 999) / 10)
                for _ in range(1024)
            ],
            "add_repeating": [
                (rng.randrange(1, 1000) / 3, rng.randrange(1, 1000) / 7)
                for _ in range(1024)
            ],
        }.items():
            cases[name] = _addition(library, name, quantity, m, values)

    ratio = 32_000 * 31_557_600  # Ounces per US ton × seconds per Julian year.
    if library == "native":
        tons, ounces = 1000.0, 1000.0
        add("complex_ratio", lambda: (tons / ounces) * ratio, ratio, 1)
    elif library == "measured":
        tons = quantity(1000.0, Ton / (s * ampere))
        ounces = quantity(1000.0, Ounce / (JulianYear * ampere))
        add("complex_ratio", lambda: (tons / ounces).in_unit(One), ratio, One)
    return cases
