"""Read dependency declarations for audit/tests, never used to grant access."""

import inspect

from fastapi.routing import APIRoute, iter_route_contexts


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
    from pathlib import Path

    from tests.support.environment import configure_test_environment

    configure_test_environment()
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
