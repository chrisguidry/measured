"""Compare scalar operations in separate pyperf processes on one interpreter."""

import argparse
import json
import os
import platform
import subprocess
import sys
from datetime import UTC, datetime
from importlib.metadata import distributions
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from report import report
from workloads import workloads

ROOT = Path(__file__).resolve().parents[1]
LIBRARIES = ("native", "baseline", "measured", "pint", "unyt", "astropy")


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=ROOT, timeout=30)


def revision(ref: str) -> str:
    return (
        git("rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}")
        .decode()
        .strip()
    )


def select_libraries(
    parser: argparse.ArgumentParser, args: argparse.Namespace
) -> list[str]:
    libraries = []
    for library in dict.fromkeys(args.library or LIBRARIES):
        # Every case has a native implementation and runs on both measured
        # revisions. Ask each peer which cases it supports before timing any.
        if args.case and library not in ("native", "baseline", "measured"):
            missing = set(args.case) - workloads(library).keys()
            if missing:
                if args.library:
                    parser.error(
                        f"{library} does not support {', '.join(sorted(missing))}. "
                        "Omit --library to run only compatible libraries."
                    )
                continue
        libraries.append(library)
    return libraries


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", required=True, type=Path, help="New results directory"
    )
    parser.add_argument(
        "--baseline", default="origin/main", help="Local Git ref to compare"
    )
    parser.add_argument("--library", action="append", choices=LIBRARIES)
    parser.add_argument(
        "--case",
        action="append",
        default=[],
        choices=workloads("native"),
        help="Repeat to select operations",
    )
    parser.add_argument("--affinity", help="CPU list for pyperf workers")
    parser.add_argument(
        "--quick", action="store_true", help="Use short exploratory runs"
    )
    args = parser.parse_args()
    libraries = select_libraries(parser, args)
    output: Path = args.output
    if output.exists():
        parser.error(f"{output} already exists. Choose a new directory.")

    flags = ["--timeout", "120"]
    if args.affinity:
        flags.extend(["--affinity", args.affinity])
    if args.quick:
        flags.extend(["-p", "2", "-n", "2", "-w", "1", "--min-time", "0.01"])
    for name in dict.fromkeys(args.case):
        flags.extend(["--case", name])

    baseline = revision(args.baseline) if "baseline" in libraries else None
    # Both revisions use the same editable install. Its package version can
    # lag behind the checkout, so identify the code by Git revision.
    manifest = {
        "started": datetime.now(UTC).isoformat(),
        "head": revision("HEAD"),
        "dirty": bool(git("status", "--porcelain")),
        "source_dirty": bool(git("status", "--porcelain", "--", "src/measured")),
        "baseline_ref": args.baseline if baseline else None,
        "baseline": baseline,
        "libraries": libraries,
        "cases": args.case,
        "quick": args.quick,
        "flags": flags,
        "python": sys.version,
        "executable": sys.executable,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "cpu_count": os.cpu_count(),
        "dependencies": {d.metadata["Name"]: d.version for d in distributions()},
    }
    output.mkdir(parents=True)
    metadata = output / "manifest.json"
    metadata.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")

    with TemporaryDirectory() as temp:
        sources = {"measured": ROOT / "src"}
        if baseline:
            archive = git("archive", "--format=zip", baseline, "src/measured")
            with ZipFile(BytesIO(archive)) as snapshot:
                snapshot.extractall(temp)
            sources["baseline"] = Path(temp) / "src"

        for library in libraries:
            print(f"Running {library}", flush=True)
            command = [sys.executable, str(Path(__file__).with_name("runner.py"))]
            if library in sources:
                command.extend(
                    ["--library", "measured", "--source", str(sources[library])]
                )
            else:
                command.extend(["--library", library])
            command.extend(["-o", str(output / f"{library}.json"), *flags])
            subprocess.run(command, check=True, timeout=3600)

    manifest["finished"] = datetime.now(UTC).isoformat()
    metadata.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    report(output)


if __name__ == "__main__":
    main()
