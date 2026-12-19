"""Compare a checkout to a fixed revision with alternating timing pairs."""

import argparse
import json
import math
import multiprocessing
import os
import platform
import subprocess
import sys
from collections.abc import Callable, Generator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from io import BytesIO
from multiprocessing.connection import Connection
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from timeit import Timer
from zipfile import ZipFile

from benchmarks.floors import BASELINE, REFERENCES, floors_for

ROOT = Path(__file__).resolve().parents[1]
PAIRS = 12
Samples = dict[str, list[tuple[float, float]]]


@dataclass
class Round:
    pairs_ns: Samples
    speedups: dict[str, float]


@dataclass
class Result:
    rounds: list[Round]
    failures: list[str]


def evaluate(floors: dict[str, float], samples: Samples) -> dict[str, float]:
    if not floors or samples.keys() != floors.keys():
        raise ValueError("Expected exactly one sample series for every floor")
    speedups = {}
    for name, floor in floors.items():
        pairs = samples[name]
        if len(pairs) != PAIRS or not (math.isfinite(floor) and floor > 0):
            raise ValueError(f"{name} needs a positive floor and {PAIRS} pairs")
        if not all(math.isfinite(t) and t > 0 for pair in pairs for t in pair):
            raise ValueError(f"{name} has invalid timings")
        speedups[name] = median(before / after for before, after in pairs)
    return speedups


def run_gate(
    floors: dict[str, float], measure: Callable[[list[str]], Samples]
) -> Result:
    rounds = []
    pending = floors
    for attempt in ("Initial", "Confirmation"):
        print(f"{attempt} run   throughput relative to baseline", flush=True)
        samples = measure(list(pending))
        speedups = evaluate(pending, samples)
        rounds.append(Round(samples, speedups))
        misses = {}
        for name, floor in pending.items():
            speedup = speedups[name]
            if speedup < floor:
                misses[name] = floor
            status = "below floor" if name in misses else "pass"
            print(f"{name:36} {speedup:7.3f}×   floor {floor:6.3f}×   {status}")
        pending = misses
        if not pending:
            break
    return Result(rounds, list(pending))


def _receive(pipe: Connection) -> object:
    if not pipe.poll(60):
        raise TimeoutError("Throughput worker did not respond within 60 seconds")
    try:
        return pipe.recv()
    except EOFError as error:
        raise RuntimeError("Throughput worker disconnected") from error


def _serve(
    pipe: Connection, source: Path, library: str, names: list[str], cpu: int | None
) -> None:
    if cpu is not None:
        os.sched_setaffinity(0, {cpu})
    # A spawned interpreter starts with the checkout's editable installation.
    # Select the source before importing either the package or the workloads.
    sys.path.insert(0, str(source))
    import measured
    from benchmarks.lists import list_workload
    from benchmarks.workloads import workloads

    expected = (source / "measured" / "__init__.py").resolve()
    if Path(measured.__file__).resolve() != expected:
        raise RuntimeError(f"Expected {expected}, imported {measured.__file__}")

    scalars = workloads("measured")
    timers = {}
    for name in names:
        column = name.startswith("list_")
        workload = list_workload(library, name) if column else scalars[name]
        timers[name] = Timer(workload)
        timers[name].timeit(1 if column else 1024)

    pipe.send("ready")
    while (name := _receive(pipe)) is not None:
        if not isinstance(name, str):
            raise ValueError("Expected a workload name")
        calls = REFERENCES[name].calls
        elapsed = timers[name].timeit(calls)
        pipe.send(elapsed * 1e9 / calls)


@contextmanager
def worker(
    source: Path, library: str, names: list[str], cpu: int | None
) -> Generator[Connection, None, None]:
    context = multiprocessing.get_context("spawn")
    parent, child = context.Pipe()
    process = context.Process(target=_serve, args=(child, source, library, names, cpu))
    process.start()
    child.close()
    try:
        if _receive(parent) != "ready":
            raise RuntimeError(f"{library} worker failed to initialize")
        yield parent
        parent.send(None)
        process.join(timeout=10)
        if process.exitcode != 0:
            raise RuntimeError(f"{library} worker exit code {process.exitcode}")
    finally:
        parent.close()
        if process.is_alive():
            process.kill()
            process.join(timeout=5)
        process.close()


def measure_pairs(baseline: Path, names: list[str], cpu: int | None) -> Samples:
    # Wait for both workers to finish validation and warmup before timing.
    with (
        worker(baseline, "measured", names, cpu) as before,
        worker(ROOT / "src", "column", names, cpu) as after,
    ):
        samples: Samples = {name: [] for name in names}
        for name in names:
            for i in range(PAIRS):
                times = {}
                for pipe in (after, before) if i % 2 else (before, after):
                    pipe.send(name)
                    elapsed = _receive(pipe)
                    if not isinstance(elapsed, float):
                        raise ValueError(f"Invalid worker response for {name}")
                    times[pipe] = elapsed
                samples[name].append((times[before], times[after]))
        return samples


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=ROOT, timeout=30)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New JSON file")
    output = parser.parse_args().output
    floors = floors_for(sys.version_info[:2])
    cpu = min(os.sched_getaffinity(0)) if sys.platform == "linux" else None
    os.environ["PYTHONHASHSEED"] = "729"
    report = {
        "baseline": BASELINE,
        "head": git("rev-parse", "HEAD").decode().strip(),
        "source_dirty": bool(git("status", "--porcelain", "--", "src/measured")),
        "python": sys.version,
        "platform": platform.platform(),
        "cpu": cpu,
        "hash_seed": 729,
        "calls_per_sample": {k: v.calls for k, v in REFERENCES.items()},
        "pair_order": ["baseline_ns_per_call", "candidate_ns_per_call"],
        "floors": floors,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        try:
            archive = git("archive", "--format=zip", BASELINE, "src/measured")
            with TemporaryDirectory() as temp, ZipFile(BytesIO(archive)) as snapshot:
                snapshot.extractall(temp)
                result = run_gate(
                    floors, lambda names: measure_pairs(Path(temp) / "src", names, cpu)
                )
        except Exception as error:
            json.dump({**report, "error": repr(error)}, stream, indent=2)
            stream.write("\n")
            raise
        json.dump({**report, **asdict(result)}, stream, indent=2, allow_nan=False)
        stream.write("\n")
    if result.failures:
        print(
            "Confirmed below floor for " + ", ".join(result.failures), file=sys.stderr
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
