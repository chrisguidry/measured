# Scalar benchmarks

Run from the repository root on a quiet machine. Replace `2` with one logical
CPU available to you. Use a fresh output directory for each run.

```bash
git fetch origin
for version in 3.15.1 3.11.13; do
    uv run --isolated --locked --project benchmarks --python "$version" \
        python benchmarks/run.py --affinity 2 --output ".benchmarks/$version"
done
```

Each run times Python numbers, a snapshot of `origin/main` (`baseline`), your
working tree (`measured`), Pint, unyt, and Astropy in separate processes.
Pass `--baseline <commit>` to repeat a comparison after `origin/main` moves.

Use `--quick` for a first look. It takes two samples in each of two workers.
Leave it off for pyperf's default sampling. To check for drift, run
`--library baseline --library measured` and then reverse the order with
`--library measured --library baseline`. Repeat `--case` to focus on specific
operations, such as `--case add_same --case add_mixed`.

## What the timings include

[The workloads](workloads.py) build inputs and check each result before timing,
so caches are warm. Each iteration includes a Python function call. The cases
cover construction, equality, addition, division, and conversion of scalars.
For example, `resistance` divides volts by amperes and checks the result in ohms
outside the timer. `trip_speed` includes adding kilometers and meters, dividing
by seconds, and converting to kilometers per hour.

The native cases use Python numbers and explicit conversion factors. In
`construct`, `float(value)` is a no-op on an existing float. The time above
native includes allocating a quantity as well as handling units. Only
`native`, `baseline`, and `measured` run `add_int`, `add_decimal`, and
`complex_ratio`. The last case divides two rates expressed in different
mass and time units and converts the result to a dimensionless number.
When you select several cases, the default run includes only libraries that
support all of them.

## Read the results

`summary.csv` gives mean time per operation, throughput, and standard deviation.
`overhead_ns` subtracts the native mean. `vs_native` and `vs_baseline` divide
the mean time by the corresponding reference time. A value of 2 means the
operation took twice as long. Missing comparisons stay blank.

`manifest.json` records revisions, environment, and flags. Use `head` and
`baseline` to identify the two revisions. They share the editable install's
package metadata. The raw pyperf files preserve worker samples and CPU
metadata. Compare them within one run.

```bash
uv run --isolated --locked --project benchmarks --python 3.15.1 \
    python -m pyperf compare_to --table \
    .benchmarks/3.15.1/baseline.json .benchmarks/3.15.1/measured.json
```
