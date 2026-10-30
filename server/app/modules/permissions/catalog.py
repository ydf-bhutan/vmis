"""Reviewed permission metadata and task-based choices; never grants access itself."""

import json
from pathlib import Path
from types import MappingProxyType
from typing import Any

_catalog = json.loads(
    Path(__file__).with_name("catalog.json").read_text(encoding="utf-8")
)
DEFINITIONS = MappingProxyType({item["code"]: item for item in _catalog["permissions"]})
RETIRED_CODES = frozenset(
    code for code, item in DEFINITIONS.items() if not item["active"]
)
CAPABILITIES = tuple(_catalog["capabilities"])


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
