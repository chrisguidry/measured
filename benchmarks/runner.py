"""Time one library per invocation so pyperf can compare cases by name."""

import sys
from argparse import Namespace
from importlib import import_module
from pathlib import Path

if __package__:
    from .lists import DEFAULT_LIST_CASES, LIST_CASES, list_workload
    from .workloads import workloads
else:
    from lists import DEFAULT_LIST_CASES, LIST_CASES, list_workload
    from workloads import workloads


def worker_args(command: list[str], args: Namespace) -> None:
    command.extend(["--library", args.library])
    if args.lists:
        command.append("--lists")
    if args.source:
        command.extend(["--source", str(args.source)])
    # pyperf identifies each task by index, so workers need the same case order.
    for case in args.case:
        command.extend(["--case", case])


def unselected() -> None:
    raise RuntimeError("pyperf invoked an unselected workload")


def main() -> None:
    runner = import_module("pyperf").Runner(add_cmdline_args=worker_args)
    parser = runner.argparser
    parser.add_argument(
        "--library",
        required=True,
        choices=["native", "measured", "column", "pint", "unyt", "astropy"],
    )
    parser.add_argument(
        "--source", type=Path, help="load measured from this src directory"
    )
    parser.add_argument("--lists", action="store_true", help="Time list operations")
    parser.add_argument(
        "--case", action="append", default=[], help="case to time (repeatable)"
    )
    parser.add_argument(
        "--check", action="store_true", help="validate workloads without timing"
    )
    args = runner.parse_args()

    if args.library == "column" and not args.lists:
        parser.error("--library column requires --lists")
    if args.source:
        if args.library not in ("measured", "column"):
            parser.error("--source requires --library measured or --library column")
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

    if args.lists and args.library not in ("native", "measured", "column"):
        parser.error(f"{args.library} does not support --lists")
    scalars = {} if args.lists else workloads(args.library)
    cases = LIST_CASES if args.lists else scalars
    for case in args.case:
        if case not in cases:
            parser.error(
                f"unknown {args.library} case {case!r}, choose from {', '.join(cases)}"
            )
    defaults = DEFAULT_LIST_CASES if args.lists else scalars
    names = dict.fromkeys(args.case or defaults)
    runner.metadata["library"] = args.library
    for index, name in enumerate(names):
        if args.lists:
            # pyperf counts every registration, but only the selected worker
            # needs to allocate the lists.
            workload = unselected
            if (
                args.check
                or args.in_process
                or (args.worker and args.worker_task in (None, index))
            ):
                workload = list_workload(args.library, name)
            if not args.check:
                runner.bench_func(name, workload, inner_loops=LIST_CASES[name][1])
        elif not args.check:
            runner.bench_func(name, scalars[name])
    if args.check:
        print(f"Checked {args.library} workloads: {', '.join(names)}")


if __name__ == "__main__":
    main()
