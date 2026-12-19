import subprocess
import sys
from pathlib import Path

import pytest

from benchmarks import run


@pytest.mark.parametrize(
    "library, baseline_column, expected",
    [
        ("baseline", False, "measured"),
        ("baseline", True, "column"),
        ("measured", True, "measured"),
        ("column", False, "column"),
        ("native", True, "native"),
    ],
)
def test_column_option_only_changes_the_baseline_worker(
    library: str, baseline_column: bool, expected: str
) -> None:
    assert run.worker_library(library, baseline_column) == expected


@pytest.mark.parametrize(
    "arguments, required",
    [
        (["--library", "baseline"], "--lists"),
        (["--lists", "--library", "column"], "--library baseline"),
    ],
)
def test_invalid_column_baseline_fails_before_creating_output(
    tmp_path: Path, arguments: list[str], required: str
) -> None:
    output = tmp_path / "run"
    result = subprocess.run(
        [
            sys.executable,
            "benchmarks/run.py",
            "--output",
            str(output),
            "--baseline-column",
            *arguments,
        ],
        text=True,
        capture_output=True,
        timeout=30,
    )

    assert result.returncode == 2
    assert f"--baseline-column requires {required}" in result.stderr
    assert not output.exists()
