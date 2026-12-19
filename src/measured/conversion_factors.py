"""Match conversion factors without registering temporary products as units."""

from collections.abc import Iterable, Mapping
from math import gcd

from measured import IdentityPrefix, One, Unit

Factors = Mapping[Unit, int]
Product = frozenset[tuple[Unit, int]]


def known_product(factors: Factors) -> Unit | None:
    if not factors:
        return One
    return Unit._known.get(Unit._build_key(IdentityPrefix, factors))


def quotient(start: Unit, end: Unit) -> dict[Unit, int]:
    powers = dict(start.factors)
    for factor, power in end.factors.items():
        powers[factor] = powers.get(factor, 0) - power
    return Unit._simplify(powers)


def roots(left: Factors, right: Factors) -> tuple[int, Unit, Unit] | None:
    # The gcd of the factor powers divides the gcd of the dimension
    # exponents, since each exponent is a sum of multiples of the powers.
    # Taking a root of the latter degree requires the reverse divisibility.
    # They agree exactly when the root dimension has gcd one. This also
    # excludes dimensionless products, whose exponents are all zero.
    degree = gcd(*left.values(), *right.values())
    if degree <= 1:
        return None
    start = known_product({f: p // degree for f, p in left.items()})
    end = known_product({f: p // degree for f, p in right.items()})
    if start is None or end is None or gcd(*start.dimension.exponents) != 1:
        return None
    return degree, start, end


def copies(powers: Factors, ratio: Product) -> int:
    return min(powers.get(f, 0) // p for f, p in ratio)


def match_products(
    powers: dict[Unit, int], matches: Iterable[Product]
) -> list[tuple[Product, int]] | None:
    if not any(powers.values()):
        return []

    available = {r: dict(r) for r in matches if copies(powers, r) > 0}
    options = {
        f: [r for r, factors in available.items() if f in factors]
        for f, p in powers.items()
        if p
    }
    for f, ratios in options.items():
        if not ratios or powers[f] % gcd(*(available[r][f] for r in ratios)):
            return None

    # Reserve scarce factors first. If only one product contains this
    # factor, it must cover the entire power. Otherwise seven edges may
    # need two squares and a cube instead of three squares.
    factor = min(options, key=lambda f: len(options[f]))
    for ratio in options[factor]:
        available.pop(ratio)
        maximum = copies(powers, ratio)
        minimum = 1 if any(factor in r for r in available.values()) else maximum
        for count in range(maximum, minimum - 1, -1):
            remainder = powers.copy()
            for f, p in ratio:
                remainder[f] -= count * p
            tail = match_products(remainder, available)
            if tail is not None:
                return [(ratio, count), *tail]
    return None
