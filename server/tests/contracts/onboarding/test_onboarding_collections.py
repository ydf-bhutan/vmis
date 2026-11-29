import json
import os
import re
import subprocess
from pathlib import Path

import pytest
import yaml

from app.main import app
from app.modules.onboarding.documentation import TAGS


def test_onboarding_clients_cover_contract_and_use_empty_secrets():
    expected = {
        (m.upper(), p)
        for p, ops in app.openapi()["paths"].items()
        for m, op in ops.items()
        if TAGS.intersection(op.get("tags", []))
    }
    actual = set()
    count = 0
    for file in Path("vmis-api-docs/onboarding").rglob("*.yml"):
        item = yaml.safe_load(file.read_text(encoding="utf-8"))
        if item["info"]["type"] != "http":
            continue
        count += 1
        assert isinstance(item["docs"], str)
        assert all(
            label in item["docs"]
            for label in ["## Authorization", "## Response", "## Security"]
        )
        method = item["http"]["method"]
        url = item["http"]["url"].replace("{{base_url}}", "/api/v1")
        target = re.sub(r"\{\{[^}]+\}\}", "UUID", url)
        for m, template in expected:
            if m == method and re.fullmatch(
                re.sub(r"\{[^}]+\}", "[^/]+", template), target
            ):
                actual.add((m, template))
        assert "pm." not in json.dumps(item)
    assert actual == expected
    assert count == 123
    env = yaml.safe_load(
        Path("vmis-api-docs/environments/onboarding local.yml").read_text()
    )
    for variable in env["variables"]:
        if "password" in variable["name"] or "token" in variable["name"]:
            assert variable["secret"] and not variable.get("value")
    # The checked-in Bruno collection above is the canonical request inventory.


@pytest.mark.skipif(
    not os.environ.get("BRUNO_NODE_MODULES"),
    reason="Requires installed native Bruno schema/converter packages",
)
def test_native_bruno_and_postman_schema_and_scripts():
    result = subprocess.run(
        ["node", "scripts/validate_onboarding_bruno.cjs"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(result.stdout) == {
        "native_requests": 104,
        "postman_requests": 104,
    }
