# `measured`

`measured` is a library for measurements and quantities.

[![PyPi](https://img.shields.io/pypi/v/measured)](https://pypi.org/project/measured)
[![Build and test](https://github.com/chrisguidry/measured/actions/workflows/ci.yml/badge.svg?event=push)](https://github.com/chrisguidry/measured/actions)
[![Code Coverage](https://img.shields.io/codecov/c/github/chrisguidry/measured?flag=python-3.11)](https://app.codecov.io/gh/chrisguidry/measured/)
[![Documentation Status](https://readthedocs.org/projects/measured/badge/?version=latest)](https://measured.readthedocs.io/en/latest/?badge=latest)

```python
>>> from measured import Speed
>>> from measured.si import Meter, Second
>>> distance = 10 * Meter
>>> time = 2 * Second
>>> speed = distance / time
>>> assert speed == 5 * Meter / Second
>>> assert speed.unit is Meter / Second
>>> assert speed.unit.dimension is Speed
```

For a column of readings that share a unit, multiply a list, tuple, or range
by the unit. A `Quantities` column stores the magnitudes together. Indexing
returns a single `Quantity`.

```python
>>> from measured.si import Kilo, Meter, Second
>>> distances = [1.2, 3.4, 5.6] * Meter
>>> durations = [2, 4, 8] * Second
>>> speeds = distances / durations
>>> assert speeds[0] == 0.6 * Meter / Second
>>> assert distances.in_unit(Kilo * Meter).magnitudes == (0.0012, 0.0034, 0.0056)
>>> assert distances.sum() == 10.2 * Meter
```

Addition and division pair readings by position and require equal lengths.
Addition converts to the left column's unit. `sum()` adds from left to right,
starting with zero in the column's unit.

The public fields of `measured` values are read-only, including the factors
of a unit. To change a reading, create a new quantity with the same unit,
such as `12 * distance.unit`. You can still register aliases, define new
dimensions and add conversions.

The goal of `measured` is to provide a sound foundation for recording and converting
physical quantities, while maintaining the integrity of their units and dimensions.

While it aims to be the fastest library of its kind, automatically tracking the units
and dimensions of quantities introduces significant overhead.  You can use `measured`
for applications where the accuracy of the units is more important than raw numerical
computing speed.

`measured` is licenced under the MIT Licence.

[![MIT License](https://img.shields.io/github/license/chrisguidry/measured)](https://github.com/chrisguidry/measured/blob/main/LICENSE.txt)

## Installing

`measured` is available on [PyPi](https://pypi.org/project/measured), and is tested with
with Python and PyPy 3.11+:

```bash
$ pip install measured
```
[![Python Versions](https://img.shields.io/pypi/pyversions/measured)](https://pypi.org/project/measured)

## Reference

The documentation for `measured` is on [Read the
Docs](https://measured.readthedocs.io/).

## Contributing

Contributions are welcome!  Please report bug and submit pull requests to
https://github.com/chrisguidry/measured.

Development uses [uv](https://docs.astral.sh/uv/).  To set up a checkout, run the
tests, and run the same checks as CI:

```bash
$ uv sync
$ uv run prek install
$ uv run pytest
$ uv run prek run --all-files
```

`prek` runs ruff, codespell, loq, and ty.  To build the documentation:

```bash
$ uv run mkdocs build
```

Run the [benchmarks](benchmarks/README.md) to compare scalar operations
or measure throughput for lists and columns.

[![Issues](https://img.shields.io/github/issues/chrisguidry/measured)](https://github.com/chrisguidry/measured/issues) [![Pull Requests](https://img.shields.io/github/issues-pr/chrisguidry/measured)](https://github.com/chrisguidry/measured/pulls)
