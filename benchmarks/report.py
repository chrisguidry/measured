"""Rebuild summary.csv from a saved benchmark run and print the results."""

import argparse
import csv
import json
from importlib import import_module
from pathlib import Path


def ratio(value: float | None) -> str:
    return "" if value is None else f"{value:.4g}x"


def report(output: Path) -> None:
    libraries = json.loads((output / "manifest.json").read_text())["libraries"]
    suite = import_module("pyperf").BenchmarkSuite
    timings: dict[str, dict[str, tuple[float, float]]] = {}
    for library in libraries:
        for bench in suite.load(str(output / f"{library}.json")):
            timings.setdefault(bench.get_name(), {})[library] = (
                bench.mean() * 1e9,
                bench.stdev() * 1e9,
            )

    with (output / "summary.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "case",
                "library",
                "ns_per_op",
                "ops_per_second",
                "stdev_ns",
                "overhead_ns",
                "vs_native",
                "vs_baseline",
            ]
        )
        width = max(16, max(map(len, timings), default=0))
        print(
            f"{'case':{width}} {'library':9} {'ns/op':>11} {'ops/s':>12} "
            f"{'SD (ns)':>10} {'extra (ns)':>11} {'vs native':>10} {'vs baseline':>11}"
        )
        for case, results in timings.items():
            for library, (mean, spread) in results.items():
                rate = 1e9 / mean
                extra = vs_native = vs_baseline = None
                if "native" in results:
                    native = results["native"][0]
                    extra, vs_native = mean - native, mean / native
                if "baseline" in results:
                    vs_baseline = mean / results["baseline"][0]
                writer.writerow(
                    [case, library, mean, rate, spread, extra, vs_native, vs_baseline]
                )
                overhead = "" if extra is None else f"{extra:.2f}"
                print(
                    f"{case:{width}} {library:9} {mean:11.2f} {rate:12,.0f} "
                    f"{spread:10.2f} {overhead:>11} {ratio(vs_native):>10} "
                    f"{ratio(vs_baseline):>11}"
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    report(parser.parse_args().directory)
