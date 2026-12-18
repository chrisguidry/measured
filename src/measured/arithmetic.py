"""Scalar arithmetic for quantity magnitudes and unit scales."""

from decimal import Decimal
from typing import Union

NUMERIC_CLASSES = (int, float, Decimal)
Numeric = Union[int, float, Decimal]


def _add(left: Numeric, right: Numeric) -> Numeric:
    if isinstance(left, Decimal) or isinstance(right, Decimal):
        return Decimal(left) + Decimal(right)
    return left + right


def _sub(left: Numeric, right: Numeric) -> Numeric:
    if isinstance(left, Decimal) or isinstance(right, Decimal):
        return Decimal(left) - Decimal(right)
    return left - right


def _mul(left: Numeric, right: Numeric) -> Numeric:
    if isinstance(left, Decimal) or isinstance(right, Decimal):
        return Decimal(left) * Decimal(right)
    return left * right


def _div(left: Numeric, right: Numeric) -> Numeric:
    if isinstance(left, Decimal) or isinstance(right, Decimal):
        return Decimal(left) / Decimal(right)
    return left / right


def _pow(base: Numeric, exponent: Numeric) -> Numeric:
    if isinstance(base, Decimal) or isinstance(exponent, Decimal):
        return Decimal(base) ** Decimal(exponent)
    return base**exponent


def _root(value: Numeric, degree: int) -> Numeric:
    if value < 0:
        if degree % 2 == 0:
            raise ValueError("A negative magnitude has no real even root")
        return -_root(-value, degree)

    if isinstance(value, Decimal):
        return value ** (Decimal(1) / degree)
    return value ** (1 / degree)
