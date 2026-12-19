"""Compare the cost of interpreting a float as a rational reading."""

import argparse
import platform
from collections.abc import Callable
from random import Random
from statistics import median
from time import perf_counter_ns
from typing import Any

from benchmarks.throughput import PAIRS, ROOT, git

SOURCE = "src/measured/float_readings.py"
LEGACY_SOURCE = "src/measured/arithmetic.py"
SIZE = 4096
Ratio = tuple[int, int]
Interpret = Callable[[float], Ratio]


def readings(size: int) -> dict[str, list[float]]:
    rng = Random(729)
    fresh = Random(730)
    return {
        "varied": [rng.uniform(-100, 100) for _ in range(size)],
        "fresh": [fresh.uniform(-100, 100) for _ in range(size)],
        "tenths": [rng.randint(-1000, 1000) / 10 for _ in range(size)],
        "sevenths": [rng.randint(-700, 700) / 7 for _ in range(size)],
        "mixed": [
            rng.randint(-10000, 10000) / rng.randint(2, 1000) for _ in range(size)
        ],
        "tiny": [rng.uniform(-1e-10, 1e-10) for _ in range(size)],
    }


def load(revision: str | None = None) -> Interpret:
    # Locate the self-contained module independently in each revision.
    # Importing measured would bind both copies to the same helpers.
    if revision is None:
        path = ROOT / SOURCE
        if not path.is_file():
            path = ROOT / LEGACY_SOURCE
        filename = str(path)
        source = path.read_bytes()
    else:
        found = git("ls-tree", "-r", "--end-of-options", revision, "--", SOURCE)
        filename = f"{revision}:{SOURCE if found else LEGACY_SOURCE}"
        source = git("show", "--end-of-options", filename)
    namespace: dict[str, Any] = {"__name__": "float_readings"}
    exec(compile(source, filename, "exec"), namespace)
    return namespace["_float_ratio"]


def check_ratio(value: float, before: Ratio, after: Ratio) -> None:
    a, b = before
    c, d = after
    if not b or not d or a * d != b * c:
        raise ValueError(f"Reading {value!r} changed from {a}/{b} to {c}/{d}")


def sample(interpret: Interpret, values: list[float]) -> float:
    start = perf_counter_ns()
    for value in values:
        interpret(value)
    return (perf_counter_ns() - start) / len(values)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", default="a082e64", help="Git revision to compare")
    baseline = parser.parse_args().baseline
    before, after = load(baseline), load()
    cases = readings(SIZE)
    for values in cases.values():
        for value in values:
            check_ratio(value, before(value), after(value))

    print(f"Python {platform.python_version()}   {PAIRS} pairs of {SIZE} readings")
    print(f"{'ns/reading':12} {baseline:>12} {'checkout':>12} {'speedup':>10}")
    for name, values in cases.items():
        times: list[tuple[float, float]] = []
        for i in range(PAIRS):
            if i % 2:
                new, old = sample(after, values), sample(before, values)
            else:
                old, new = sample(before, values), sample(after, values)
            times.append((old, new))
        old_ns, new_ns = (median(column) for column in zip(*times))
        speedup = median(old / new for old, new in times)
        print(f"{name:12} {old_ns:12.1f} {new_ns:12.1f} {speedup:9.3f}×")


if __name__ == "__main__":
    main()
