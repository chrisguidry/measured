# Benchmarks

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

## Scalar operations

[The workloads](workloads.py) build inputs and check each result before timing,
so caches are warm. Each iteration includes a Python function call. The cases
cover construction, equality, addition, division, and conversion of scalars.
For example, `resistance` divides volts by amperes and checks the result in ohms
outside the timer. `trip_speed` includes adding kilometers and meters, dividing
by seconds, and converting to kilometers per hour.

The native cases use Python numbers and explicit conversion factors. In
`construct`, `float(value)` is a no-op on an existing float. The time above
native includes allocating a quantity as well as handling units.

Only `native`, `baseline`, and `measured` run `add_int`, `add_decimal`,
`complex_ratio`, and the three addition cases below. `complex_ratio` divides
two rates expressed in different mass and time units and converts the result
to a dimensionless number. When you select several cases, the default run
includes only libraries that support all of them.

To see how the input values affect addition, compare `add_same` with three
cases that cycle through 1,024 pairs of floats. Each worker uses the same
seed (729) to build the pairs before timing. Each timed call takes the next
pair and adds the two numbers or lengths in meters.

- `add_varied` draws both values uniformly between −10 and 10.
- `add_tenths` draws integer multiples of 0.1 from −99.9 through 99.8.
- `add_repeating` divides integers from 1 through 999 by 3 for the first
  value and by 7 for the second.

## Lists of quantities

Use `--lists` to compare lists of floats with lists of individual `Quantity`
objects. The default run still measures scalar operations.

```bash
for version in 3.15.1 3.11.13; do
    uv run --isolated --locked --project benchmarks --python "$version" \
        python benchmarks/run.py --lists --library native --library measured \
        --affinity 2 --output ".benchmarks/lists-$version"
done
```

Add `--library baseline --baseline <commit>` to include a saved revision.
Use `--lists --case list_sum_1000` to time just the sum of 1,000 values.

Each call processes 10, 1,000 or 100,000 elements. Each worker uses the
same seed (729) to draw values from 0.1 through 99.9 in steps of 0.1.
Before timing, it checks the results against the original integer tenths
and verifies the units. The timer includes building the output list for
operations that return one.

| Case | Python floats | Quantities |
| --- | --- | --- |
| `construct` | Copy the list of floats | Multiply each float by `Meter` |
| `convert` | Divide each length by 1,000 | Convert meters to kilometers |
| `add` | Add corresponding lengths | Add corresponding lengths in meters |
| `divide` | Divide each distance by its duration | Compute speeds in meters per second |
| `sum` | Sum the floats | Sum the lengths starting from zero meters |

The native construction case copies references to existing floats.
The quantity case allocates a new object per element. The sum measures
Python's built-in `sum` on each list. Floating-point summation can round
differently from adding quantities one at a time.

For lists, pyperf divides the elapsed time per call by the list length.
In `summary.csv`, `ns_per_op` is nanoseconds per element and
`ops_per_second` is elements per second. For example, multiply
`ns_per_op` for `list_sum_1000` by 1,000 to get nanoseconds per sum.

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
