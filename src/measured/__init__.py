"""
The goal of the `measured` library is to provide a sound foundation for recording and
converting physical quantities, while maintaining the integrity of their units and
dimensions.

While it aims to be the fastest library of its kind, automatically tracking the units
and dimensions of quantities introduces significant overhead.  You can use `measured`
for applications where the accuracy of the units is more important than raw numerical
computing speed.

The public fields of `measured` values are read-only. To change a reading, create
a new [`Quantity`][measured.Quantity] or use arithmetic to compute one.

Each [`Dimension`][measured.Dimension], [`Prefix`][measured.Prefix] and
[`Unit`][measured.Unit] is a singleton within a Python process. Registering aliases
or conversions affects every use of the unit. Defining a fundamental dimension
extends the exponent tuples of existing dimensions with a zero.

For more background on the approach taken by this library, please see the material on
[quantity calculus][1] and [dimensional analysis][2].  `measured` uses the terms
"dimension", "unit", "prefix", and "quantity" in the same way.


[1]: https://en.wikipedia.org/wiki/Quantity_calculus

[2]: https://en.wikipedia.org/wiki/Dimensional_analysis


Examples:

    >>> from measured.si import Meter, Second
    >>> distance = 10 * Meter
    >>> time = 2 * Second
    >>> speed = distance / time
    >>> assert speed == 5 * Meter / Second

Attributes: Fundamental dimensions

    Number (Dimension): the basis of [counting and measuring][1], used to define
        [dimensionless quantities][2]

        [1]: https://en.wikipedia.org/wiki/Number

        [2]: https://en.wikipedia.org/wiki/Dimensionless_quantity

    Length (Dimension): [distance][1] or extent through space

        [1]: https://en.wikipedia.org/wiki/Length

    Time (Dimension): [what clocks read][1], the intervals between events

        [1]: https://en.wikipedia.org/wiki/Time

    Mass (Dimension): how much [matter][1] is in a physical body

        [1]: https://en.wikipedia.org/wiki/Mass

    Charge (Dimension): how strongly matter [interacts with the electric field][1]

        [1]: https://en.wikipedia.org/wiki/Electric_charge

    Temperature (Dimension): the average amount of [kinetic energy][1] in a system

        [1]: https://en.wikipedia.org/wiki/Temperature

    AmountOfSubstance (Dimension): how many [elementary entities][1] are in an object

        [1]: https://en.wikipedia.org/wiki/Mole_(unit)

    LuminousIntensity (Dimension): how strong a [light source][1] is over a volume

        [1]: https://en.wikipedia.org/wiki/Luminous_intensity

    Information (Dimension): how much [entropy][1] is present in a random variable

        [1]: https://en.wikipedia.org/wiki/Information#Information_theory

Attributes: Derived dimensions

    Area (Dimension):

    Volume (Dimension):

    PlaneAngle (Dimension):

    SolidAngle (Dimension):

    Speed (Dimension):

    Acceleration (Dimension):

    Jerk (Dimension):

    Snap (Dimension):

    Crackle (Dimension):

    Pop (Dimension):

    Frequency (Dimension):

    Force (Dimension):

    Energy (Dimension):

    Power (Dimension):

    Current (Dimension):

    Potential (Dimension):

    Capacitance (Dimension):

    Resistance (Dimension):

    Conductance (Dimension):

    Inductance (Dimension):

    MagneticFlux (Dimension):

    MagneticBField (Dimension):

    LuminousFlux (Dimension):

    Illuminance (Dimension):

    RadioactiveDose (Dimension):

    Catalysis (Dimension):



Attributes: Base Prefixes

    IdentityPrefix (Prefix): represents the number 1, expressed as the prefix 0⁰


Attributes: Base Units

    One (Unit): represents the number 1, expressed as a unit of dimension `Number`

Attributes: Logarithms

    Bel (Logarithm): A logarithmic ratio in base 10
    Decibel (Logarithm): 1/10th of a Bel
    Neper (Logarithm): A logarithmic ratio in base _e_

"""

import math
from collections import defaultdict
from decimal import Decimal, localcontext
from functools import lru_cache, total_ordering
from importlib.metadata import version
from itertools import zip_longest
from sys import float_info
from types import MappingProxyType
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    ClassVar,
    Dict,
    Iterable,
    List,
    Mapping,
    Optional,
    Set,
    Tuple,
    Type,
    TypeVar,
    Union,
    cast,
    overload,
)

from . import formatting
from .arithmetic import NUMERIC_CLASSES as NUMERIC_CLASSES
from .arithmetic import Numeric as Numeric
from .arithmetic import _add, _div, _hypot, _mul, _pow, _power_term, _root, _sub
from .immutability import Frozen

if TYPE_CHECKING:  # pragma: no cover
    from pydantic import GetCoreSchemaHandler
    from pydantic_core import core_schema


try:
    from icecream import ic as _ic
except ImportError:  # pragma: no cover

    def _ic(*a: Any) -> Any:
        return None if not a else (a[0] if len(a) == 1 else a)


ic = _ic

__version__ = version("measured")


class FractionalDimensionError(ValueError):
    """Raised when computing the nth root of a Dimension, Prefix, or Unit would result
    in a non-integer dimension"""

    def __init__(self, degree: int, value: Union["Dimension", "Prefix", "Unit"]):
        super().__init__(
            f"Taking the root of degree {degree} of {value} would "
            "result in a fractional exponent"
        )


