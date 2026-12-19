import math
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    ClassVar,
    Dict,
    Optional,
    Type,
    Union,
    overload,
)

from . import FractionalDimensionError, formatting
from .arithmetic import NUMERIC_CLASSES, Numeric, _add, _div, _mul, _pow
from .immutability import Frozen

if TYPE_CHECKING:  # pragma: no cover
    from pydantic import GetCoreSchemaHandler
    from pydantic_core import core_schema

    from . import Quantity, Unit

Powers = tuple[tuple[int, Numeric], ...]


class Prefix(Frozen):
    """Prefixes scale a [`Unit`][measured.Unit] up or down by a constant factor.

    Prefixes are defined in systems of factors with a common integer base, and
    successive positive and/or negative exponents, like the SI system of prefixes using
    base 10 (micro, milli, kilo, mega, etc) or the IEC system of binary prefixes (kibi,
    mebi, gibi, etc).

    Attributes:

        base (int): The base of the system, like `10` for the SI system
        exponent (int | float): The exponent that the base is raised to

    Examples:

        Prefixes have a base and an exponent:

        >>> from measured.si import Milli, Kilo
        >>> Milli.symbol, Milli.base, Milli.exponent
        ('m', 10, -3)
        >>> Kilo.symbol, Kilo.base, Kilo.exponent
        ('k', 10, 3)

        Prefixes can be multiplied by numbers, Prefixes, and Units:

        >>> from measured.si import Kilo, Mega, Meter
        >>> assert 1 * Kilo * Meter == 1000 * Meter
        >>> assert 1 * (Kilo * Kilo * Meter) == 1 * Mega * Meter

        Prefixes can be divided by Prefixes and other prefixed units:

        >>> from measured.si import Kilo, Mega, Meter, Second
        >>> assert (1 * Mega * Meter) / (1 * Kilo * Second) == 1000 * Meter / Second

        Prefixes can be raised to an exponent:

        >>> from measured.si import Kilo, Mega, Meter
        >>> assert (2 * Kilo * Meter)**2 == 4 * Mega * Meter**2

        Products keep the exponent for each base so that factors cancel exactly.
        For a product with several bases, `base` and `exponent` describe its scale
        approximately. Use `quantify()` to evaluate the original powers.

        >>> from measured.si import Kilo
        >>> from measured.iec import Mebi
        >>> assert (Mebi / Kilo).quantify() == 1048.576
        >>> assert (Mebi / Kilo) * Kilo is Mebi

    """

    _known: ClassVar[Dict[Powers, "Prefix"]] = {}
    _powers: Powers

    _by_name: ClassVar[Dict[str, "Prefix"]] = {}
    _by_symbol: ClassVar[Dict[str, "Prefix"]] = {}

    _labels: ClassVar[dict["Prefix", tuple[str | None, str | None]]] = {}
    _declared: ClassVar[set["Prefix"]] = set()

    __slots__ = ("_powers", "base", "exponent")

    base: int
    exponent: Numeric

    @property
    def name(self) -> str | None:
        return self._labels.get(self, (None, None))[0]

    @property
    def symbol(self) -> str | None:
        return self._labels.get(self, (None, None))[1]

    def __new__(
        cls,
        base: int,
        exponent: Numeric,
        name: Optional[str] = None,
        symbol: Optional[str] = None,
    ) -> "Prefix":
        powers = ((base, exponent),) if exponent else ()
        prefix = cls._from_powers(powers)
        # A pickle may supply older labels before a unit system is imported.
        # The first explicit definition takes precedence.
        if (name is not None or symbol is not None) and prefix not in cls._declared:
            prefix._register(name, symbol)
            cls._declared.add(prefix)
        return prefix

    @classmethod
    def _from_powers(
        cls,
        powers: Powers,
        name: Optional[str] = None,
        symbol: Optional[str] = None,
    ) -> "Prefix":
        if powers in cls._known:
            known = cls._known[powers]
            if (name or symbol) and known not in cls._labels:
                known._register(name, symbol)
            return known

        base, exponent = powers[0] if powers else (0, 0)
        if len(powers) > 1:
            # Keep the single-base view for display. A logarithm rounds, so it
            # cannot identify the prefix or participate in later arithmetic.
            exponent = math.fsum(
                float(power) * math.log(factor, base) for factor, power in powers
            )

        self = super().__new__(cls)
        object.__setattr__(self, "_powers", powers)
        object.__setattr__(self, "base", base)
        object.__setattr__(self, "exponent", exponent)
        self._register(name, symbol)
        cls._known[powers] = self
        return self

    def _register(self, name: str | None, symbol: str | None) -> None:
        if name is None and symbol is None:
            return
        if name and self._by_name.get(name, self) is not self:
            raise ValueError(f"A prefix named {name} is already defined")
        if symbol and self._by_symbol.get(symbol, self) is not self:
            raise ValueError(f"A prefix with symbol {symbol} is already defined")

        if self.name:
            del self._by_name[self.name]
        if self.symbol:
            del self._by_symbol[self.symbol]
        self._labels[self] = name, symbol
        if name:
            self._by_name[name] = self
        if symbol:
            self._by_symbol[symbol] = self

    @classmethod
    def resolve_symbol(cls, symbol: str) -> "Prefix":
        """Returns the Prefix with the given symbol"""
        return cls._by_symbol[symbol]

    # Pickle support

    def __reduce__(self) -> tuple[Callable[..., "Prefix"], tuple[Any, ...]]:
        return self._from_powers, (self._powers, self.name, self.symbol)

    def __setstate__(self, state: tuple[None, dict[str, Any]]) -> None:
        """Recover labels carried only in saved slots for an unnamed prefix."""
        if self not in self._labels:
            self._register(state[1]["name"], state[1]["symbol"])

    # JSON support

    def __json__(self) -> Dict[str, Any]:
        if len(self._powers) > 1:
            return {"__measured__": "Prefix", "powers": self._powers}

        return {
            "__measured__": "Prefix",
            "base": self.base,
            "exponent": self.exponent,
            "name": self.name,
            "symbol": self.symbol,
        }

    @classmethod
    def __from_json__(cls, json_object: Dict[str, Any]) -> "Prefix":
        if "powers" in json_object:
            return cls._from_powers(
                tuple(sorted((b, e) for b, e in json_object["powers"] if e))
            )
        return Prefix(json_object["base"], json_object["exponent"])

    # Pydantic support

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source: Type[Any], handler: "GetCoreSchemaHandler"
    ) -> "core_schema.CoreSchema":
        from pydantic_core import core_schema

        return core_schema.no_info_plain_validator_function(
            cls._pydantic_validate,
            serialization=core_schema.plain_serializer_function_ser_schema(
                cls.__json__, when_used="json-unless-none"
            ),
        )

    @classmethod
    def _pydantic_validate(
        cls, value: Union[str, Dict[str, Any], "Prefix"]
    ) -> "Prefix":
        if isinstance(value, dict):
            return cls.__from_json__(value)

        if isinstance(value, str):
            if value not in cls._by_name:
                raise ValueError(f"{value!r} is not a named Prefix")

            return cls._by_name[value]

        if isinstance(value, Prefix):
            return value

        raise ValueError(f"No conversion from {value!r} to Prefix")

    def __repr__(self) -> str:
        if len(self._powers) > 1:
            return " * ".join(repr(Prefix(b, e)) for b, e in self._powers)
        return formatting.prefix_repr(self)

    __str__ = formatting.prefix_str
    _repr_pretty_ = formatting.prefix_pretty
    _repr_html_ = formatting.mathml(formatting.prefix_mathml)

    def _ratio(self) -> tuple[Numeric, Numeric]:
        numerator: Numeric = 1
        denominator: Numeric = 1
        for base, exponent in self._powers:
            if exponent < 0:
                denominator = _mul(denominator, _pow(base, -exponent))
            else:
                numerator = _mul(numerator, _pow(base, exponent))
        return numerator, denominator

    def quantify(self) -> Numeric:
        numerator, denominator = self._ratio()
        return numerator if denominator == 1 else _div(numerator, denominator)

    def _combine(self, other: "Prefix", sign: int) -> "Prefix":
        powers = dict(self._powers)
        for base, exponent in other._powers:
            powers[base] = _add(powers.get(base, 0), sign * exponent)
        return self._from_powers(tuple(sorted((b, e) for b, e in powers.items() if e)))

    @overload
    def __mul__(self, other: "Prefix") -> "Prefix": ...  # pragma: no cover

    @overload
    def __mul__(self, other: "Unit") -> "Unit": ...  # pragma: no cover

    @overload
    def __mul__(self, other: Numeric) -> "Quantity": ...  # pragma: no cover

    def __mul__(
        self, other: Union["Prefix", "Unit", Numeric]
    ) -> Union["Prefix", "Unit", "Quantity"]:
        if isinstance(other, Prefix):
            return self._combine(other, 1)

        from . import One, Unit

        if isinstance(other, Unit):
            return Unit(other.prefix * self, other.factors, other.dimension)

        if isinstance(other, NUMERIC_CLASSES):
            return (other * (self * One)).in_unit(One)

        return NotImplemented

    __rmul__ = __mul__

    def __truediv__(self, other: "Prefix") -> "Prefix":
        if not isinstance(other, Prefix):
            return NotImplemented

        return self._combine(other, -1)

    def __pow__(self, power: int) -> "Prefix":
        return self._from_powers(
            tuple((b, e * power) for b, e in self._powers if power)
        )

    def root(self, degree: int) -> "Prefix":
        """Returns the nth root of this Prefix"""
        if not isinstance(degree, int):
            raise TypeError(f"degree should be an integer, not {type(degree)}")

        if degree == 0:
            return Prefix(0, 0)

        if any(exponent % degree for _, exponent in self._powers):
            raise FractionalDimensionError(degree, self)

        return self._from_powers(tuple((b, int(e // degree)) for b, e in self._powers))
