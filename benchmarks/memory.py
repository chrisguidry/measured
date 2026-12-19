"""Check Python allocations for varied readings in lists and columns."""

import argparse
import gc
import json
import platform
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from random import Random

import measured
from benchmarks.lists import _column, _measured, _varied

SIZE = 25_000
SEED = 729
CALLS = 3
BUILDERS = {"measured": _measured, "column": _column}
OPERATIONS = ("convert", "add", "sum")


@dataclass(frozen=True)
class Limits:
    input_bytes: int
    extra_peak_bytes: int
    extra_retained_bytes: int


def limits(library: str, operation: str, size: int) -> Limits:
    # Each input owns the floats as well as its references. A column stores
    # one unit, whereas a list also owns one Quantity per reading. Building
    # a result tuple can temporarily require a second array of references.
    input_rate, output_rate = {"measured": (88, 88), "column": (36, 48)}[library]
    inputs, outputs = {"convert": (1, 1), "add": (2, 1), "sum": (1, 0)}[operation]
    # Sampling and a cached total cost a fixed amount. Retaining one new
    # object per reading must fail even if the operation stayed under peak.
    return Limits(
        inputs * size * input_rate + 16 * 1024,
        outputs * size * output_rate + 32 * 1024,
        8 * 1024,
    )


@dataclass(frozen=True)
class Sample:
    input_bytes: int
    peak_bytes: int
    retained_bytes: int

    @property
    def extra_peak_bytes(self) -> int:
        return self.peak_bytes - self.input_bytes

    @property
    def extra_retained_bytes(self) -> int:
        return self.retained_bytes - self.input_bytes

    def failures(self, budget: Limits) -> list[str]:
        if not (
            0 < self.input_bytes <= self.peak_bytes
            and 0 < self.retained_bytes <= self.peak_bytes
        ):
            return ["invalid allocation counts"]
        return [
            f"{name} {actual:,} bytes exceeds {allowed:,} bytes"
            for name, actual, allowed in (
                ("input", self.input_bytes, budget.input_bytes),
                ("extra peak", self.extra_peak_bytes, budget.extra_peak_bytes),
                (
                    "extra retained",
                    self.extra_retained_bytes,
                    budget.extra_retained_bytes,
                ),
            )
            if actual > allowed
        ]


def measure(library: str, operation: str, size: int) -> Sample:
    def build(n: int, seed: int) -> Callable[[], object]:
        # list_workload validates by running its operation, which would
        # cache the sum before we can measure it. Warm a separate input.
        inputs = _varied(operation, n, Random(seed))
        run, _ = BUILDERS[library](operation, inputs.values, inputs.others, False)
        return run

    build(256, SEED + 1)()
    return trace_operation(lambda: build(size, SEED))


def trace_operation(build: Callable[[], Callable[[], object]]) -> Sample:
    import tracemalloc

    gc.collect()
    tracemalloc.start()
    try:
        run = build()
        gc.collect()
        inputs = tracemalloc.get_traced_memory()[0]
        # Reuse inputs to catch caches populated on the second call.
        # Reset after setup and collection so neither counts toward peak.
        peak = 0
        for _ in range(CALLS):
            tracemalloc.reset_peak()
            result = run()
            peak = max(peak, tracemalloc.get_traced_memory()[1])
            del result
            gc.collect()
        retained = tracemalloc.get_traced_memory()[0]
        return Sample(inputs, peak, retained)
    finally:
        tracemalloc.stop()


def report(samples: dict[tuple[str, str], Sample], size: int) -> dict[str, object]:
    rows = []
    passed = True
    for library in BUILDERS:
        for operation in OPERATIONS:
            if (library, operation) not in samples:
                raise ValueError(f"missing sample for {library} {operation}")
            sample = samples[library, operation]
            budget = limits(library, operation, size)
            failures = sample.failures(budget)
            passed = passed and not failures
            rows.append(
                {
                    "library": library,
                    "operation": operation,
                    **asdict(sample),
                    "extra_peak_bytes": sample.extra_peak_bytes,
                    "extra_retained_bytes": sample.extra_retained_bytes,
                    "limits": asdict(budget),
                    "failures": failures,
                }
            )
    return {
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "size": size,
        "seed": SEED,
        "calls": CALLS,
        "rows": rows,
        "passed": passed,
    }


def main(*, size: int = SIZE) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New JSON report")
    output: Path = parser.parse_args().output
    if output.exists():
        parser.error(f"{output} already exists")
    expected = Path(__file__).resolve().parents[1] / "src" / "measured" / "__init__.py"
    if Path(measured.__file__).resolve() != expected.resolve():
        parser.error(f"loaded {measured.__file__}, expected {expected}")
    samples = {
        (library, operation): measure(library, operation, size)
        for library in BUILDERS
        for operation in OPERATIONS
    }
    data = report(samples, size)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x") as stream:
        json.dump(data, stream, indent=2)
        stream.write("\n")
    print(
        f"{platform.python_implementation()} {platform.python_version()} allocations in bytes for {size:,} readings"
    )
    print("Library   Operation       Inputs    Extra peak    Extra retained")
    for (library, operation), sample in samples.items():
        print(
            f"{library:9} {operation:9} {sample.input_bytes:12,}"
            f"{sample.extra_peak_bytes:14,}{sample.extra_retained_bytes:18,}"
        )
        for failure in sample.failures(limits(library, operation, size)):
            print(f"  FAIL {library} {operation} {failure}")
    return 0 if data["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
