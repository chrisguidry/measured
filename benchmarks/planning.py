"""Measure the first and subsequent conversions between 40 speed units."""

import argparse
import gc
import json
import platform
from itertools import permutations
from statistics import median
from time import perf_counter_ns

import measured
from measured import Quantity, Unit
from measured.systems import si, us

Pairs = list[tuple[Quantity, Unit]]


def speed_pairs() -> Pairs:
    lengths = (
        si.Meter,
        us.Point,
        us.Pica,
        us.Inch,
        us.Hand,
        us.Foot,
        us.Yard,
        us.Mile,
        us.Link,
        us.SurveyFoot,
    )
    times = (si.Second, si.Minute, si.Hour, si.Day)
    speeds = [length / time for length in lengths for time in times]
    return [(42 * a, b) for a, b in permutations(speeds, 2)]


def convert(pairs: Pairs) -> None:
    for value, target in pairs:
        value.in_unit(target)


def timing(pairs: Pairs) -> dict[str, int]:
    def sweep() -> int:
        start = perf_counter_ns()
        convert(pairs)
        return perf_counter_ns() - start

    first = sweep()
    warm = [sweep() for _ in range(5)]
    return {"first_ns": first, "warm_median_ns": int(median(warm))}


def memory(pairs: Pairs) -> dict[str, int]:
    import tracemalloc

    before = len(Unit._known)
    # Trace only the first sweep. Building the speed units also grows the
    # registry, and timing the sweep first would populate the plan cache.
    tracemalloc.start()
    try:
        convert(pairs)
        gc.collect()
        retained, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return {
        "retained_bytes": retained,
        "peak_bytes": peak,
        "new_units": len(Unit._known) - before,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--memory", action="store_true", help="trace the first sweep")
    args = parser.parse_args()
    try:
        import tracemalloc
    except ImportError:
        if args.memory:
            parser.error("--memory requires an interpreter with tracemalloc")
    else:
        if tracemalloc.is_tracing():
            parser.error("run without interpreter allocation tracing")
    pairs = speed_pairs()
    gc.collect()
    result = memory(pairs) if args.memory else timing(pairs)
    print(
        json.dumps(
            {
                "python": platform.python_version(),
                "source": measured.__file__,
                "pairs": len(pairs),
                **result,
            }
        )
    )


if __name__ == "__main__":
    main()