class Dimension(Frozen):
    """Dimension represents the kind of physical quantity being measured.

    Unless you're doing something really cool, you probably won't instantiate new
    dimensions directly.  Instead, you'll import the base dimensions and combine them
    through multiplication, division, or exponentiation.

    Attributes:
        name (Optional[str]): The name of this dimension, which may not be set in the
            case of complex dimensions

        symbol (Optional[str]): The conventional [dimensional
            analysis](https://en.wikipedia.org/wiki/Dimensional_analysis#Definition)
            symbol of this dimension

        exponents (Tuple[int, ...]): The exponents that define this dimension in terms
            of the fundamental dimensions

    Examples:

        >>> from measured import (
        ...     Number,
        ...     Length,
        ...     Time,
        ...     Mass,
        ...     Current,
        ...     Temperature,
        ...     AmountOfSubstance,
        ...     LuminousIntensity,
        ...     Information
        ... )
        >>> Length.symbol
        'L'
        >>> Length.name
        'length'

        These dimensions form the basis for more complex dimensions, which can be
        produced through multiplication, exponentiation, and division.

        >>> from measured import Area, Volume, Frequency, Speed
        >>> assert Area == Length * Length
        >>> assert Volume == Length**3
        >>> assert Speed == Length / Time
        >>> assert Frequency == Number / Time

        `measured` maintains `Dimension` instances as singletons within a single
        process, so they can be used in both equality and identity tests.

        >>> assert Volume is Length**3

        Dimensions are hashable and may be used as keys in dictionaries.

        >>> lookup = {Volume: 'spacious'}
        >>> lookup[Volume]
        'spacious'

        Dimensions can be serialized in a number of ways, preserving their identity.

        >>> import pickle
        >>> assert pickle.loads(pickle.dumps(Volume)) is Volume

        >>> import json
        >>> from measured.json import MeasuredJSONEncoder, MeasuredJSONDecoder
        >>> json.dumps(Length, cls=MeasuredJSONEncoder)
        '{"__measured__": "Dimension", "name": "length", "symbol": "L", ...}'

        While using `measured`'s [JSON codecs](../serialization), Dimensions may be
        deserialized directly from that JSON representation.

        >>> encoded = json.dumps(Length, cls=MeasuredJSONEncoder)
        >>> json.loads(encoded, cls=MeasuredJSONDecoder)
        Dimension(exponents=(0, 1, 0, 0, 0, 0, 0, 0, 0, 0), name='length', symbol='L')

        With measured's JSON codecs installed, you can omit passing the encoder and
        decoder.

        >>> from measured.json import codecs_installed
        >>> with codecs_installed():
        ...     assert json.loads(json.dumps(Volume)) is Volume
    """

    _known: ClassVar[Dict[Tuple[int, ...], "Dimension"]] = {}
    _fundamental: ClassVar[List["Dimension"]] = []
    _by_name: ClassVar[Dict[str, "Dimension"]] = {}
    _labels: ClassVar[dict["Dimension", tuple[str | None, str | None]]] = {}

    __slots__ = ("_exponents",)
    _exponents: Tuple[int, ...]

    def __new__(
        cls,
        exponents: Tuple[int, ...],
        name: Optional[str] = None,
        symbol: Optional[str] = None,
    ) -> "Dimension":
        # A saved dimension may predate the newest fundamental dimensions.
        # Ignore trailing zeroes so it still resolves to the same instance.
        end = len(exponents)
        while end and not exponents[end - 1]:
            end -= 1
        key = exponents[:end]
        if key in cls._known:
            known = cls._known[key]
            if (name or symbol) and known not in cls._labels:
                known._register(name, symbol)
            return known

        self = super().__new__(cls)
        object.__setattr__(self, "_exponents", key)
        self._register(name, symbol)
        cls._known[key] = self
        return self

    def _register(self, name: str | None, symbol: str | None) -> None:
        if name and self._by_name.get(name, self) is not self:
            raise ValueError(f"A dimension named {name} is already defined")
        if name is not None or symbol is not None:
            self._labels[self] = name, symbol
        if name:
            self._by_name[name] = self

    @property
    def exponents(self) -> Tuple[int, ...]:
        width = len(self._fundamental) + 1
        return self._exponents + (0,) * (width - len(self._exponents))

    @property
    def name(self) -> str | None:
        return self._labels.get(self, (None, None))[0]

    @property
    def symbol(self) -> str | None:
        return self._labels.get(self, (None, None))[1]

    @classmethod
    def fundamental(cls) -> Iterable["Dimension"]:
        """Returns the registered fundamental dimensions

        Fundamental dimensions are not derived from other dimensions, and they will
        always have an `exponents` tuple with a single `1`, like `[0, 0, 1, 0, 0...]`
        (except for `Number`, which is all `0`s).

        The fundamental dimensions are those defined directly using
        [`Dimension.define`][measured.Dimension.define], like those provided by
        `measured`. The `exponents` tuple follows this order, with a trailing
        zero for the next fundamental dimension.
        """
        return list(cls._fundamental)

    @classmethod
    def define(cls, name: str, symbol: str) -> "Dimension":
        """Defines a new fundamental Dimension

        Used by `measured` itself to define the fundamental Dimensions.  You may define
        additional dimensions, but be aware that doing so will change the cardinality of
        the `exponents` tuple for _all_ defined Dimensions.
        """
        index = len(cls._fundamental)
        if index == 0:
            # the first dimension must be Number, with an exponent of zero (identity)
            exponents = tuple([0])
        else:
            # other dimensions start with their exponent at one, and all others zero
            exponents = tuple(([0] * index) + [1])

        # A saved exponent tuple may already have introduced this axis.
        dimension = cls(exponents)
        dimension._register(name, symbol)
        cls._fundamental.append(dimension)
        return dimension

    @classmethod
    def named(cls, name: str) -> "Dimension | None":
        """Return a previously registered named Dimension if it is registered"""
        return cls._by_name.get(name)

    @classmethod
    def derive(
        cls, dimension: "Dimension", name: str, symbol: Optional[str] = None
    ) -> "Dimension":
        """Registers a new named dimension derived from other dimension"""
        dimension._register(name, symbol or str(dimension))
        return dimension

    def unit(self, name: str, symbol: str) -> "Unit":
        """Define a new unit of this dimension"""
        return Unit.define(self, name, symbol)

    def scale(self, zero: "Quantity", name: str, symbol: str) -> "Unit":
        """Define a new scale of this dimension, setting a zero point of another unit"""
        unit = self.unit(name, symbol)
        conversions.translate(unit, zero)
        return unit

    # Pickle support

    def __reduce__(self) -> tuple[type["Dimension"], tuple[Any, ...]]:
        return type(self), (self.exponents, self.name, self.symbol)

    def __setstate__(self, state: tuple[None, dict[str, Any]]) -> None:
        # Slot-based pickles carry labels separately from the exponents.
        # A newer registration in this process takes precedence.
        if self not in self._labels:
            self._register(state[1]["name"], state[1]["symbol"])

    # JSON support

    def __json__(self) -> Dict[str, Any]:
        return {
            "__measured__": "Dimension",
            "name": self.name,
            "symbol": self.symbol,
            "exponents": list(self.exponents),
        }

    @classmethod
    def __from_json__(cls, json_object: Dict[str, Any]) -> "Dimension":
        return Dimension(tuple(json_object["exponents"]))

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
        cls, value: Union[str, Dict[str, Any], "Dimension"]
    ) -> "Dimension":
        if isinstance(value, dict):
            return cls.__from_json__(value)

        if isinstance(value, str):
            if value not in cls._by_name:
                raise ValueError(f"{value!r} is not a named Dimension")

            return cls._by_name[value]

        if isinstance(value, Dimension):
            return value

        raise ValueError(f"No conversion from {value!r} to Dimension")

    __repr__ = formatting.dimension_repr
    __str__ = formatting.dimension_str
    _repr_pretty_ = formatting.dimension_pretty
    _repr_html_ = formatting.mathml(formatting.dimension_mathml)

    # https://en.wikipedia.org/wiki/Dimensional_analysis#Dimensional_homogeneity
    #
    # Only commensurable quantities (physical quantities having the same dimension)
    # may be compared, equated, added, or subtracted.

    def __add__(self, other: "Dimension") -> "Dimension":
        if self is not other:
            return NotImplemented

        return self

    def __sub__(self, other: "Dimension") -> "Dimension":
        if self is not other:
            return NotImplemented

        return self

    # https://en.wikipedia.org/wiki/Dimensional_analysis#Dimensional_homogeneity
    #
    # The dimensions form an [abelian
    # group](https://en.wikipedia.org/wiki/Abelian_group) under multiplication, so:
    # One may take ratios of incommensurable quantities (quantities with different
    # dimensions), and multiply or divide them.

    @staticmethod
    @lru_cache(maxsize=None)
    def _multiply(left: "Dimension", right: "Dimension") -> "Dimension":
        pairs = zip_longest(left._exponents, right._exponents, fillvalue=0)
        return Dimension(tuple(a + b for a, b in pairs))

    def __mul__(self, other: "Dimension") -> "Dimension":
        if not isinstance(other, Dimension):
            return NotImplemented

        return Dimension._multiply(self, other)

    @staticmethod
    @lru_cache(maxsize=None)
    def _divide(left: "Dimension", right: "Dimension") -> "Dimension":
        pairs = zip_longest(left._exponents, right._exponents, fillvalue=0)
        return Dimension(tuple(a - b for a, b in pairs))

    def __truediv__(self, other: "Dimension") -> "Dimension":
        if not isinstance(other, Dimension):
            return NotImplemented

        return Dimension._divide(self, other)

    def __pow__(self, power: int) -> "Dimension":
        if not isinstance(power, int):
            return NotImplemented

        return Dimension(tuple(s * power for s in self._exponents))

    def root(self, degree: int) -> "Dimension":
        """Returns the nth root of this Dimension"""
        if not isinstance(degree, int):
            raise TypeError(f"degree should be an integer, not {type(degree)}")

        if degree == 0:
            return Number

        if any(s % degree for s in self._exponents):
            raise FractionalDimensionError(degree, self)

        return Dimension(tuple(s // degree for s in self._exponents))

    @lru_cache(maxsize=None)
    def as_ratio(self) -> Tuple["Dimension", "Dimension"]:
        """Returns this dimension, split into a numerator and denominator"""
        numerator = tuple(e if e >= 0 else 0 for e in self._exponents)
        denominator = tuple(-e if e < 0 else 0 for e in self._exponents)
        return Dimension(numerator), Dimension(denominator)

    def is_factor(self, other: "Dimension") -> bool:
        """Returns true if this dimension is a factor of the other dimension"""
        if self is other or self is Number:
            return True

        return any(
            mine and theirs and theirs >= mine
            for mine, theirs in zip(self._exponents, other._exponents)
        )


from .prefix import Prefix as Prefix  # noqa: E402

_Magnitude = TypeVar("_Magnitude", bound=Numeric)


class Unit(Frozen):
    """Unit is a predetermined reference amount or definition for a measurable quantity

    `measured` includes a number of well-known units, and additional contributions are
    always welcome.  The SI system of units is covered in the [`measured.si`](../si)
    package.

    Attributes:

        name (Optional[str]): the name of this unit, which may not be set in the case
            of complex derived units

        symbol (Optional[str]): the symbol of this unit, which may not be set in the
            case of complex derived units

        prefix (Prefix): the prefix to multiply this unit by (`IdentityPrefix` for
            unprefixed units)

        factors (Mapping["Unit", int]): a mapping of the base units and their powers
            that make up a compound unit, or `{self: 1}` for base units

    Examples:

        >>> from measured import Length, Time, Speed
        >>> from measured.si import Meter, Second
        >>> Meter.name, Meter.symbol
        ('meter', 'm')

        >>> meter_per_second = Meter / Second
        >>> assert meter_per_second.dimension is Speed
        >>> assert meter_per_second.dimension is Length / Time
        >>> meter_per_second.name, meter_per_second.symbol
        (None, None)

        >>> back_to_meter = (meter_per_second * Second)
        >>> back_to_meter.name, back_to_meter.symbol
        ('meter', 'm')

        >>> assert Meter.factors == {Meter: 1}
        >>> assert Second.factors == {Second: 1}
        >>> assert meter_per_second.factors == {Meter: 1, Second: -1}


        [`Unit`][measured.Unit] values define format specifiers to control how they are
        formatted as strings:

        >>> from measured.si import Meter, Second
        >>> str(Meter / Second)
        'm⋅s⁻¹'
        >>> f"{Meter / Second}"
        'm⋅s⁻¹'
        >>> f"{Meter**2 / Second**2}"
        'm²⋅s⁻²'

        The `/` format specifier presents the unit as a ratio:

        >>> f"{Meter / Second:/}"
        'm/s'
        >>> f"{Meter**2/Second:/}"
        'm²/s'
        >>> f"{Meter**2/Second**2:/}"
        'm²/s²'
    """

    UnitKey = Tuple[Prefix, Tuple[Tuple["Unit", int], ...]]

    _known: ClassVar[Dict[UnitKey, "Unit"]] = {}
    _base: ClassVar[Set["Unit"]] = set()
    _by_name: ClassVar[Dict[str, "Unit"]] = {}
    _by_symbol: ClassVar[Dict[str, "Unit"]] = {}
    _names: ClassVar[dict["Unit", tuple[str, ...]]] = {}
    _symbols: ClassVar[dict["Unit", tuple[str, ...]]] = {}

    __slots__ = ("_order", "prefix", "factors", "dimension")

    _order: int
    prefix: Prefix
    factors: Mapping["Unit", int]
    dimension: Dimension

    def __new__(
        cls,
        prefix: Prefix,
        factors: Mapping["Unit", int],
        dimension: Dimension,
        name: Optional[str] = None,
        symbol: Optional[str] = None,
    ) -> "Unit":
        names = (name,) if name else ()
        symbols = (symbol,) if symbol else ()
        return cls._from_definition(prefix, factors, dimension, names, symbols)

    @classmethod
    def _from_definition(
        cls,
        prefix: Prefix,
        factors: Mapping["Unit", int],
        dimension: Dimension,
        names: tuple[str, ...],
        symbols: tuple[str, ...],
    ) -> "Unit":
        # The key and the ordered factors must describe the same snapshot.
        parts = dict(factors)
        key = cls._build_key(prefix, parts)
        if key in cls._known:
            known = cls._known[key]
            if known.dimension is not dimension:
                raise ValueError("These factors already define a different dimension")
            if (names or symbols) and not known.names and not known.symbols:
                known._register(names, symbols)
            return known

        if not parts:
            # Base units serialize without their self-reference. A matching
            # name alone cannot identify a unit from a different registry.
            symbol = symbols[0] if symbols else ""
            base = cls._by_name.get(names[0]) if names else cls._by_symbol.get(symbol)
            if (
                base is not None
                and base.dimension is dimension
                and base.prefix is prefix
                and base.factors == {base: 1}
                and (not symbol or cls._by_symbol.get(symbol, base) is base)
            ):
                return base

        self = super().__new__(cls)
        if not parts:
            parts[self] = 1
            key = cls._build_key(prefix, parts)
        object.__setattr__(self, "_order", len(cls._known))
        object.__setattr__(self, "prefix", prefix)
        object.__setattr__(self, "factors", MappingProxyType(parts))
        object.__setattr__(self, "dimension", dimension)
        self._register(names, symbols)
        cls._known[key] = self
        return self

    @classmethod
    def _build_key(cls, prefix: Prefix, factors: Mapping["Unit", int]) -> UnitKey:
        factor_key = tuple(sorted(factors.items(), key=lambda pair: id(pair[0])))
        return (prefix, factor_key)

    @classmethod
    def base(cls) -> Iterable["Unit"]:
        return list(cls._base)

    @classmethod
    def define(cls, dimension: Dimension, name: str, symbol: str) -> "Unit":
        """Defines a new base unit"""
        # A pickle may have introduced this base before its system was imported.
        unit = cls(IdentityPrefix, {}, dimension, name, symbol)
        if (
            unit in cls._base
            or unit.name != (name or None)
            or unit.symbol != (symbol or None)
        ):
            raise ValueError(f"A unit named {name or symbol} is already defined")
        cls._base.add(unit)
        return unit

    @classmethod
    def derive(cls, unit: "Unit", name: str, symbol: str) -> "Unit":
        """Registers a new named unit derived from other units"""
        unit.alias(name=name, symbol=symbol)
        return unit

    @classmethod
    def named(cls, name: str) -> "Unit":
        """Returns the unit with the given name"""
        return cls._by_name[name]

    @classmethod
    def resolve_symbol(cls, symbol: str) -> "Unit":
        """Returns the unit with the given (possibly prefixed) symbol"""
        if symbol in cls._by_symbol:
            return cls._by_symbol[symbol]

        for i in range(1, len(symbol)):
            try:
                prefix = Prefix.resolve_symbol(symbol[:i])
                unit = cls._by_symbol[symbol[i:]]
            except KeyError:
                continue

            return prefix * unit

        if symbol in cls._by_name:
            return cls._by_name[symbol]

        raise KeyError(f"No unit (or prefixed unit) matching {symbol!r}")

    def equals(self, other: "Quantity") -> None:
        """Defines a conversion between this Unit and another"""
        if other.unit == self and self is not One:
            raise ValueError("No need to define conversions for a unit and itself")
        conversions.equate(1 * self, other)

    def alias(self, name: Optional[str] = None, symbol: Optional[str] = None) -> None:
        """Adds an alternative name and/or symbol to the unit"""
        self._register((name,) if name else (), (symbol,) if symbol else ())

    def _register(self, names: tuple[str, ...], symbols: tuple[str, ...]) -> None:
        # A rejected alias must leave the entire registration untouched.
        for name in names:
            if self._by_name.get(name, self) is not self:
                raise ValueError(f"A unit named {name} is already defined")

        for symbol in symbols:
            if self._by_symbol.get(symbol, self) is not self:
                raise ValueError(f"A unit with symbol {symbol} is already defined")
            if " " in symbol:
                raise ValueError(f"{symbol!r} will not be parsable if it has spaces.")

        for name in names:
            if name not in self._by_name:
                self._names[self] = self.names + (name,)
                self._by_name[name] = self

        for symbol in symbols:
            if symbol not in self._by_symbol:
                self._symbols[self] = self.symbols + (symbol,)
                self._by_symbol[symbol] = self

    @property
    def names(self) -> tuple[str, ...]:
        return self._names.get(self, ())

    @property
    def symbols(self) -> tuple[str, ...]:
        return self._symbols.get(self, ())

    @property
    def name(self) -> Optional[str]:
        names = self.names
        return names[0] if names else None

    @property
    def symbol(self) -> Optional[str]:
        symbols = self.symbols
        return symbols[0] if symbols else None

    # Pickle support

    def _constructor_factors(self) -> dict["Unit", int]:
        return {} if self.factors == {self: 1} else dict(self.factors)

    def __reduce__(self) -> tuple[Callable[..., "Unit"], tuple[Any, ...]]:
        return self._from_definition, (
            self.prefix,
            self._constructor_factors(),
            self.dimension,
            self.names,
            self.symbols,
        )

    def __setstate__(self, state: object) -> None:
        """Keep current aliases and registration order when loading saved slots."""

    # JSON support

    def __json__(self) -> Dict[str, Any]:
        return {
            "__measured__": "Unit",
            "name": self.name,
            "symbol": self.symbol,
            "dimension": self.dimension.__json__(),
            "prefix": self.prefix.__json__()
            if self.prefix is not IdentityPrefix
            else None,
            "factors": (
                None
                if self.factors == {self: 1}
                else [(unit.__json__(), power) for unit, power in self.factors.items()]
            ),
        }

    def _quantity_json_unit(self) -> Union[str, Dict[str, Any]]:
        from .parsing import ParseError

        # A prefix and symbol can spell a different unit, as in centi-day and
        # candela. Keep the short form only when the parser agrees.
        spelling = str(self)
        try:
            # ASCII letters always form a single symbol in the unit grammar.
            parsed = (
                Unit.resolve_symbol(spelling)
                if spelling.isascii() and spelling.isalpha()
                else Unit.parse(spelling)
            )
        except (ParseError, KeyError):
            return self.__json__()
        return spelling if parsed is self else self.__json__()

    @classmethod
    def __from_json__(cls, json_object: Dict[str, Any]) -> "Unit":
        if not json_object["factors"]:
            if json_object["name"] is None:
                return cls._by_symbol[json_object["symbol"]]
            return cls._by_name[json_object["name"]]

        # JSON object hooks decode nested values before their parents. Pydantic
        # passes the same values as dictionaries.
        prefix = json_object["prefix"] or IdentityPrefix
        if isinstance(prefix, dict):
            prefix = Prefix.__from_json__(prefix)

        unit = One
        for factor, power in json_object["factors"]:
            if isinstance(factor, dict):
                factor = cls.__from_json__(factor)
            elif isinstance(factor, str):
                factor = cls.named(factor)
            unit *= factor**power
        return prefix * unit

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
    def _pydantic_validate(cls, value: Union[str, Dict[str, Any], "Unit"]) -> "Unit":
        if isinstance(value, dict):
            return cls.__from_json__(value)

        if isinstance(value, str):
            if value not in cls._by_name:
                raise ValueError(f"{value!r} is not a named Unit")

            return cls._by_name[value]

        if isinstance(value, Unit):
            return value

        raise ValueError(f"No conversion from {value!r} to Unit")

    __repr__ = formatting.unit_repr
    __str__ = formatting.unit_str
    __format__ = formatting.unit_format
    _repr_pretty_ = formatting.unit_pretty
    _repr_html_ = formatting.mathml(formatting.unit_mathml)

    @classmethod
    def parse(cls, string: str) -> "Unit":
        """
        Parses a unit from a string.

        Examples:

            It is important to import any modules of units you will be parsing.  Units
            and their symbols are registered when they are first imported and created.

            >>> from measured import Unit, si

            Integer and floating point quantities can be parsed, along with units of
            any complexity.

            >>> meter_per_second = Unit.parse('m/s')
            >>> meter_per_second.dimension is Speed
            True
            >>> amperes_cubed_per_area = Unit.parse('A³/m²')
            >>> from measured.si import Meter, Ampere
            >>> amperes_cubed_per_area is Ampere**3/Meter**2
            True
            >>> str(amperes_cubed_per_area)
            'C³⋅s⁻³⋅m⁻²'

            Measured can parse any unit in the same format it produces with `str`, but
            also understands easier-to-type versions:

            >>> assert Unit.parse('m^2/s') == Unit.parse('m²⋅s⁻¹')
            >>> assert Unit.parse('m^2*s') == Unit.parse('m²⋅s')
        """
        return cast(Unit, parser.parse(string, start="unit"))

    @classmethod
    def _simplify(cls, factors: Mapping["Unit", int]) -> Dict["Unit", int]:
        simplified = {
            unit: exponent
            for unit, exponent in factors.items()
            if unit is not One and exponent != 0
        }
        return simplified or {One: 1}

    @lru_cache(maxsize=None)
    def quantify(self) -> "Quantity":
        """Produce a Quantity of this Unit, including the Prefix.

        Examples:

            >>> from measured.si import Kilo, Meter
            >>> assert Kilo * Meter != 1000 * Meter
            >>> assert 1 * Kilo * Meter == 1000 * Meter
            >>> assert (Kilo * Meter).quantify() == 1000 * Meter
        """
        return self.prefix.quantify() * self._unprefixed()

    @lru_cache(maxsize=None)
    def _unprefixed(self) -> "Unit":
        return Unit(IdentityPrefix, self.factors, self.dimension)

    def __add__(self, other: "Unit") -> "Unit":
        if self is not other:
            return NotImplemented

        return self

    def __sub__(self, other: "Unit") -> "Unit":
        if self is not other:
            return NotImplemented

        return self

    @staticmethod
    @lru_cache(maxsize=None)
    def _multiply(left: "Unit", right: "Unit") -> "Unit":
        dimension = left.dimension * right.dimension
        prefix = left.prefix * right.prefix

        factors: Dict["Unit", int] = defaultdict(int, left.factors)
        for unit, exponent in right.factors.items():
            factors[unit] += exponent
        factors = left._simplify(factors)

        return Unit(prefix, factors, dimension)

    @overload
    def __mul__(self, other: "Unit") -> "Unit": ...  # pragma: no cover

    @overload
    def __mul__(self, other: Numeric) -> "Quantity": ...  # pragma: no cover

    @overload
    def __mul__(
        self, other: list[_Magnitude] | tuple[Numeric, ...] | range
    ) -> "Quantities": ...  # pragma: no cover

    def __mul__(
        self,
        other: Union["Unit", Numeric, list[_Magnitude], tuple[Numeric, ...], range],
    ) -> Union["Unit", "Quantity", "Quantities"]:
        if isinstance(other, NUMERIC_CLASSES):
            return Quantity(other, self)

        if isinstance(other, Unit):
            return Unit._multiply(self, other)

        if isinstance(other, (list, tuple, range)):
            return Quantities(other, self)

        return NotImplemented

    __rmul__ = __mul__

    @staticmethod
    @lru_cache(maxsize=None)
    def _divide(left: "Unit", right: "Unit") -> "Unit":
        dimension = left.dimension / right.dimension
        prefix = left.prefix / right.prefix

        factors: Dict["Unit", int] = defaultdict(int, left.factors)
        for unit, exponent in right.factors.items():
            factors[unit] -= exponent
        factors = left._simplify(factors)

        return Unit(prefix, factors, dimension)

    def __truediv__(self, other: "Unit") -> "Unit":
        if not isinstance(other, Unit):
            return NotImplemented

        return Unit._divide(self, other)

    def __pow__(self, power: int) -> "Unit":
        if not isinstance(power, int):
            return NotImplemented

        dimension = self.dimension**power
        prefix = self.prefix**power

        factors = self._simplify(
            {unit: exponent * power for unit, exponent in self.factors.items()}
        )
        return Unit(prefix, factors, dimension)

    def root(self, degree: int) -> "Unit":
        """Returns the nth root of this Unit"""
        if not isinstance(degree, int):
            raise TypeError(f"degree should be an integer, not {type(degree)}")

        if degree == 0:
            return One

        dimension = self.dimension.root(degree)
        prefix = self.prefix.root(degree)

        if any(
            exponent % degree
            for unit, exponent in self.factors.items()
            if unit is not One
        ):
            raise FractionalDimensionError(degree, self)

        factors = self._simplify(
            {unit: exponent // degree for unit, exponent in self.factors.items()}
        )
        return Unit(prefix, factors, dimension)

    @lru_cache(maxsize=None)
    def as_ratio(self) -> Tuple["Unit", "Unit"]:
        """Returns this unit, split into a numerator and denominator"""
        # Distinct units can cancel in the dimension while remaining on opposite
        # sides of the ratio. Splitting that dimension would cache the wrong units.
        numerator = denominator = One
        for factor, exponent in self.factors.items():
            if exponent > 0:
                numerator *= factor**exponent
            else:
                denominator *= factor**-exponent
        return self.prefix * numerator, denominator


@total_ordering
class Quantity:
    """Quantity represents a quantity of some Unit

    Attributes:

        magnitude (int | float): the quantity

        unit (Unit): the [`Unit`][measured.Unit]

    Examples:

        All of the arithmetic operations are supported between Quantities.
        Multiplication and division with [`Unit`][measured.Unit], `int`, and `float`
        are also supported.

        >>> from measured.si import Meter, Second
        >>> assert 2 * Meter + 3 * Meter == 5 * Meter
        >>> assert 3 * Meter - 1 * Meter == 2 * Meter
        >>> assert (2 * Meter) / (1 * Second) == 2 * Meter / Second
        >>> assert 10 * Meter / 2 == 5 * Meter
        >>> assert 10 * Meter * 2 == 20 * Meter
        >>> assert (10 * Meter)**2 == 100 * Meter**2

        Keep an eye on Python's operator precedence, which may lead to surprising
        results.  Consider the following:

        >>> assert (2 * Meter / 1 * Second) != (2 * Meter) / (1 * Second)

        In the above example, the order of operations on the left is:

        * `2 * Meter` → `Quantity(2, Meter)`
        * `Quantity(2, Meter) / 1` → `Quantity(2, Meter)`
        * `Quantity(2, Meter) * Second` → `Quantity(2, Meter * Second)`

        But on the right, the order is:

        * `2 * Meter` → `Quantity(2, Meter)`
        * `1 * Second` → `Quantity(1, Second)`
        * `Quantity(2, Meter) / Quantity(1, Second)` → `Quantity(2, Meter / Second)`

        [`Quantity`][measured.Quantity] values define format specifiers to control how
        they are formatted as strings:

        >>> from measured.si import Meter, Second
        >>> str(5 * Meter / Second)
        '5 m⋅s⁻¹'
        >>> f"{5 * Meter / Second}"
        '5 m⋅s⁻¹'
        >>> f"{5 * Meter**2 / Second**2}"
        '5 m²⋅s⁻²'

        When formatting a [`Quantity`][measured.Quantity], you can specify two separate
        format specifiers, separated by a `:`.  The first specifier is used to format
        the `magnitude`, and the second is used to format the `unit` (see
        [`Unit`][measured.Unit] for more information about the available specifiers).

        Specifying both the magnitude and unit format:

        >>> f"{5.1234 * Meter / Second:.2f:/}"
        '5.12 m/s'

        Specifying only the magnitude's format:

        >>> f"{5.1234 * Meter / Second:.2f}"
        '5.12 m⋅s⁻¹'

        Specifying only the unit's format:

        >>> f"{5.1234 * Meter / Second::/}"
        '5.1234 m/s'

    """

    # Every arithmetic result constructs a Quantity. Read-only properties
    # keep the two slot writes in the constructor as ordinary assignments.
    __slots__ = ("_magnitude", "_unit")

    _magnitude: Numeric
    _unit: Unit

    def __init__(self, magnitude: Numeric, unit: Union[Unit, str]) -> None:
        self._magnitude = magnitude
        if type(unit) is not Unit and isinstance(unit, str):
            unit = Unit.parse(unit)
        self._unit = unit

    @property
    def magnitude(self) -> Numeric:
        return self._magnitude

    @property
    def unit(self) -> Unit:
        return self._unit

    def __reduce__(self) -> tuple[type["Quantity"], tuple[Numeric, Unit]]:
        return type(self), (self._magnitude, self._unit)

    def __setstate__(self, state: tuple[None, dict[str, Any]]) -> None:
        # Slot pickles store the public attribute names.
        if hasattr(self, "_unit"):
            raise AttributeError("Cannot restore over an existing Quantity")
        _, fields = state
        self.__init__(fields["magnitude"], fields["unit"])

    def unprefixed(self) -> "Quantity":
        """Reduces this Quantity into a new Quantity expressed only in base units
        without any Prefixes"""
        return self.in_unit(self.unit._unprefixed())

    def in_unit(self, other: Unit) -> "Quantity":
        """Convert this Quantity into another unit.

        On rational scales, conversion, comparison, addition and subtraction
        use a float's shortest decimal or a simpler fraction that rounds to
        it, such as one third. Integral and subnormal floats keep their exact
        value. Only the final result rounds to the output type.
        Several readings can round to the same float, so a round trip can
        change the result. Use `Decimal` for an exact decimal input.
        """
        return conversions.convert(self, other)

    # JSON support

    def __json__(self) -> Dict[str, Any]:
        magnitude: Union[Numeric, str] = self.magnitude
        if isinstance(magnitude, Decimal):
            magnitude = str(magnitude)
        unit = self.unit
        encoded = unit._quantity_json_unit()
        payload: Dict[str, Any] = {
            "__measured__": "Quantity",
            "magnitude": magnitude,
            "unit": encoded,
        }

        # A reader can have a registered symbol where the writer inferred a
        # prefix. For example, US units give "hh" (hectohour) the meaning hand.
        if (
            isinstance(encoded, str)
            and unit.prefix is not IdentityPrefix
            and not unit.symbol
        ):
            payload["unit_definition"] = {
                "prefix": {"powers": unit.prefix._powers},
                "factors": [
                    (factor.name or factor.__json__(), power)
                    for factor, power in unit.factors.items()
                ],
            }
        return payload

    @classmethod
    def __from_json__(cls, json_object: Dict[str, Any]) -> "Quantity":
        magnitude = json_object["magnitude"]
        if isinstance(magnitude, str):
            magnitude = Decimal(magnitude)
        unit = json_object.get("unit_definition", json_object["unit"])
        if isinstance(unit, dict):
            unit = Unit.__from_json__(unit)
        return Quantity(magnitude, unit)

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
        cls, value: Union[str, Dict[str, Any], "Quantity"]
    ) -> "Quantity":
        if isinstance(value, dict):
            return cls.__from_json__(value)

        if isinstance(value, Quantity):
            return value

        raise ValueError(f"No conversion from {value!r} to Quantity")

    # SQLAlchemy support

    def __composite_values__(self) -> Tuple[Numeric, str]:
        """Return the magnitude and unit string in constructor order.

        [SQLAlchemy](https://docs.sqlalchemy.org/en/20/orm/composites.html)
        uses these two columns to reconstruct the quantity when it loads a row.
        """
        return self.magnitude, str(self.unit)

    __repr__ = formatting.quantity_repr
    __str__ = formatting.quantity_str
    __format__ = formatting.quantity_format
    _repr_pretty_ = formatting.quantity_pretty
    _repr_html_ = formatting.mathml(formatting.quantity_mathml)

    @classmethod
    def parse(cls, string: str) -> "Quantity":
        """
        Parses a quantity from a string.

        Examples:

            It is important to import any modules of units you will be parsing.  Units
            and their symbols are registered when they are first imported and created.

            >>> from measured import Quantity, si

            Integer and floating point quantities can be parsed, along with units of
            any complexity.

            >>> distance = Quantity.parse('5200 m')
            >>> speed = Quantity.parse('5.2e2 m/s')
            >>> time = distance / speed
            >>> str(time)
            '10.0 s'
            >>> amperes_cubed_per_area = Quantity.parse('2 A³/m²')
            >>> str(amperes_cubed_per_area)
            '2 C³⋅s⁻³⋅m⁻²'

            Measured can parse any unit in the same format it produces with `str`, but
            also understands easier-to-type versions:

            >>> assert Quantity.parse('2 m^2/s') == Quantity.parse('2 m²⋅s⁻¹')
            >>> assert Quantity.parse('2 m^2*s') == Quantity.parse('2 m²⋅s')
        """
        return cast(Quantity, parser.parse(string, start="quantity"))

    def __hash__(self) -> int:
        # A conversion may be registered after either quantity becomes a
        # dictionary key. Only the dimension is invariant across every
        # possible scale and offset, including ones registered later.
        return hash(self.unit.dimension)

    def __add__(self, other: "Quantity") -> "Quantity":
        if isinstance(other, Quantity):
            return conversions.combine(self, other, subtract=False)

        return NotImplemented

    def __sub__(self, other: "Quantity") -> "Quantity":
        if isinstance(other, Quantity):
            return conversions.combine(self, other, subtract=True)

        return NotImplemented

    def __mul__(self, other: Union["Quantity", "Unit", Numeric]) -> "Quantity":
        if type(other) is Quantity and type(self) is Quantity:
            x, y = self._magnitude, other._magnitude
            left_unit, right_unit = self._unit, other._unit
        elif isinstance(other, Quantity):
            x, y = self.magnitude, other.magnitude
            left_unit, right_unit = self.unit, other.unit
        elif isinstance(other, Unit):
            return Quantity(self.magnitude, self.unit * other)
        elif isinstance(other, NUMERIC_CLASSES):
            return Quantity(_mul(self.magnitude, other), self.unit)
        else:
            return NotImplemented

        if (type(x) is int or type(x) is float) and (
            type(y) is int or type(y) is float
        ):
            product = x * y
        else:
            product = _mul(x, y)
        return Quantity(product, left_unit * right_unit)

    __rmul__ = __mul__

    def __truediv__(self, other: Union["Quantity", "Unit", Numeric]) -> "Quantity":
        if type(other) is Quantity and type(self) is Quantity:
            x, y = self._magnitude, other._magnitude
            left_unit, right_unit = self._unit, other._unit
        elif isinstance(other, Quantity):
            x, y = self.magnitude, other.magnitude
            left_unit, right_unit = self.unit, other.unit
        elif isinstance(other, Unit):
            return Quantity(self.magnitude, self.unit / other)
        elif isinstance(other, NUMERIC_CLASSES):
            return Quantity(_div(self.magnitude, other), self.unit)
        else:
            return NotImplemented

        if (type(x) is int or type(x) is float) and (
            type(y) is int or type(y) is float
        ):
            try:
                quotient = x / y
            except OverflowError:
                # Converting an integer can overflow even when the quotient fits.
                pass
            else:
                return Quantity(quotient, left_unit / right_unit)
        return Quantity(_div(x, y), left_unit / right_unit)

    def __rtruediv__(self, other: Numeric) -> "Quantity":
        if isinstance(other, NUMERIC_CLASSES):
            return Quantity(_div(other, self.magnitude), self.unit**-1)

        return NotImplemented

    def __pow__(self, power: int) -> "Quantity":
        # Decimal treats zero to the zeroth power as an invalid operation.
        if power == 0:
            return 1 * One
        return Quantity(_pow(self.magnitude, power), self.unit**power)

    def root(self, degree: int) -> "Quantity":
        """Returns the nth root of this Quantity"""
        if degree == 0:
            return 1 * One
        unit = self.unit.root(degree)
        return Quantity(_root(self.magnitude, degree), unit)

    def __neg__(self) -> "Quantity":
        return Quantity(-self.magnitude, self.unit)

    def __pos__(self) -> "Quantity":
        return Quantity(+self.magnitude, self.unit)

    def __abs__(self) -> "Quantity":
        absolute = abs(self.magnitude)
        assert isinstance(absolute, NUMERIC_CLASSES)
        return Quantity(absolute, self.unit)

    def __eq__(self, other: Any) -> bool:
        if type(self) is Quantity and type(other) is Quantity:
            if self._unit is other._unit:
                x, y = self._magnitude, other._magnitude
                if type(x) is type(y):
                    return x == y
        elif isinstance(other, Level):
            other = other.quantify()
        elif not isinstance(other, Quantity):
            return NotImplemented

        try:
            left, right = conversions.comparable(self, other)
        except conversions.ConversionNotFound:
            return NotImplemented
        return left == right

    def __lt__(self, other: Any) -> bool:
        if type(self) is Quantity and type(other) is Quantity:
            if self._unit is other._unit:
                x, y = self._magnitude, other._magnitude
                if type(x) is type(y):
                    return x < y
        elif isinstance(other, Level):
            other = other.quantify()
        elif not isinstance(other, Quantity):
            return NotImplemented

        try:
            left, right = conversions.comparable(self, other)
        except conversions.ConversionNotFound:
            return NotImplemented
        return left < right

    def level(self, unit: "LogarithmicUnit") -> "Level":
        return unit.level(self)


class _LogarithmicName(Frozen):
    __slots__ = ("__weakref__",)

    _aliases: ClassVar[dict["_LogarithmicName", tuple[str | None, str | None]]] = {}

    def _register_alias(self, name: str | None, symbol: str | None) -> None:
        if name is not None or symbol is not None:
            # A pickle may supply a missing label but cannot replace a local one.
            self._aliases.setdefault(self, (name, symbol))

    @property
    def name(self) -> Optional[str]:
        return self._aliases.get(self, (None, None))[0]

    @property
    def symbol(self) -> Optional[str]:
        return self._aliases.get(self, (None, None))[1]


class Logarithm(_LogarithmicName):
    """A `Logarithm` forms a family of [`LogarithmicUnits`][measured.LogarithmicUnit],
    which measures the _ratio_ of a measured [`Quantity`][measured.Quantity] to a
    reference [`Quantity`][measured.Quantity] on a logarithmic scale.  Commonly used
    logarithms include the `Decibel` (base 10) and the `Neper` (base _e_)

    The logarithm is not a unit itself, but rather a family of units, each with a
    specific reference [`Quantity`][measured.Quantity].  For example, the unit `dBW`,
    commonly used in electrical and communications applications, measures the ratio of a
    `Power` quantity against the reference value 1 Watt, in increments of 10 (the base)
    to the 1/10th power (the deci- prefix).

    A bel represents a tenfold increase in power. A neper represents an
    _e_-fold increase in field amplitude, so power increases by _e_².

    Examples:

        Use a `Logarithm`, like `Decibel`, to _create_ a new
        [`LogarithmicUnit`][measured.LogarithmicUnit] based on a reference value.  In
        the example below, the reference value is 1 Watt:

        >>> from measured import Decibel
        >>> from measured.si import Watt
        >>> dBW = Decibel[1 * Watt]

        The `dBW` unit may now be used to produces [`Levels`][measured.Level] that may
        be used in operations with Quantities of the same dimension (`Power`, in this
        case):

        >>> assert 100 * Watt == 20 * dBW
    """

    _known: ClassVar[Dict[Tuple[float, Prefix], "Logarithm"]] = {}
    __slots__ = ("base", "prefix")

    base: float
    prefix: Prefix

    def __new__(
        cls,
        base: float,
        prefix: Prefix = Prefix(0, 0),
        name: Optional[str] = None,
        symbol: Optional[str] = None,
    ) -> "Logarithm":
        key = (base, prefix)
        if key in cls._known:
            known = cls._known[key]
            known._register_alias(name, symbol)
            return known

        self = super().__new__(cls)
        object.__setattr__(self, "base", base)
        object.__setattr__(self, "prefix", prefix)
        self._register_alias(name, symbol)
        cls._known[key] = self
        return self

    def __reduce__(self) -> tuple[type["Logarithm"], tuple[Any, ...]]:
        return type(self), (self.base, self.prefix, self.name, self.symbol)

    def alias(self, name: str, symbol: str) -> "Logarithm":
        """Gives a name and symbol to this Logarithm"""
        self._aliases[self] = name, symbol
        return self

    __repr__ = formatting.logarithm_repr
    __str__ = formatting.logarithm_str
    _repr_pretty_ = formatting.logarithm_pretty
    _repr_html_ = formatting.mathml(formatting.logarithm_mathml)

    def __mul__(self, other: Prefix) -> "Logarithm":
        if isinstance(other, Prefix):
            return Logarithm(self.base, prefix=self.prefix * other)

        return NotImplemented

    __rmul__ = __mul__

    def __getitem__(self, reference: Quantity) -> "LogarithmicUnit":
        return LogarithmicUnit(self, reference)

    @property
    def _scale(self) -> Numeric:
        # Nepers measure field amplitude. Power varies as its square, including
        # when a prefix scales the neper.
        power_exponent = 2 if self.base == math.e else 1
        return _mul(power_exponent, self.prefix.quantify())

    def _value(
        self, magnitude: Numeric, reference: Numeric, power_ratio: int
    ) -> Numeric:
        if isinstance(reference, Decimal):
            magnitude = Decimal(str(magnitude))
        exponent = _div(_mul(magnitude, self._scale), power_ratio)
        # Fold the reference into the exponent only when the ratio would
        # leave the normal float range. A zero level should give the exact
        # reference without a trip through its logarithm.
        if isinstance(exponent, float) and abs(
            exponent * math.log(self.base)
        ) > -math.log(float_info.min):
            exponent += math.log(reference, self.base)
            return self.base**exponent
        return _mul(reference, _pow(self.base, exponent))

    def _magnitude(self, ratio: Numeric, power_ratio: int = 1) -> Numeric:
        if isinstance(ratio, Decimal):
            if ratio <= 0:
                raise ValueError("math domain error")
            logarithm = ratio.log10() / Decimal(self.base).log10()
            return _mul(_div(power_ratio, self._scale), logarithm)
        return _mul(_div(power_ratio, self._scale), math.log(ratio, self.base))

    def _combine(self, left: Numeric, right: Numeric, *, subtract: bool) -> Numeric:
        # Factor out the larger power so only the gap needs exponentiating.
        # Equal infinite levels have a zero gap, but infinity minus
        # infinity would produce NaN or raise InvalidOperation.
        if left == right:
            gap = (
                Decimal(0)
                if isinstance(left, Decimal) or isinstance(right, Decimal)
                else 0
            )
        else:
            gap = _sub(right, left)
        if (self.base > 1 and gap > 0) or (self.base < 1 and gap < 0):
            if subtract:
                raise ValueError("math domain error")
            left, gap = right, -gap

        if isinstance(gap, Decimal):
            exponent = Decimal(_mul(gap, self._scale))
            # Decimal has no expm1. Allow one extra working precision for
            # cancellation. Below that scale the linear term suffices.
            with localcontext() as context:
                precision = context.prec + 4
                context.prec = 2 * precision
                if subtract and exponent.adjusted() < -precision:
                    power = -exponent * Decimal(self.base).ln()
                else:
                    ratio = Decimal(self.base) ** exponent
                    power = 1 - ratio if subtract else 1 + ratio
            return _add(left, self._magnitude(power))

        scale = float(self._scale) * math.log(self.base)
        # expm1 keeps the remainder when two powers are nearly equal.
        if subtract:
            adjustment = math.log(-math.expm1(gap * scale))
        else:
            adjustment = math.log1p(math.exp(gap * scale))
        return float(left) + adjustment / scale


class LogarithmicUnit(_LogarithmicName):
    """A `LogarithmicUnit` represents a _ratio_ of a measured
    [`Quantity`][measured.Quantity] to a reference [`Quantity`][measured.Quantity] on a
    logarithmic scale.

    Examples:

        You may construct a `LogarithmicUnit` by applying the reference quantity as a
        "suffix" (using Python's indexing operator `[]`) to the
        [`Logarithm`][measured.Logarithm] in question:

        >>> from measured import Decibel
        >>> from measured.si import Watt, Milli
        >>> dBW = Decibel[1 * Watt]
        >>> dBm = Decibel[1 * Milli * Watt]
        >>> assert dBm is not dBW

        `LogarithmicUnits` create [`Levels`][measured.Level] through multiplication:

        >>> level = 20 * dBW

        A [`Level`][measured.Level] is analogous to a [`Quantity`][measured.Quantity]:

        >>> level.magnitude
        20
        >>> level.unit is dBW
        True
        >>> 100 * Watt == level
        True
    """

    _known: ClassVar[Dict[Tuple[Logarithm, Unit, Numeric], "LogarithmicUnit"]] = {}
    __slots__ = ("logarithm", "reference")

    logarithm: Logarithm
    reference: Quantity

    def __new__(
        cls,
        logarithm: Logarithm,
        reference: Quantity,
        name: Optional[str] = None,
        symbol: Optional[str] = None,
    ) -> "LogarithmicUnit":
        # Equal temperature readings can have different zeros. A ratio
        # depends on the reference scale as well as the reference point.
        reference = reference.unprefixed()
        key = (logarithm, reference.unit, reference.magnitude)
        if key in cls._known:
            known = cls._known[key]
            known._register_alias(name, symbol)
            return known

        self = super().__new__(cls)
        object.__setattr__(self, "logarithm", logarithm)
        object.__setattr__(self, "reference", reference)
        self._register_alias(name, symbol)
        cls._known[key] = self
        return self

    def __reduce__(self) -> tuple[type["LogarithmicUnit"], tuple[Any, ...]]:
        return type(self), (self.logarithm, self.reference, self.name, self.symbol)

    def alias(self, name: str, symbol: str) -> "LogarithmicUnit":
        """Gives a name and symbol to this LogarithmicUnit"""
        # Unpickling can register the alias before the defining module runs.
        registered = self._aliases.get(self, (None, None))
        if registered == (name, symbol):
            return self
        if any(registered):
            raise ValueError(
                f"Cannot register {(name, symbol)!r}. This logarithmic unit "
                f"already has the alias {registered!r}."
            )
        self._aliases[self] = name, symbol
        return self

    @property
    def power_ratio(self) -> int:
        """Indicates whether the reference quantity is a power (1) or root-power (2)
        quantity"""
        if self.reference.unit.dimension in ROOT_POWER_DIMENSIONS:
            return 2
        return 1

    __repr__ = formatting.logarithmic_unit_repr
    __str__ = formatting.logarithmic_unit_str
    _repr_pretty_ = formatting.logarithmic_unit_pretty
    _repr_html_ = formatting.mathml(formatting.logarithmic_unit_mathml)

    def __mul__(self, magnitude: Numeric) -> "Level":
        return Level(magnitude, self)

    __rmul__ = __mul__

    def level(self, quantity: Quantity) -> "Level":
        reading = quantity.in_unit(self.reference.unit).magnitude
        reference = self.reference.magnitude
        try:
            ratio = _div(reading, reference)
        except OverflowError:
            # Dividing integers raises where float division returns infinity.
            ratio = math.inf
        if isinstance(ratio, float) and (
            abs(ratio) < float_info.min or math.isinf(ratio)
        ):
            magnitude = _sub(
                self.logarithm._magnitude(reading, self.power_ratio),
                self.logarithm._magnitude(reference, self.power_ratio),
            )
        else:
            magnitude = self.logarithm._magnitude(ratio, self.power_ratio)
        return Level(magnitude, self)


class Level(Frozen):
    """A `Level` is analogous to a [`Quantity`][measured.Quantity], but represents a
    ratio of a quantity to a reference quantity.  The reference quantity is captured by
    the [`LogarithmicUnit`][measured.LogarithmicUnit].

    Attributes:

        magnitude (int | float): the quantity

        unit (LogarithmicUnit): the [`LogarithmicUnit`][measured.LogarithmicUnit]
    """

    __slots__ = ("magnitude", "unit", "__weakref__")

    magnitude: Numeric
    unit: LogarithmicUnit

    def __new__(cls, magnitude: Numeric, unit: LogarithmicUnit) -> "Level":
        self = super().__new__(cls)
        object.__setattr__(self, "magnitude", magnitude)
        object.__setattr__(self, "unit", unit)
        return self

    def __reduce__(self) -> tuple[type["Level"], tuple[Numeric, LogarithmicUnit]]:
        return type(self), (self.magnitude, self.unit)

    __repr__ = formatting.level_repr
    __str__ = formatting.level_str
    _repr_pretty_ = formatting.level_pretty
    _repr_html_ = formatting.mathml(formatting.level_mathml)

    def quantify(self) -> Quantity:
        """Converts this Level into a Quantity of the reference unit"""
        reference = self.unit.reference
        value = self.unit.logarithm._value(
            self.magnitude, reference.magnitude, self.unit.power_ratio
        )
        return Quantity(value, reference.unit)

    def __add__(self, other: "Level") -> "Level":
        """Add powers, so independent fields combine in quadrature."""
        if not isinstance(other, Level) or other.unit != self.unit:
            return NotImplemented

        log = self.unit.logarithm
        magnitude = log._combine(self.magnitude, other.magnitude, subtract=False)
        return Level(magnitude, self.unit)

    def __sub__(self, other: "Level") -> "Level":
        if not isinstance(other, Level) or other.unit != self.unit:
            return NotImplemented

        log = self.unit.logarithm
        magnitude = log._combine(self.magnitude, other.magnitude, subtract=True)
        return Level(magnitude, self.unit)

    def __mul__(self, other: Numeric) -> "Level":
        if isinstance(other, NUMERIC_CLASSES):
            return Level(_add(self.magnitude, other), self.unit)

        return NotImplemented

    def __truediv__(self, other: Numeric) -> "Level":
        if isinstance(other, NUMERIC_CLASSES):
            return Level(_sub(self.magnitude, other), self.unit)

        return NotImplemented

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Level):
            return self.quantify() == other.quantify()

        if isinstance(other, Quantity):
            return self.quantify() == other

        return NotImplemented


class Measurement(Frozen):
    """Measurement represents an uncertain measurement of some Quantity, and will
    propagate that uncertainty through arithmetic operations with Quantities and other
    Measurements.

    Attributes:

        measurand (Quantity): the measured value

        uncertainty (Quantity | Numeric): the uncertainty of the measurement

    Examples:

        All of the arithmetic operations are supported with Quantities and Measurements:

        >>> from measured import Measurement
        >>> from measured.si import Meter, Second
        >>> length = Measurement(2 * Meter, uncertainty=0.1)
        >>> width = Measurement(3 * Meter, uncertainty=0.2)
        >>> depth = 4 * Meter

        The uncertainty of the measurements propagate through arithmetic operations
        assuming that they are Gaussian, normally-distributed errors.

        >>> area = length * width
        >>> assert isinstance(area, Measurement)
        >>> assert area.measurand == 6 * Meter**2
        >>> assert area.uncertainty == 0.5 * Meter**2

        Quantities are treated as if they have an uncertainty of 0:

        >>> volume = area * depth
        >>> assert isinstance(volume, Measurement)
        >>> assert volume.measurand == 24 * Meter**3
        >>> assert volume.uncertainty == 2.0 * Meter**3

        When formatting a [`Measurement`][measured.Measurement], you can specify up to
        three separate format specifiers, separated by a `:`.  The first specifier
        controls how the uncertainty will be formatted.

        >>> speed = Measurement(10.0 * Meter / Second, 0.1)

        Uncertainties can be formatted as a ± interval using either the "±" or "+"
        specifier (the default)

        >>> f"{speed}"
        '10.0±0.1 m⋅s⁻¹'

        They can also be formatted as percentages using the "%" specifier:

        >>> f"{speed:%}"
        '10.0±1.00% m⋅s⁻¹'

        In any of those cases, the significant digits of the uncertainty can also be
        specified:

        >>> f"{speed:%.4f}"
        '10.0±1.0000% m⋅s⁻¹'
        >>> f"{speed:±.4f}"
        '10.0±0.1000 m⋅s⁻¹'
        >>> f"{speed:+.4f}"
        '10.0±0.1000 m⋅s⁻¹'

        The second and third specifiers are used to format the measurand and follow the
        same conventions as with [`Quantity`][measured.Quantity].

        >>> f"{speed:%.4f:.3f:/}"
        '10.000±1.0000% m/s'
    """

    __slots__ = ("measurand", "uncertainty", "__weakref__")

    measurand: Quantity
    uncertainty: Quantity

    def __init__(
        self, measurand: Quantity, uncertainty: Union[Numeric, Quantity]
    ) -> None:
        if not isinstance(uncertainty, Quantity):
            uncertainty = Quantity(uncertainty, measurand.unit)
        assert uncertainty.unit is measurand.unit
        self._initialize(measurand, abs(uncertainty))

    def _initialize(self, measurand: Quantity, uncertainty: Quantity) -> None:
        if hasattr(self, "measurand"):
            raise AttributeError("Cannot reinitialize a Measurement")
        object.__setattr__(self, "measurand", measurand)
        object.__setattr__(self, "uncertainty", uncertainty)

    def __getstate__(self) -> dict[str, Quantity]:
        return {"measurand": self.measurand, "uncertainty": self.uncertainty}

    def __setstate__(self, state: dict[str, Quantity]) -> None:
        # Reapplying abs() could round a Decimal in the reader's context.
        self._initialize(state["measurand"], state["uncertainty"])

    @property
    def uncertainty_ratio(self) -> float:
        """The uncertainty, expressed as a fraction of the magnitude of the measurand"""
        error = self.uncertainty.magnitude
        value = self.measurand.magnitude
        if not value:
            raise ZeroDivisionError("float division by zero")
        if isinstance(error, Decimal) or isinstance(value, Decimal):
            # The result is a float. Keep guard digits until the scale cancels
            # and allow nonfinite quotients even if the caller traps them.
            with localcontext(prec=2 * float_info.dig) as context:
                context.clear_traps()
                return float(Decimal(error) / Decimal(value))
        return float(_div(error, value))

    @property
    def uncertainty_percent(self) -> float:
        """The uncertainty, expressed as a percent of the magnitude of the measurand"""
        return float(self.uncertainty_ratio) * 100

    __repr__ = formatting.measurement_repr
    __str__ = formatting.measurement_str
    __format__ = formatting.measurement_format
    _repr_pretty_ = formatting.measurement_pretty
    _repr_html_ = formatting.mathml(formatting.measurement_mathml)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Quantity):
            other = Measurement(other, 0)
        if isinstance(other, Level):
            other = Measurement(other.quantify(), 0)

        if not isinstance(other, Measurement):
            return False

        if self.measurand.unit.dimension is not other.measurand.unit.dimension:
            return False

        self_lower = self.measurand - self.uncertainty
        other_lower = other.measurand - other.uncertainty
        self_upper = self.measurand + self.uncertainty
        other_upper = other.measurand + other.uncertainty

        try:
            return self_lower <= other_upper and other_lower <= self_upper
        except TypeError:
            return False

    def __lt__(self, other: object) -> bool:
        if isinstance(other, Quantity):
            other = Measurement(other, 0)
        if isinstance(other, Level):
            other = Measurement(other.quantify(), 0)

        if not isinstance(other, Measurement):
            return NotImplemented

        self_lower = self.measurand - self.uncertainty
        other_lower = other.measurand - other.uncertainty
        return self_lower < other_lower

    def __le__(self, other: object) -> bool:
        if isinstance(other, Quantity):
            other = Measurement(other, 0)
        if isinstance(other, Level):
            other = Measurement(other.quantify(), 0)

        if not isinstance(other, Measurement):
            return NotImplemented

        self_lower = self.measurand - self.uncertainty
        other_lower = other.measurand - other.uncertainty
        return self_lower <= other_lower

    def __gt__(self, other: object) -> bool:
        if isinstance(other, Quantity):
            other = Measurement(other, 0)
        if isinstance(other, Level):
            other = Measurement(other.quantify(), 0)

        if not isinstance(other, Measurement):
            return NotImplemented

        self_upper = self.measurand + self.uncertainty
        other_upper = other.measurand + other.uncertainty
        return self_upper > other_upper

    def __ge__(self, other: object) -> bool:
        if isinstance(other, Quantity):
            other = Measurement(other, 0)
        if isinstance(other, Level):
            other = Measurement(other.quantify(), 0)

        if not isinstance(other, Measurement):
            return NotImplemented

        self_upper = self.measurand + self.uncertainty
        other_upper = other.measurand + other.uncertainty
        return self_upper >= other_upper

    def _combined_uncertainty(self, other: "Measurement") -> Numeric:
        interval = conversions.convert_interval(other.uncertainty, self.measurand.unit)
        return _hypot(self.uncertainty.magnitude, interval.magnitude)

    def __add__(self, other: Union["Measurement", Quantity]) -> "Measurement":
        if isinstance(other, Quantity):
            other = Measurement(other, 0)

        if not isinstance(other, Measurement):
            return NotImplemented

        measurand = self.measurand + other.measurand
        return Measurement(measurand, self._combined_uncertainty(other))

    __radd__ = __add__

    def __sub__(self, other: Union["Measurement", Quantity]) -> "Measurement":
        if isinstance(other, Quantity):
            other = Measurement(other, 0)

        if not isinstance(other, Measurement):
            return NotImplemented

        measurand = self.measurand - other.measurand
        return Measurement(measurand, self._combined_uncertainty(other))

    def __rsub__(self, other: Union["Measurement", Quantity]) -> "Measurement":
        if isinstance(other, Quantity):
            other = Measurement(other, 0)

        if not isinstance(other, Measurement):
            return NotImplemented

        return other - self

    def __mul__(self, other: Union["Measurement", Quantity]) -> "Measurement":
        if isinstance(other, Quantity):
            other = Measurement(other, 0)

        if not isinstance(other, Measurement):
            return NotImplemented

        measurand = self.measurand * other.measurand
        uncertainty = _hypot(
            _mul(other.measurand.magnitude, self.uncertainty.magnitude),
            _mul(self.measurand.magnitude, other.uncertainty.magnitude),
        )
        return Measurement(measurand, uncertainty)

    __rmul__ = __mul__

    def __truediv__(self, other: Union["Measurement", Quantity]) -> "Measurement":
        if isinstance(other, Quantity):
            other = Measurement(other, 0)

        if not isinstance(other, Measurement):
            return NotImplemented

        measurand = self.measurand / other.measurand
        divisor = other.measurand.magnitude
        uncertainty = _hypot(
            _power_term(1, divisor, -1, self.uncertainty.magnitude),
            _power_term(
                self.measurand.magnitude, divisor, -2, other.uncertainty.magnitude
            ),
        )
        return Measurement(measurand, uncertainty)

    def __rtruediv__(self, other: Union["Measurement", Quantity]) -> "Measurement":
        if isinstance(other, Quantity):
            other = Measurement(other, 0)

        if not isinstance(other, Measurement):
            return NotImplemented

        return other / self

    def __pow__(self, exponent: int) -> "Measurement":
        if not isinstance(exponent, int):
            return NotImplemented

        measurand = self.measurand**exponent
        if exponent in (0, 1):
            uncertainty = _mul(exponent, self.uncertainty.magnitude)
        else:
            uncertainty = _power_term(
                exponent,
                self.measurand.magnitude,
                exponent - 1,
                self.uncertainty.magnitude,
            )
        return Measurement(measurand, uncertainty)


