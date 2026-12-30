"""Read dependency declarations for audit/tests, never used to grant access."""

import inspect
import re
import uuid

from fastapi.routing import APIRoute, iter_route_contexts


def concrete_path(row):
    if row["path"].endswith("/psea-certificate/{action}"):
        return (
            row["path"]
            .replace("{application_id}", str(uuid.uuid4()))
            .replace("{action}", "approve")
        )
    return re.sub(
        r"\{([^}]+)\}",
        lambda match: "1" if match[1] == "part_number" else str(uuid.uuid4()),
        row["path"],
    )


def dependency_calls(node):
    result = []
    if node.call:
        result.append(node.call)
    for child in node.dependencies:
        result.extend(dependency_calls(child))
    return result


def inventory(routes):
    rows = []
    for context in iter_route_contexts(routes):
        if not isinstance(context.original_route, APIRoute):
            continue
        calls = dependency_calls(context.dependant)
        all_codes, any_groups = set(), []
        for call in calls:
            if not inspect.isfunction(call):
                continue
            closure = inspect.getclosurevars(call).nonlocals
            if closure.get("permission_code"):
                all_codes.add(closure["permission_code"])
            if closure.get("permission_codes"):
                any_groups.append(sorted(closure["permission_codes"]))
        for method in sorted(context.methods):
            rows.append(
                {
                    "method": method,
                    "path": context.path,
                    "authenticated": any(
                        getattr(call, "__name__", "")
                        in {"get_current_user", "get_verification_actor"}
                        for call in calls
                    ),
                    "all": sorted(all_codes),
                    "any": sorted(any_groups),
                    "endpoint": context.endpoint.__module__
                    + "."
                    + context.endpoint.__name__,
                }
            )
    return sorted(rows, key=lambda row: (row["path"], row["method"]))


if __name__ == "__main__":
    import json
    import sys
    from pathlib import Path

    from tests.support.environment import configure_test_environment

    configure_test_environment()
    if "--write-client-fixture" in sys.argv:
        from app.modules.permissions.catalog import GROUP_OPERATIONS

        target = (
            Path(__file__).resolve().parents[3]
            / "client/tests/fixtures/permission-operations.json"
        )
        operations = {code: sorted(items) for code, items in GROUP_OPERATIONS.items()}
        target.write_text(json.dumps(operations, indent=2) + "\n", encoding="utf-8")
        raise SystemExit(f"Wrote {target.name}")
    from app.main import app

    reviewed = json.loads(
        (
            Path(__file__).resolve().parents[1]
            / "contracts/permissions/route-policy.json"
        ).read_text()
    )
    actual = inventory(app.routes)
    expected = [
        {key: value for key, value in row.items() if key != "policy"}
        for row in reviewed
    ]
    if actual != expected:
        raise SystemExit(
            "Route declarations changed. Review the authorization policy and update route-policy.json before release."
        )
    print(
        f"Reviewed {len(actual)} operations; {sum(row['authenticated'] or row['policy'] == 'bearer-stream' for row in reviewed)} private, {sum(bool(row['all'] or row['any']) for row in actual)} permission-declared. No policy drift."
    )
