"""
Finds the definition that a conversion expands a unit into
"""

from collections import deque
from collections.abc import Iterator, Mapping
from typing import Dict

from measured import Unit

Definitions = Mapping[Unit, Mapping[Unit, object]]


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
    pending: Dict[Unit, list[Unit]] = {}
    for unit in {factor: None for node in known for factor in node.factors}:
        others = [other for other in _equivalents(unit, known) if other is not unit]
        compound = any(other not in other.factors for other in others)
        if compound and _complexity(unit) > (1, False):
            pending[unit] = others
        else:
            settled.add(unit)

    definitions: Dict[Unit, Unit] = {}
    progress = True
    while progress:
        progress = False
        for unit, others in list(pending.items()):
            for other in others:
                if other.factors.keys() <= settled:
                    definitions[unit] = other
                    settled.add(unit)
                    del pending[unit]
                    progress = True
                    break
    return definitions