def approximately(
    quantity: Union[Quantity, Level], within: float = 1e-7
) -> Measurement:
    """
    An approximation used mostly for making test assertions.  This special type of
    measurement uses a relative value for uncertainty and overrides its repr to be
    more useful for test assertions.

    Parameters:

        quantity (Quantity): the quantity to approximate

        within (float): An uncertainty of the measurement relative to the quantity

    Examples:

        >>> from measured import approximately
        >>> from measured.si import Meter
        >>> assert 5.2 * Meter == approximately(5 * Meter, 0.3)
        >>> assert 5.2 * Meter < approximately(6 * Meter, 0.5)
    """
    if isinstance(quantity, Level):
        quantity = quantity.quantify()

    uncertainty = _mul(quantity.magnitude or 1.0, within)
    return Measurement(quantity, uncertainty)


# https://en.wikipedia.org/wiki/Dimensional_analysis#Definition

# Fundamental physical dimensions

Number = Dimension.define(name="number", symbol="1")
Length = Dimension.define(name="length", symbol="L")
Time = Dimension.define(name="time", symbol="T")
Mass = Dimension.define(name="mass", symbol="M")
Temperature = Dimension.define(name="temperature", symbol="Θ")
Charge = Dimension.define(name="charge", symbol="Q")
AmountOfSubstance = Dimension.define(name="amount of substance", symbol="N")
LuminousIntensity = Dimension.define(name="luminous intensity", symbol="J")
Information = Dimension.define(name="information", symbol="B")  # TODO


