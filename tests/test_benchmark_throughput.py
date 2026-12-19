from collections.abc import Callable
from math import inf, nan

import pytest

from benchmarks.floors import floors_for
from benchmarks.throughput import (
    PAIRS,
    ROOT,
    Samples,
    evaluate,
    measure_pairs,
    run_gate,
)


def test_both_interpreters_cover_the_same_operations() -> None:
    primary = floors_for((3, 15))
    guardrail = floors_for((3, 11))

    assert primary.keys() == guardrail.keys()
    assert primary["add_varied"] > guardrail["add_varied"] > 0
    assert all("fresh" in name for name in primary if name.startswith("list_sum"))


def test_unmeasured_interpreters_have_no_default_floors() -> None:
    with pytest.raises(ValueError, match="Python"):
        floors_for((3, 14))


def test_median_uses_paired_throughput_ratios() -> None:
    samples = [(2.0, 1.0), (20.0, 10.0), (1.0, 100.0)] * (PAIRS // 3)

    assert evaluate({"add": 2.0}, {"add": samples}) == {"add": 2.0}


@pytest.mark.parametrize(
    "samples",
    [
        {},
        {"other": [(1.0, 1.0)] * PAIRS},
        {"add": [(1.0, 1.0)] * (PAIRS - 1)},
        {"add": [(nan, 1.0)] * PAIRS},
        {"add": [(1.0, inf)] * PAIRS},
        {"add": [(1.0, 0.0)] * PAIRS},
        {"add": [(-1.0, 1.0)] * PAIRS},
    ],
)
def test_incomplete_or_invalid_measurements_fail_closed(samples: Samples) -> None:
    with pytest.raises(ValueError):
        evaluate({"add": 1.0}, samples)


def replay(*rounds: Samples) -> Callable[[list[str]], Samples]:
    measurements = iter(rounds)

    def measure(names: list[str]) -> Samples:
        batch = next(measurements)
        assert list(batch) == names
        return batch

    return measure


def test_fast_operations_cannot_mask_a_confirmed_regression() -> None:
    first = {"add": [(1.0, 2.0)] * PAIRS, "sum": [(100.0, 1.0)] * PAIRS}
    repeat = {"add": [(2.0, 3.0)] * PAIRS}

    result = run_gate({"add": 1.0, "sum": 1.0}, replay(first, repeat))

    assert result.failures == ["add"]
    assert len(result.rounds) == 2


def test_a_transient_slowdown_passes_confirmation() -> None:
    first = {"add": [(1.0, 2.0)] * PAIRS}
    repeat = {"add": [(1.0, 1.0)] * PAIRS}

    result = run_gate({"add": 1.0}, replay(first, repeat))

    assert result.failures == []


def test_missing_confirmation_is_an_error() -> None:
    first = {"add": [(1.0, 2.0)] * PAIRS}

    with pytest.raises(ValueError):
        run_gate({"add": 1.0}, replay(first, {"add": []}))


def test_workers_measure_separate_samples_for_each_revision() -> None:
    samples = measure_pairs(ROOT / "src", ["add_tenths"], None)

    assert len(samples["add_tenths"]) == PAIRS
    assert all(a > 0 and b > 0 for a, b in samples["add_tenths"])


def test_worker_errors_fail_the_run() -> None:
    with pytest.raises(RuntimeError, match="worker disconnected"):
        measure_pairs(ROOT / "src", ["unknown_operation"], None)
