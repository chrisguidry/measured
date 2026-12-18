"""Time one library per invocation so pyperf can compare cases by name."""

import sys
from argparse import Namespace
from importlib import import_module
from pathlib import Path

from workloads import workloads


def worker_args(command: list[str], args: Namespace) -> None:
    command.extend(["--library", args.library])
    if args.source:
        command.extend(["--source", str(args.source)])
    # pyperf identifies each task by index, so workers need the same case order.
    for case in args.case:
        command.extend(["--case", case])


def main() -> None:
    runner = import_module("pyperf").Runner(add_cmdline_args=worker_args)
    parser = runner.argparser
    parser.add_argument(
        "--library",
        required=True,
        choices=["native", "measured", "pint", "unyt", "astropy"],
    )
    parser.add_argument(
        "--source", type=Path, help="load measured from this src directory"
    )
    parser.add_argument(
        "--case", action="append", default=[], help="case to time (repeatable)"
    )
    parser.add_argument(
        "--check", action="store_true", help="validate workloads without timing"
    )
    args = runner.parse_args()

    if args.source:
        if args.library != "measured":
            parser.error("--source requires --library measured")
        args.source = args.source.resolve()
        expected = args.source / "measured" / "__init__.py"
        if not expected.is_file():
            parser.error(f"--source is missing {expected}")
        sys.path.insert(0, str(args.source))

        import measured

        actual = Path(measured.__file__).resolve()
        if actual != expected:
            parser.error(f"loaded measured from {actual}, expected {expected}")
        if args.check:
            print(f"Loaded measured from {actual}")

    cases = workloads(args.library)
    for case in args.case:
        if case not in cases:
            parser.error(
                f"unknown {args.library} case {case!r}, choose from {', '.join(cases)}"
            )
    if args.check:
        print(f"Checked {args.library} workloads: {', '.join(cases)}")
        return

    runner.metadata["library"] = args.library
    for name in dict.fromkeys(args.case or cases):
        runner.bench_func(name, cases[name])


if __name__ == "__main__":
    main()
