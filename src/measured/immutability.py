"""Write protection for measured values."""

from dataclasses import FrozenInstanceError


class Frozen:
    __slots__ = ()

    def __setattr__(self, name: str, value: object) -> None:
        raise FrozenInstanceError(f"Cannot assign to {type(self).__name__}.{name}")

    def __delattr__(self, name: str) -> None:
        raise FrozenInstanceError(f"Cannot delete {type(self).__name__}.{name}")
