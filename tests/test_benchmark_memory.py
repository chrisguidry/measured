import json
import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from benchmarks.memory import Limits, Sample, limits, report, trace_operation


@pytest.mark.parametrize(
    "library, operation, expected",
    [
        ("measured", "convert", Limits(104_384, 120_768, 8192)),
        ("measured", "add", Limits(192_384, 120_768, 8192)),
        ("column", "sum", Limits(52_384, 32_768, 8192)),
        ("column", "add", Limits(88_384, 80_768, 8192)),
    ],
)
def test_memory_allowances(library: str, operation: str, expected: Limits) -> None:
    assert limits(library, operation, 1000) == expected


@pytest.fixture
def budget() -> Limits:
    return Limits(100, 40, 10)


def test_memory_limits_are_inclusive(budget: Limits) -> None:
    assert Sample(100, 140, 110).failures(budget) == []


@pytest.mark.parametrize(
    "sample, metric",
    [
        (Sample(101, 141, 111), "input"),
        (Sample(100, 141, 110), "extra peak"),
        (Sample(100, 140, 111), "extra retained"),
        (Sample(0, 0, 0), "invalid"),
        (Sample(100, 99, 95), "invalid"),
        (Sample(100, 120, 121), "invalid"),
    ],
)
def test_out_of_budget_or_invalid_counts_fail(
    budget: Limits, sample: Sample, metric: str
) -> None:
    assert metric in sample.failures(budget)[0]


def test_an_empty_memory_report_cannot_pass() -> None:
    with pytest.raises(ValueError, match="missing"):
        report({}, 1000)


def test_one_excess_allocation_fails_the_report() -> None:
    samples = {
        (library, operation): Sample(80_000, 100_000, 80_100)
        for library in ("measured", "column")
        for operation in ("convert", "add", "sum")
    }
    samples["column", "convert"] = Sample(32_000, 70_000, 32_000)
    samples["column", "sum"] = Sample(32_000, 50_000, 32_000)
    assert report(samples, 1000)["passed"]

    samples["column", "sum"] = Sample(32_000, 50_000, 40_193)
    assert not report(samples, 1000)["passed"]


@pytest.mark.skipif(sys.implementation.name != "cpython", reason="requires tracemalloc")
def test_first_peak_and_second_use_retention_are_both_measured() -> None:
    def outputs() -> Iterator[bytearray]:
        yield bytearray(1024 * 1024)
        cached = bytearray(256 * 1024)
        yield cached
        yield bytearray()

    sample = trace_operation(lambda: outputs().__next__)

    assert sample.extra_peak_bytes >= 1024 * 1024
    assert sample.extra_retained_bytes >= 256 * 1024
    assert sample.extra_retained_bytes < sample.extra_peak_bytes


@pytest.mark.skipif(sys.implementation.name != "cpython", reason="requires tracemalloc")
def test_memory_report_in_a_clean_interpreter(tmp_path: Path) -> None:
    output = tmp_path / "reports" / "memory.json"
    # pytest-cov starts tracing in child processes. Its branch counters
    # would count as memory retained by the operation under test.
    env = {k: v for k, v in os.environ.items() if not k.startswith("COV_CORE_")}
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from benchmarks.memory import main; raise SystemExit(main(size=512))",
            "--output",
            str(output),
        ],
        env=env,
        check=True,
        text=True,
        capture_output=True,
        timeout=30,
    )
    data = json.loads(output.read_text())
    assert data["size"] == 512
    assert data["seed"] == 729
    assert data["calls"] == 3
    assert data["passed"]
    assert {(r["library"], r["operation"]) for r in data["rows"]} == {
        (library, operation)
        for library in ("measured", "column")
        for operation in ("convert", "add", "sum")
    }
    assert "column" in result.stdout
    assert "measured" in result.stdout


def test_existing_report_is_preserved(tmp_path: Path) -> None:
    output = tmp_path / "memory.json"
    output.write_text("original")
    result = subprocess.run(
        [sys.executable, "-m", "benchmarks.memory", "--output", str(output)],
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode != 0
    assert "already exists" in result.stderr
    assert output.read_text() == "original"