# Derived dimensions

Area = Dimension.derive(Length * Length, name="area")
Volume = Dimension.derive(Area * Length, name="volume")
VolumetricFlow = Dimension.derive(Volume / Time, name="flow")

PlaneAngle = Length / Length
SolidAngle = Area / Area

# https://en.wikipedia.org/wiki/Fourth,_fifth,_and_sixth_derivatives_of_position

Speed = Dimension.derive(Length / Time, name="speed")
Acceleration = Dimension.derive(Length / Time**2, name="acceleration")
Jerk = Dimension.derive(Length / Time**3, name="jerk")
Snap = Dimension.derive(Length / Time**4, name="snap")
Crackle = Dimension.derive(Length / Time**5, name="crackle")
Pop = Dimension.derive(Length / Time**6, name="pop")

Frequency = Dimension.derive(Number / Time, name="frequency")

# https://en.wikipedia.org/wiki/Newton%27s_laws_of_motion#Second

Force = Dimension.derive(Mass * Acceleration, name="force")
Pressure = Dimension.derive(Force / Area, name="pressure")
Energy = Dimension.derive(Length * Force, name="energy")
Power = Dimension.derive(Energy / Time, name="power")

Current = Dimension.derive(Charge / Time, name="current")
Potential = Dimension.derive(Energy / Charge, name="potential")
Capacitance = Dimension.derive(Charge / Potential, name="capacitance")
Resistance = Dimension.derive(Potential / Current, name="resistance")
Conductance = Dimension.derive(Current / Potential, name="conductance")
Inductance = Dimension.derive(Potential * Time / Current, name="inductance")

