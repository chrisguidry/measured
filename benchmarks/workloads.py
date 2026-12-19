"""Warm scalar operations with one untimed correctness check per operation."""

from collections.abc import Callable, Iterator
from decimal import Decimal, localcontext
from importlib import import_module
from itertools import cycle
from math import isclose
from random import Random
from typing import Any, TypeVar

Workload = Callable[[], object]


def _constructors(library: str) -> tuple[Callable[..., Any], Callable[[str], Any]]:
    if library == "native":
        return (lambda value, unit: value), (lambda symbol: 1)
    if library == "measured":
        from measured import Quantity
        from measured.si import (
            Ampere,
            Celsius,
            Centi,
            Hour,
            Kilo,
            Meter,
            Ohm,
            Second,
            Volt,
        )
        from measured.us import Fahrenheit

        units = {
            "m": Meter,
            "C": Celsius,
            "F": Fahrenheit,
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


T = TypeVar("T")


def _cycle_for_check(values: list[T]) -> Iterator[T]:
    # Exhaust the input iterator before timing. Validation consumes the
    # last item of the second cycle and leaves the first ready for timing.
    readings = cycle(values)
    for _ in range(2 * len(values) - 1):
        next(readings)
    return readings


def _addition(
    library: str,
    name: str,
    quantity: Callable[..., Any],
    meter: Any,
    values: list[tuple[float, float]],
) -> Workload:
    pairs = _cycle_for_check(
        [(quantity(a, meter), quantity(b, meter)) for a, b in values]
    )

    def operation() -> Any:
        a, b = next(pairs)
        return a + b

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

        _fixed_readings(library, add, quantity, unit)
        _cross_unit_pairs(library, add, quantity, m, km)
        _varying_readings(library, add, quantity, m, km)

    ratio = 32_000 * 31_557_600  # Ounces per US ton × seconds per Julian year.
    if library == "native":
        tons, ounces = 1000.0, 1000.0
        add("complex_ratio", lambda: (tons / ounces) * ratio, ratio, 1)
    elif library == "measured":
        tons = quantity(1000.0, Ton / (s * ampere))
        ounces = quantity(1000.0, Ounce / (JulianYear * ampere))
        add("complex_ratio", lambda: (tons / ounces).in_unit(One), ratio, One)
    return cases


Register = Callable[[str, Workload, float | Decimal, Any], None]


def _fixed_readings(
    library: str,
    add: Register,
    quantity: Callable[..., Any],
    unit: Callable[[str], Any],
) -> None:
    m, km, s = unit("m"), unit("km"), unit("s")
    length = quantity(1234.5, m)
    equivalent = quantity(1.2345, km)
    meters, kilometer = quantity(1000, m), quantity(1, km)
    distance, duration = quantity(7, m), quantity(3, s)
    temperature = quantity(22.0, unit("C"))
    fahrenheit = quantity(72.3, unit("F"))
    decimal = quantity(Decimal("12.00"), m)
    factor = Decimal("3")
    integer = quantity(12, m)
    int_factor = 3
    add("decimal_multiply", lambda: decimal * factor, Decimal("36"), m)
    add("decimal_divide", lambda: decimal / factor, Decimal("4"), m)
    add("multiply_decimal_int", lambda: decimal * int_factor, Decimal("36.00"), m)
    add("divide_decimal_int", lambda: decimal / int_factor, Decimal("4.00"), m)
    add("multiply_int_decimal", lambda: integer * factor, Decimal("36"), m)
    add("divide_int_decimal", lambda: integer / factor, Decimal("4"), m)
    quarter = Decimal("0.25") if library == "native" else 0.25
    three_meters = quantity(factor, m)
    quarter_meter = quantity(quarter, m)
    # Checking 1/12 sets Inexact and Rounded even when timing an unrelated case.
    with localcontext():
        add(
            "multiply_decimal_float", lambda: three_meters * quarter, Decimal("0.75"), m
        )
        add("divide_decimal_float", lambda: three_meters / quarter, Decimal("12"), m)
        add(
            "multiply_float_decimal", lambda: quarter_meter * factor, Decimal("0.75"), m
        )
        add("divide_float_decimal", lambda: quarter_meter / factor, Decimal(1) / 12, m)
    add("multiply", lambda: length * equivalent, 1523.99025, m * km)
    add("multiply_unit", lambda: length * s, 1234.5, m * s)
    add("divide_unit", lambda: length / s, 1234.5, m / s)
    add("multiply_scalar", lambda: length * 2.5, 3086.25, m)
    add("divide_scalar", lambda: length / 2.5, 493.8, m)
    add("multiply_int", lambda: distance * duration, 21, m * s)
    add("divide_int", lambda: distance / duration, 7 / 3, m / s)
    add("multiply_int_float", lambda: distance * equivalent, 8.6415, m * km)
    add("divide_int_float", lambda: distance / equivalent, 7 / 1.2345, m / km)
    add("multiply_float_int", lambda: length * duration, 3703.5, m * s)
    add("divide_float_int", lambda: length / duration, 411.5, m / s)
    add("add_float_int", lambda: length + meters, 2234.5, m)
    add("order_mixed", lambda: length < decimal, False, None)

    if library == "native":
        add("equal_length", lambda: length == equivalent * 1000, True, None)
        add("equal_reverse", lambda: equivalent * 1000 == length, True, None)
        add("equal_int_length", lambda: meters == kilometer * 1000, True, None)
        add("equal_float_int", lambda: meters == equivalent * 1000, False, None)
        add(
            "order_temperature", lambda: temperature * 1.8 + 32 < fahrenheit, True, None
        )
        add("add_int_cross", lambda: meters + kilometer * 1000, 2000, m)
        add("add_int_float_cross", lambda: meters + equivalent * 1000, 2234.5, m)
        add("convert_int", lambda: meters / 1000, 1, km)
        add("scalar_fresh_same", lambda: float(1.25) + float(2.75), 4, m)
        add("scalar_fresh_mixed", lambda: float(1.25) + float(2.75) * 1000, 2751.25, m)
        add(
            "scalar_fresh_compare", lambda: float(1.25) < float(2.75) * 1000, True, None
        )
    else:
        add("equal_length", lambda: length == equivalent, True, None)
        add("equal_reverse", lambda: equivalent == length, True, None)
        add("equal_int_length", lambda: meters == kilometer, True, None)
        add("equal_float_int", lambda: meters == equivalent, False, None)
        add("order_temperature", lambda: temperature < fahrenheit, True, None)
        add("add_int_cross", lambda: meters + kilometer, 2000, m)
        add("add_int_float_cross", lambda: meters + equivalent, 2234.5, m)
        add("convert_int", lambda: meters.in_unit(km), 1, km)
        add("scalar_fresh_same", lambda: (1.25 * m) + (2.75 * m), 4, m)
        add("scalar_fresh_mixed", lambda: (1.25 * m) + (2.75 * km), 2751.25, m)
        add("scalar_fresh_compare", lambda: (1.25 * m) < (2.75 * km), True, None)


def _cross_unit_pairs(
    library: str, add: Register, quantity: Callable[..., Any], m: Any, km: Any
) -> None:
    rng = Random(719)
    pairs = [(rng.uniform(-10, 10), rng.uniform(-10, 10)) for _ in range(1024)]
    lengths = [(quantity(x, m), quantity(y, km)) for x, y in pairs]
    sums = _cycle_for_check(lengths)
    comparisons = _cycle_for_check(lengths)
    if library == "native":

        def add_cross() -> Any:
            x, y = next(sums)
            return x + y * 1000

        def order_cross() -> bool:
            x, y = next(comparisons)
            return x < y * 1000
    else:

        def add_cross() -> Any:
            x, y = next(sums)
            return x + y

        def order_cross() -> bool:
            x, y = next(comparisons)
            return x < y

    a, b = pairs[-1]
    add("add_cross", add_cross, a + b * 1000, m)
    add("order_cross", order_cross, a < b * 1000, None)


def _varying_readings(
    library: str, add: Register, quantity: Callable[..., Any], m: Any, km: Any
) -> None:
    rng = Random(729)
    varied = [rng.uniform(-100, 100) for _ in range(1024)]
    tenths = [rng.randrange(-999, 999) / 10 for _ in range(1024)]
    for name, values in (("convert_varied", varied), ("convert_tenths", tenths)):
        readings = _cycle_for_check([quantity(v, m) for v in values])
        if library == "native":
            add(
                name,
                lambda readings=readings: next(readings) / 1000,
                values[-1] / 1000,
                km,
            )
        else:
            add(
                name,
                lambda readings=readings: next(readings).in_unit(km),
                values[-1] / 1000,
                km,
            )

    _fresh_readings(library, add, m, km)


def _fresh_readings(library: str, add: Register, m: Any, km: Any) -> None:
    def fresh_add(values: list[tuple[float, float]]) -> Workload:
        inputs = _cycle_for_check(values)
        if library == "native":

            def operation() -> Any:
                x, y = next(inputs)
                return float(x) + float(y)
        else:

            def operation() -> Any:
                x, y = next(inputs)
                return x * m + y * m

        return operation

    rng = Random(729)
    varied = [rng.uniform(-100, 100) for _ in range(1024)]
    readings = _cycle_for_check(varied)
    if library == "native":
        add(
            "scalar_fresh_convert",
            lambda: float(next(readings)) / 1000,
            varied[-1] / 1000,
            km,
        )
    else:
        add(
            "scalar_fresh_convert",
            lambda: (next(readings) * m).in_unit(km),
            varied[-1] / 1000,
            km,
        )
    fresh_varied = [(rng.uniform(-10, 10), rng.uniform(-10, 10)) for _ in range(1024)]
    fresh_tenths = [
        (rng.randint(-999, 999) / 10, rng.randint(-999, 999) / 10) for _ in range(1024)
    ]
    for name, inputs in (
        ("scalar_fresh_varied", fresh_varied),
        ("scalar_fresh_tenths", fresh_tenths),
    ):
        add(name, fresh_add(inputs), sum(inputs[-1]), m)
