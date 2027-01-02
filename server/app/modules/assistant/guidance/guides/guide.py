"""The shape of one help guide."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Guide:
    id: str
    title: str
    content: str
    route_key: str
    permissions: tuple[str, ...] = ()
    version: int = 1
    any_permissions: tuple[str, ...] = ()
