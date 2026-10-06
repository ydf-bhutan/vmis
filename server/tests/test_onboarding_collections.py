import asyncio
import json
import os
import re
import subprocess
from pathlib import Path

import pytest
import test_onboarding_integration as workflow_tests
import yaml

from app.main import app
from app.modules.onboarding.documentation import TAGS

api = workflow_tests.api
files_api = workflow_tests.files_api
workflow = workflow_tests.workflow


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
    assert count == 104
    env = yaml.safe_load(
        Path("vmis-api-docs/environments/onboarding local.yml").read_text()
    )
    for variable in env["variables"]:
        if "password" in variable["name"] or "token" in variable["name"]:
            assert variable["secret"] and not variable.get("value")
    collection = json.loads(
        Path("postman/VMIS_Files.postman_collection.json").read_text()
    )
    assert len([f for f in collection["item"] if f["name"] == "Onboarding"]) == 1
    assert (
        sum(len(f["item"]) for f in collection["item"] if f["name"] not in {"Onboarding", "Emails"})
        == 47
    )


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


@pytest.mark.asyncio
@pytest.mark.skipif(
    not os.environ.get("BRUNO_NODE_MODULES") or not os.environ.get("TEST_DATABASE_URL"),
    reason="Requires disposable PostgreSQL and Bruno packages",
)
async def test_native_onboarding_request_scripts_against_actual_api(workflow):
    w = workflow
    process = await asyncio.to_thread(
        subprocess.Popen,
        ["node", "scripts/validate_files_bruno.cjs"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    variables = {
        "organization_type_id": w["type"],
        "location_id": w["area"],
        "user_id": str(w["users"]["applicant"]),
    }
    for name, label in [
        ("volunteer_token", "volunteer"),
        ("user_token", "applicant"),
        ("admin_token", "admin"),
        ("cluster_coordinator_token", "applicant"),
    ]:
        variables[name] = w["headers"][label]["Authorization"].removeprefix("Bearer ")
    environment = {
        "base_url": "http://testserver/api/v1",
        "api_origin": "http://testserver",
    }
    items = [
        yaml.safe_load(f.read_text(encoding="utf-8"))
        for f in Path("vmis-api-docs/onboarding").rglob("*.yml")
        if f.name != "folder.yml"
    ]

    def substitute(text):
        return re.sub(
            r"\{\{([^}]+)\}\}",
            lambda m: str(variables.get(m[1], environment.get(m[1], m[0]))),
            text,
        )

    async def run(name):
        item = next(i for i in items if i["info"]["name"] == name)
        http = item["http"]
        headers = {h["name"]: substitute(h["value"]) for h in http["headers"]}
        if http["auth"]["type"] == "bearer":
            headers["Authorization"] = "Bearer " + substitute(http["auth"]["token"])
        body = json.loads(substitute(http["body"]["data"])) if "body" in http else None
        response = await w["client"].request(
            http["method"], substitute(http["url"]), headers=headers, json=body
        )
        process.stdin.write(
            (
                json.dumps(
                    {
                        "scripts": [s["code"] for s in item["runtime"]["scripts"]],
                        "variables": variables,
                        "environment": environment,
                        "status": response.status_code,
                        "response": response.json(),
                    }
                )
                + "\n"
            ).encode()
        )
        process.stdin.flush()
        reply = json.loads(
            await asyncio.wait_for(asyncio.to_thread(process.stdout.readline), 30)
        )
        assert "error" not in reply, (name, reply, response.text)
        variables.update(reply["variables"])
        return reply["assertions"]

    assertions = 0
    try:
        for name in [
            "GET organization-types",
            "POST organization-registration-requests",
            "Apply for missing organization's coordination",
            "Pending organization blocks coordinator approval",
            "POST admin/organization-registration-requests/{request_id}/approve",
            "POST admin/coordinator-applications/{application_id}/approve",
            "GET admin/coordinators/{user_id}",
            "POST me/organization-memberships",
            "POST coordinator/organization-memberships/{membership_id}/approve",
        ]:
            assertions += await run(name)
        variables["document_file_id"] = await workflow_tests.ready_document(w)
        for name in [
            "POST me/volunteer-consent",
            "GET coordinator/volunteer-consents",
            "POST coordinator/volunteer-consents/{consent_id}/verify",
            "GET me/volunteer-eligibility",
            "Repeated approval has no extra side effects",
            "Workflow status cannot be patched",
            "Conflicting targets are rejected",
            "Volunteer cannot approve coordinator applications",
            "GET me/onboarding-status",
        ]:
            assertions += await run(name)
        assert assertions >= 40
    finally:
        process.terminate()
        await asyncio.to_thread(process.wait, timeout=10)