MagneticFlux = Dimension.derive(Potential * Time, name="magnetic flux")
MagneticBField = Dimension.derive(Potential * Time / Area, name="magnetic B-field")


LuminousFlux = LuminousIntensity * SolidAngle
Illuminance = Dimension.derive(LuminousIntensity / Area, name="illuminance")

RadioactiveDose = Dimension.derive(Energy / Mass, name="radioactivedose")

Catalysis = Dimension.derive(AmountOfSubstance / Time, name="catalysis")


# Fundamental prefixes

IdentityPrefix = Prefix(0, 0)


# Fundamental units

One = Number.unit(name="one", symbol="1")


from . import conversions  # noqa: E402
from .columns import Quantities as Quantities  # noqa: E402
from .parsing import parser  # noqa: E402

One.equals(1 * One)


# Logarithms
# https://en.wikipedia.org/wiki/Decibel
# https://en.wikipedia.org/wiki/Neper

Neper = Logarithm(base=math.e, name="neper", symbol="Np")
Octave = Logarithm(base=2, name="octave", symbol="oct")
Bel = Logarithm(base=10, name="bel", symbol="bel")
Decibel = (Prefix(10, -1) * Bel).alias(name="decibel", symbol="dB")

# https://en.wikipedia.org/wiki/Power,_root-power,_and_field_quantities
ROOT_POWER_DIMENSIONS = {
    Potential,
    Current,
    Pressure,
    Potential / Length,
    Speed,
    Charge / Length,
    Charge / Area,
    Charge / Volume,
}
