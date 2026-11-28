import json
import re
from pathlib import Path

import yaml

from app.main import app


def test_collections_document_every_files_operation_and_keep_credentials_empty():
    expected = {
        (method.upper(), p)
        for p, ops in app.openapi()["paths"].items()
        if p.startswith("/api/v1/files")
        for method in ops
        if method in ("get", "post", "delete")
    }
    actual = set()
    count = 0
    for p in Path("vmis-api-docs/files").rglob("*.yml"):
        item = yaml.safe_load(p.read_text(encoding="utf-8"))
        if item["info"]["type"] != "http":
            continue
        count += 1
        assert "## Response" in item["docs"] and "## Security" in item["docs"]
        assert "pm." not in json.dumps(item)
        url = item["http"]["url"].replace("{{base_url}}", "/api/v1").split("?")[0]
        if not url.startswith("/api/v1/files"):
            continue
        value = re.sub(r"\{\{[^}]+\}\}", "UUID", url)
        for method, path in expected:
            if method == item["http"]["method"] and re.fullmatch(
                re.sub(r"\{[^}]+\}", r"[^/]+", path), value
            ):
                actual.add((method, path))
                break
    assert expected == actual
    assert count == 47
    environment = yaml.safe_load(
        Path("vmis-api-docs/environments/files local.yml").read_text()
    )
    for v in environment["variables"]:
        if v["name"] in {"admin_password", "other_access_token"}:
            assert v["secret"] and not v.get("value")
