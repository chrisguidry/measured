"""
Finds the definition that a conversion expands a unit into
"""

from collections import deque
from collections.abc import Callable, Iterator, Mapping
from typing import Dict

from measured import Unit

Definitions = Mapping[Unit, Mapping[Unit, object]]
Definer = Callable[[Unit], Unit | None]


def _complexity(unit: Unit) -> tuple[int, bool]:
    # An inverse dimension like frequency can expand into a reciprocal
    # of a fundamental unit without increasing the number of exponents.
    exponents = unit.dimension.exponents
    return sum(map(abs, exponents)), any(e < 0 for e in exponents)


def _largest_factor(unit: Unit) -> tuple[int, bool]:
    return max(map(_complexity, unit.factors))


def _equivalents(unit: Unit, known: Definitions) -> Iterator[Unit]:
    queue = deque([unit])
    visited = {unit}
    while queue:
        candidate = queue.popleft()
        yield candidate
        for neighbor in sorted(known.get(candidate, {}), key=_largest_factor):
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append(neighbor)


def simpler_definition(unit: Unit, known: Definitions) -> Unit | None:
    size = _complexity(unit)
    if size <= (1, False):
        return None

    # A quart leads to cubic inches through a gallon. Follow aliases but
    # require a strict decrease at each expansion to rule out cycles.
    for candidate in _equivalents(unit, known):
        if _largest_factor(candidate) < size:
            return candidate
    return None


def grounded_definitions(known: Definitions) -> Dict[Unit, Unit]:
    """Definitions that lead to units needing none, however complex their factors.

    A pressure may be defined by a force, which is as complex as the pressure. Each
    definition here uses only units settled before it, which also rules out cycles."""
    settled: set[Unit] = set()
    pending: list[tuple[list[Unit], list[Unit]]] = []
    visited: set[Unit] = set()
    for unit in {factor: None for node in known for factor in node.factors}:
        if unit in visited:
            continue
        family = list(_equivalents(unit, known))
        visited.update(family)
        members = [each for each in family if each in each.factors]
        products = [each for each in family if each not in each.factors]
        if products and _complexity(unit) > (0, False):
            pending.append((members, products))
        else:
            settled.update(members)

    # The simplest dimensions come first, so when every remaining family depends
    # on another, the one that needs no definition is a length, a mass, or a time.
    pending.sort(key=lambda family: _complexity(family[0][0]))
    definitions: Dict[Unit, Unit] = {}
    while pending:
        for index, (members, products) in enumerate(pending):
            ready = (each for each in products if each.factors.keys() <= settled)
            product = next(ready, None)
            if product is not None:
                definitions.update(dict.fromkeys(members, product))
                break
        else:
            index = 0
        settled.update(pending.pop(index)[0])
    return definitions


def reading_chain(unit: Unit, define: Definer) -> list[Unit]:
    """The units a whole reading passes through on its way to a product"""
    chain = []
    while list(unit.factors.values()) == [1]:
        (factor,) = unit.factors
        chain.append(factor)
        definition = define(factor)
        if definition is None:
            return chain
        unit = definition
    return [*chain, unit]
