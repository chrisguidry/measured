from operator import mul, pow, truediv

from hypothesis.strategies import (
    SearchStrategy,
    builds,
    floats,
    integers,
    just,
    one_of,
    sampled_from,
)

from measured import (
    Dimension,
    Numeric,
    Prefix,
    Quantity,
    Unit,
    systems,  # noqa: F401
)

DIMENSIONS = sorted(Dimension.fundamental(), key=lambda d: d.exponents)
PREFIXES = sorted(Prefix._by_name.values(), key=lambda p: (p.base, p.exponent))
BASE_UNITS = sorted(Unit.base(), key=lambda u: u.name or "")
UNITS = sorted(Unit._known.values(), key=lambda u: u.name or "")
UNITS_WITH_SYMBOLS = [u for u in UNITS if u.symbol]


def dimensions() -> SearchStrategy[Dimension]:
    return sampled_from(DIMENSIONS)


def prefixes() -> SearchStrategy[Prefix]:
    return sampled_from(PREFIXES)


def base_units() -> SearchStrategy[Unit]:
    return sampled_from(BASE_UNITS)


def units_with_symbols() -> SearchStrategy[Unit]:
    return sampled_from(UNITS_WITH_SYMBOLS)


def units() -> SearchStrategy[Unit]:
    # Drawing the factors separately lets Hypothesis shrink each of them and
    # avoids interning every pair of base units when this module is imported.
    return one_of(
        units_with_symbols(),
        builds(pow, base_units(), sampled_from([-1, 2, -2, 3, -3])),
        builds(mul, base_units(), base_units()),
        builds(truediv, base_units(), base_units()),
    )


def magnitudes() -> SearchStrategy[int | float]:
    """Generate integers and floats with room for products and reciprocals."""
    return one_of(
        integers(),
        just(0.0),
        floats(min_value=1e-30, max_value=1e30),
        floats(min_value=-1e30, max_value=-1e-30),
    )


def quantities(
    *,
    magnitude: SearchStrategy[Numeric] = magnitudes(),
    unit: SearchStrategy[Unit] = units() | sampled_from(UNITS),
) -> SearchStrategy[Quantity]:
    """Include anonymous derived units registered when the systems were loaded."""
    return builds(Quantity, magnitude=magnitude, unit=unit)
