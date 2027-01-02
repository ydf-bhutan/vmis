"""Reviewed permission metadata and task-based choices; never grants access itself."""

import json
from collections.abc import Iterable
from fnmatch import fnmatchcase
from pathlib import Path
from types import MappingProxyType
from typing import Any, NamedTuple

from app.modules.permissions.groups import GROUPS

_catalog = json.loads(
    Path(__file__).with_name("catalog.json").read_text(encoding="utf-8")
)
DEFINITIONS = MappingProxyType({item["code"]: item for item in _catalog["permissions"]})
RETIRED_CODES = frozenset(
    code for code, item in DEFINITIONS.items() if not item["active"]
)
CAPABILITIES = tuple(_catalog["capabilities"])


class AssignablePermission(NamedTuple):
    category: str
    name: str
    description: str
    operations: str
    sensitive: bool = False


PERMISSION_GROUPS = {
    code: AssignablePermission(category, *definition)
    for category, items in GROUPS.items()
    for code, definition in items.items()
}
PERMISSION_ORDER = {code: index for index, code in enumerate(PERMISSION_GROUPS)}
GROUP_OPERATIONS = {
    code: frozenset(
        operation
        for operation in DEFINITIONS.keys() - RETIRED_CODES
        if any(fnmatchcase(operation, pattern) for pattern in group.operations.split())
    )
    for code, group in PERMISSION_GROUPS.items()
}
OPERATION_GROUPS = {
    operation: frozenset(
        code for code, operations in GROUP_OPERATIONS.items() if operation in operations
    )
    for operation in DEFINITIONS
}


# Being able to list one's own skills gives no power over anyone else, so staff who
# do not list theirs can still manage and invite the people who do.
OWN_RECORDS_ONLY = frozenset({"portfolio_records.manage_own"})


def effective_permissions(codes: set[str]) -> set[str]:
    return codes.union(*(GROUP_OPERATIONS.get(code, ()) for code in codes))


def exceeds(codes: Iterable[str], held: set[str]) -> bool:
    """Whether these grants allow an operation the holder does not have.

    Compares operations, so a person may pass on a narrower permission than their own.
    """
    allowed = held | OWN_RECORDS_ONLY
    return any(not GROUP_OPERATIONS.get(code, {code}) <= allowed for code in codes)


def permission_groups_for(operation: str) -> frozenset[str]:
    return OPERATION_GROUPS.get(operation) or frozenset({operation})


def capabilities_for(code: str) -> list[dict[str, Any]]:
    return [
        {
            "id": item["id"],
            "name": item["name"],
            "description": item["description"],
            "codes": item["codes"],
            "risk": item["risk"],
        }
        for item in CAPABILITIES
        if code in item["codes"]
    ]
