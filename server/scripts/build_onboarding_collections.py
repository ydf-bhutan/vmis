"""Append onboarding to the existing Postman collection and native Bruno collection."""

import json
import re
from collections import defaultdict
from pathlib import Path

import yaml

from app.main import app
from app.modules.onboarding.documentation import TAGS, operation_description

ROOT = Path("vmis-api-docs/onboarding")
SPEC = app.openapi()
SCHEMAS = SPEC["components"]["schemas"]
FOLDERS = [
    "Auth",
    "Public Organizations",
    "My Organization Requests",
    "Admin Organization Requests",
    "Admin Organizations",
    "My Organization Memberships",
    "Volunteer Consent",
    "Cluster Coordinator Consent Review",
    "My Coordinator Applications",
    "Admin Coordinator Applications",
    "Admin Coordinator Assignments",
    "Onboarding and Eligibility",
    "Validation",
]
IDS = {
    "request_id": "organization_request_id",
    "application_id": "coordinator_application_id",
    "area_id": "location_id",
    "type_id": "organization_type_id",
    "membership_id": "membership_id",
    "assignment_id": "assignment_id",
}


class Dumper(yaml.SafeDumper):
    def increase_indent(self, flow=False, indentless=False):
        return super().increase_indent(flow, False)


Dumper.add_representer(
    str,
    lambda d, v: d.represent_scalar(
        "tag:yaml.org,2002:str", v, style="|" if "\n" in v else None
    ),
)


def write_yaml(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.dump(data, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=100),
        encoding="utf-8",
    )


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def resolve(schema):
    return SCHEMAS[schema["$ref"].rsplit("/", 1)[1]] if "$ref" in schema else schema


def example(schema, name="", response=False, depth=0):
    schema = resolve(schema)
    if depth > 7:
        return None
    if "const" in schema:
        return schema["const"]
    if "anyOf" in schema:
        if response and any(s.get("type") == "null" for s in schema["anyOf"]):
            return None
        return example(
            next(s for s in schema["anyOf"] if s.get("type") != "null"),
            name,
            response,
            depth + 1,
        )
    if "enum" in schema:
        return schema["enum"][0]
    if schema.get("type") == "object":
        return {
            n: example(s, n, response, depth + 1)
            for n, s in schema.get("properties", {}).items()
            if response or n in schema.get("required", [])
        }
    if schema.get("type") == "array":
        return [] if response else [example(schema["items"], name, response, depth + 1)]
    if schema.get("type") == "boolean":
        return schema.get("default", True)
    if schema.get("type") in {"integer", "number"}:
        return schema.get("default", max(schema.get("minimum", 1), 1))
    fmt = schema.get("format")
    if fmt == "uuid":
        return (
            "11111111-1111-4111-8111-111111111111"
            if response
            else "{{" + IDS.get(name, name) + "}}"
        )
    if fmt == "date-time":
        return "2026-10-06T00:00:00Z"
    if fmt == "date":
        return "2007-10-07"
    if fmt == "email":
        return "sample@example.com" if response else "{{user_email}}"
    if name in {"password", "username", "token"} and not response:
        return {
            "password": "{{user_password}}",
            "username": "{{user_username}}",
            "token": "{{verification_token}}",
        }[name]
    return (
        "Example"
        if not name.endswith("url")
        else "https://example.invalid/private-capability"
    )


def shape(schema):
    schema = resolve(schema)
    if "anyOf" in schema:
        return " or ".join(shape(s) for s in schema["anyOf"])
    result = (
        ", ".join(map(str, schema["enum"]))
        if "enum" in schema
        else schema.get("format", schema.get("type", "object"))
    )
    for key in ["minLength", "maxLength", "minimum", "maximum", "maxItems", "pattern"]:
        if key in schema:
            result += f"; {key}={schema[key]}"
    if "default" in schema:
        result += "; default=" + json.dumps(schema["default"])
    return result


def group(path):
    if "/auth/" in path:
        return "Auth"
    if path.startswith(("/api/v1/organizations", "/api/v1/organization-types")):
        return "Public Organizations"
    if "organization-registration-requests" in path:
        return (
            "Admin Organization Requests"
            if "/admin/" in path
            else "My Organization Requests"
        )
    if "organization-memberships" in path:
        return "My Organization Memberships"
    if "coordinator-applications" in path:
        return (
            "Admin Coordinator Applications"
            if "/admin/" in path
            else "My Coordinator Applications"
        )
    if (
        "volunteer-consents" in path
        or "/coordinator/volunteers" in path
        or "/admin/volunteers" in path
    ):
        return "Cluster Coordinator Consent Review"
    if "volunteer-consent" in path:
        return "Volunteer Consent"
    if "/admin/" in path and any(
        x in path for x in ["coordinator", "administrative-area"]
    ):
        return "Admin Coordinator Assignments"
    if "/admin/organization" in path:
        return "Admin Organizations"
    return "Onboarding and Eligibility"


def contract(path, method, op, body, expected, intro):
    text = f"# {method} {path.removeprefix('/api/v1')}\n\n{intro}\n\n## Authorization and workflow\n\n{operation_description(path, method)}\n\n"
    if path == "/api/v1/coordinator-applications":
        text += "ORGANIZATION requires exactly one `organization_id` or owned `organization_registration_request_id`, and no area. ADMINISTRATIVE_AREA requires only `administrative_area_id`: an active Bhutan DZONGKHAG location UUID. Applications and organization requests never create extra accounts.\n\n"
    if "parameters" in op:
        text += "## Parameters\n\n| Name | In | Required | Type and constraints |\n| --- | --- | --- | --- |\n"
        for p in op["parameters"]:
            text += f"| `{p['name']}` | {p['in']} | {p.get('required', False)} | {shape(p['schema'])} |\n"
        text += "\nCollection examples omit optional filters: add these query parameters in the client. Pagination defaults to page=1/page_size=20. Submission date filters require an explicit timezone, for example 2026-10-06T00:00:00Z.\n\n"
    if "requestBody" in op:
        schema = resolve(op["requestBody"]["content"]["application/json"]["schema"])
        text += "## Request body\n\n| Field | Required | Type and constraints |\n| --- | --- | --- |\n"
        for name, s in schema.get("properties", {}).items():
            text += (
                f"| `{name}` | {name in schema.get('required', [])} | {shape(s)} |\n"
            )
        text += (
            "\nUnknown fields are rejected. PATCH distinguishes omitted fields from explicit null; required fields cannot be cleared. Workflow status and reviewer fields are server-controlled.\n\n```json\n"
            + json.dumps(body, indent=2)
            + "\n```\n\n"
        )
    text += f"## Response\n\nExpected HTTP **{expected}**. Success: `{{success: true, message, data}}`; lists add `meta`. Errors use `detail`.\n\n"
    success = next(
        (r for code, r in op["responses"].items() if code.startswith("2")), None
    )
    if success and "application/json" in success.get("content", {}):
        text += (
            "Illustrative success shape; UUIDs, timestamps and values are examples.\n\n```json\n"
            + json.dumps(
                example(
                    success["content"]["application/json"]["schema"], response=True
                ),
                indent=2,
            )
            + "\n```\n\n"
        )
    text += "## Security and errors\n\n401 unauthenticated; 403 missing permission or scope; 404 missing or inaccessible private resource; 409 duplicate or invalid transition/target; 422 malformed input or policy mismatch; 429 verification cooldown; 503 required storage/role service unavailable. Generic file access does not grant access to another user's consent. Submit only file IDs, never storage paths or URLs. Domain files remain private and retained.\n\nSee `server/docs/onboarding.md` and the Onboarding folder Docs for policy defaults, setup, and scenarios A–G. Use the existing Files folder for upload/PUT/complete; set GUARDIAN_CONSENT, ORGANIZATION_DOCUMENT or COORDINATOR_DOCUMENT before creating the upload. This API reference is a menu: run the documented scenario sequence rather than every mutation in order.\n"
    return text


entries = []


def add(
    path,
    method,
    *,
    name=None,
    body=None,
    token=None,
    expected=None,
    intro="",
    capture=None,
    checks=None,
    folder=None,
):
    op = SPEC["paths"][path][method.lower()]
    if body is None and "requestBody" in op:
        body = example(op["requestBody"]["content"]["application/json"]["schema"])
    if (
        path == "/api/v1/coordinator-applications"
        and body
        and body.get("application_type") == "ORGANIZATION"
        and not body.get("organization_registration_request_id")
    ):
        body.setdefault("organization_id", "{{organization_id}}")
    if body is not None and method == "PATCH" and not body:
        schema = resolve(op["requestBody"]["content"]["application/json"]["schema"])
        field = next(iter(schema["properties"]))
        body[field] = example(schema["properties"][field], field)
    if expected is None:
        expected = int(next(c for c in op["responses"] if c.startswith("2")))
    if token is None:
        token = (
            "admin_token"
            if "/admin/" in path
            else "cluster_coordinator_token"
            if "/coordinator/" in path
            else "volunteer_token"
        )
        if path in {
            "/api/v1/auth/register",
            "/api/v1/volunteers/register",
            "/api/v1/auth/login",
            "/api/v1/auth/refresh",
            "/api/v1/auth/logout",
            "/api/v1/organizations",
            "/api/v1/organization-types",
            "/api/v1/onboarding/options",
        } or path.startswith("/api/v1/organizations/"):
            token = ""
        elif (
            "coordinator-applications" in path
            and "/admin/" not in path
            or "organization-registration-requests" in path
            and "/admin/" not in path
        ):
            token = "user_token"
    entries.append(
        {
            "path": path,
            "method": method,
            "op": op,
            "name": name or method + " " + path.removeprefix("/api/v1/"),
            "body": body,
            "token": token,
            "expected": expected,
            "intro": intro,
            "capture": capture or {},
            "checks": checks or {},
            "folder": folder or group(path),
        }
    )


for label, email, password, captured in [
    ("Volunteer login", "user_email", "user_password", "volunteer_token"),
    (
        "Applicant login using existing account",
        "applicant_email",
        "applicant_password",
        "user_token",
    ),
    ("Admin login", "admin_email", "admin_password", "admin_token"),
    (
        "Cluster Coordinator login",
        "cluster_coordinator_email",
        "cluster_coordinator_password",
        "cluster_coordinator_token",
    ),
]:
    add(
        "/api/v1/auth/login",
        "POST",
        name=label,
        body={"email": "{{" + email + "}}", "password": "{{" + password + "}}"},
        capture={captured: "access_token"},
        intro="Configure this account's credentials locally. Refresh token stays in the HttpOnly vmis_refresh cookie jar. Each login replaces the cookie for this origin; bearer variables remain separate.",
    )
add(
    "/api/v1/volunteers/register",
    "POST",
    name="Register Volunteer once",
    intro="Creates a VOLUNTEER account. An existing email/username returns 409: log in to that account instead of creating another.",
)
add(
    "/api/v1/auth/me",
    "GET",
    name="Current applicant account and permissions",
    token="user_token",
)
add(
    "/api/v1/auth/refresh",
    "POST",
    capture={"user_token": "access_token"},
    intro="Refreshes the most recently logged-in account from the cookie jar. Do not store or export refresh cookies.",
)
add(
    "/api/v1/auth/logout",
    "POST",
    intro="Revokes the current refresh session. Clear that account's runtime bearer variable locally; access tokens expire normally.",
)

for path, operations in SPEC["paths"].items():
    for method, op in operations.items():
        if not TAGS.intersection(op.get("tags", [])):
            continue
        capture = {}
        if method == "post" and path in {
            "/api/v1/organization-registration-requests",
            "/api/v1/coordinator-applications",
            "/api/v1/me/volunteer-consent",
            "/api/v1/me/organization-memberships",
            "/api/v1/admin/organizations",
            "/api/v1/admin/organization-types",
        }:
            variable = {
                "/api/v1/organization-registration-requests": "organization_request_id",
                "/api/v1/coordinator-applications": "coordinator_application_id",
                "/api/v1/me/volunteer-consent": "consent_id",
                "/api/v1/me/organization-memberships": "membership_id",
                "/api/v1/admin/organizations": "organization_id",
                "/api/v1/admin/organization-types": "organization_type_id",
            }[path]
            capture[variable] = "id"
        if path.endswith("organization-registration-requests/{request_id}/approve"):
            capture["organization_id"] = "approved_organization_id"
        if path.endswith("email-verification/request"):
            capture = {"verification_id": "verification_id"}
        add(path, method.upper(), capture=capture)

add(
    "/api/v1/coordinator-applications",
    "POST",
    name="Apply for missing organization's coordination",
    body={
        "application_type": "ORGANIZATION",
        "organization_registration_request_id": "{{organization_request_id}}",
        "reason": "Coordinate the proposed organization",
    },
    capture={"coordinator_application_id": "id"},
)
add(
    "/api/v1/coordinator-applications",
    "POST",
    name="Apply as Dzongkhag Coordinator",
    body={
        "application_type": "ADMINISTRATIVE_AREA",
        "administrative_area_id": "{{location_id}}",
        "reason": "Coordinate volunteers in this Dzongkhag",
    },
    capture={"coordinator_application_id": "id"},
)
add(
    "/api/v1/admin/coordinator-applications/{application_id}/approve",
    "POST",
    name="Pending organization blocks coordinator approval",
    body={},
    expected=409,
    folder="Validation",
    intro="Scenario E: linked organization request remains PENDING. The failed action must not create a coordinator role or assignment.",
)
add(
    "/api/v1/coordinator/volunteer-consents/{consent_id}",
    "GET",
    name="Unrelated coordinator is denied",
    token="unrelated_coordinator_token",
    expected=403,
    folder="Validation",
    intro="Scenario G: use a real unrelated active Cluster Coordinator and consent_id belonging to another organization.",
)
add(
    "/api/v1/admin/coordinator-applications/{application_id}/approve",
    "POST",
    name="Volunteer cannot approve coordinator applications",
    token="volunteer_token",
    body={},
    expected=403,
    folder="Validation",
)
add(
    "/api/v1/me/coordinator-applications/{application_id}",
    "PATCH",
    name="Workflow status cannot be patched",
    body={"status": "APPROVED"},
    expected=422,
    folder="Validation",
)
add(
    "/api/v1/admin/coordinator-applications/{application_id}/approve",
    "POST",
    name="Repeated approval has no extra side effects",
    body={},
    expected=409,
    folder="Validation",
    intro="Requires an already APPROVED application_id. Inspect Admin Coordinator Assignments to confirm a single assignment.",
)
add(
    "/api/v1/coordinator-applications",
    "POST",
    name="Conflicting targets are rejected",
    body={
        "application_type": "ORGANIZATION",
        "organization_id": "{{organization_id}}",
        "administrative_area_id": "{{location_id}}",
        "reason": "Invalid target example",
    },
    expected=422,
    folder="Validation",
)
add(
    "/api/v1/admin/coordinator-applications/{application_id}/reject",
    "POST",
    name="Rejection requires a reason",
    body={"comment": ""},
    expected=422,
    folder="Validation",
)


def main():
    rows = [
        "# Onboarding API operation index",
        "",
        "All paths include `/api/v1`. Request/response and security documentation is available in OpenAPI (`/docs`) and the existing native Bruno collection.",
        "",
        "| Method | Path | Domain |",
        "| --- | --- | --- |",
    ]
    rows.extend(
        f"| {method.upper()} | {path} | {operation['tags'][0]} |"
        for path, operations in SPEC["paths"].items()
        for method, operation in operations.items()
        if TAGS.intersection(operation.get("tags", []))
    )
    Path("docs/onboarding-api-reference.md").write_text(
        "\n".join(rows) + "\n", encoding="utf-8"
    )
    guide = Path("docs/onboarding.md").read_text(encoding="utf-8")
    write_yaml(
        ROOT / "folder.yml",
        {"info": {"name": "Onboarding", "type": "folder", "seq": 5}, "docs": guide},
    )
    postman_folders = defaultdict(list)
    for folder_seq, folder in enumerate(FOLDERS, 1):
        destination = ROOT / f"{folder_seq:02d}-{slug(folder)}"
        write_yaml(
            destination / "folder.yml",
            {
                "info": {"name": folder, "type": "folder", "seq": folder_seq},
                "docs": f"# {folder}\n\nAPI reference requests. Follow scenarios A–G in the Onboarding folder Docs. Do not run all mutually exclusive review actions consecutively.\n",
            },
        )
        selected = [e for e in entries if e["folder"] == folder]
        for seq, e in enumerate(selected, 1):
            method, path = e["method"], e["path"]
            url = "{{base_url}}" + re.sub(
                r"\{([^}]+)\}",
                lambda m: "{{" + IDS.get(m[1], m[1]) + "}}",
                path.removeprefix("/api/v1"),
            )
            headers = []
            if e["body"] is not None:
                headers.append({"name": "Content-Type", "value": "application/json"})
            if path in {
                "/api/v1/auth/login",
                "/api/v1/auth/refresh",
                "/api/v1/auth/logout",
            }:
                headers.append({"name": "Origin", "value": "{{api_origin}}"})
            http = {
                "method": method,
                "url": url,
                "headers": headers,
                "auth": {"type": "bearer", "token": "{{" + e["token"] + "}}"}
                if e["token"]
                else {"type": "none"},
            }
            if e["body"] is not None:
                http["body"] = {"type": "json", "data": json.dumps(e["body"], indent=2)}
            required = sorted(set(re.findall(r"\{\{([^}]+)\}\}", json.dumps(http))))
            before = "".join(f"bru.deleteVar({json.dumps(v)});\n" for v in e["capture"])
            before += (
                "const lookup = name => bru.getVar(name) ?? bru.getEnvVar(name);\n"
            )
            before += f'for (const name of {json.dumps(required)}) {{ const value = lookup(name); if (value === undefined || value === null || String(value).trim() === "") throw new Error("Missing variable " + name + "; configure the environment or run the prerequisite request."); }}\n'
            if e["body"] is not None:
                before += 'function resolveBody(value) { if (typeof value === "string") return value.replace(/\\{\\{([^}]+)\\}\\}/g, (_, name) => String(lookup(name))); if (Array.isArray(value)) return value.map(resolveBody); if (value && typeof value === "object") return Object.fromEntries(Object.entries(value).map(([name, entry]) => [name, resolveBody(entry)])); return value; }\n'
                before += f"req.setBody(resolveBody({json.dumps(e['body'])}));\n"
            js = f'test("Expected HTTP {e["expected"]}", function () {{ expect(res.getStatus()).to.equal({e["expected"]}); }});\n'
            if e["expected"] < 400:
                js += 'test("VMIS success and required fields", function () { expect(res.getBody().success).to.equal(true); expect(res.getBody()).to.have.property("data"); });\n'
            else:
                js += 'test("Documented error envelope", function () { expect(res.getBody()).to.have.property("detail"); });\n'
            for var, field in e["capture"].items():
                js += f'if (res.getStatus() === {e["expected"]} && res.getBody().data?.{field} != null) {{ bru.setVar("{var}", res.getBody().data.{field}); }} else {{ bru.deleteVar("{var}"); }}\n'
                if field not in {"verification_id"}:
                    js += f'test("Required {field}", function () {{ expect(res.getBody().data).to.have.property("{field}"); }});\n'
            if (
                path.endswith(
                    (
                        "/approve",
                        "/verify",
                        "/request-revision",
                        "/reject",
                        "/resubmit",
                        "/cancel",
                    )
                )
                and e["expected"] < 400
            ):
                state = {
                    "approve": "APPROVED",
                    "verify": "VERIFIED",
                    "request-revision": "REVISION_REQUIRED",
                    "reject": "REJECTED",
                    "resubmit": "PENDING",
                    "cancel": "CANCELLED",
                }[path.rsplit("/", 1)[1]]
                if "organization-memberships" in path:
                    state = "ACTIVE" if path.endswith("/approve") else "REMOVED"
                js += f'test("Workflow transition", function () {{ expect(res.getBody().data.status).to.equal("{state}"); }});\n'
            docs = contract(path, method, e["op"], e["body"], e["expected"], e["intro"])
            write_yaml(
                destination / (slug(e["name"]) + ".yml"),
                {
                    "info": {"name": e["name"], "type": "http", "seq": seq},
                    "http": http,
                    "runtime": {
                        "scripts": [
                            {"type": "before-request", "code": before},
                            {"type": "tests", "code": js},
                        ]
                    },
                    "settings": {
                        "encodeUrl": True,
                        "timeout": 60000,
                        "followRedirects": False,
                        "maxRedirects": 5,
                        "forwardAuthorizationHeader": False,
                    },
                    "docs": docs,
                },
            )
            req = {
                "method": method,
                "url": url,
                "header": [{"key": h["name"], "value": h["value"]} for h in headers],
                "description": docs,
                "auth": {
                    "type": "bearer",
                    "bearer": [
                        {
                            "key": "token",
                            "value": "{{" + e["token"] + "}}",
                            "type": "string",
                        }
                    ],
                }
                if e["token"]
                else {"type": "noauth"},
            }
            if e["body"] is not None:
                req["body"] = {
                    "mode": "raw",
                    "raw": json.dumps(e["body"], indent=2),
                    "options": {"raw": {"language": "json"}},
                }
            post_js = (
                js.replace("res.getStatus()", "pm.response.code")
                .replace("res.getBody()", "pm.response.json()")
                .replace("test(", "pm.test(")
                .replace("expect(", "pm.expect(")
                .replace("bru.setVar(", "pm.environment.set(")
                .replace("bru.deleteVar(", "pm.environment.unset(")
            )
            post_before = (
                before.replace("bru.deleteVar(", "pm.environment.unset(")
                .replace(
                    "bru.getVar(name) ?? bru.getEnvVar(name)", "pm.variables.get(name)"
                )
                .replace(
                    "req.setBody(resolveBody(",
                    "pm.request.body.update(JSON.stringify(resolveBody(",
                )
            )
            if e["body"] is not None:
                post_before = post_before.removesuffix(");\n") + "));\n"
            postman_folders[folder].append(
                {
                    "name": e["name"],
                    "request": req,
                    "event": [
                        {
                            "listen": "prerequest",
                            "script": {
                                "type": "text/javascript",
                                "exec": post_before.splitlines(),
                            },
                        },
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": post_js.splitlines(),
                            },
                        },
                    ],
                }
            )
    variables = [
        {"name": "base_url", "value": "http://localhost:8000/api/v1"},
        {"name": "api_origin", "value": "http://localhost:8000"},
    ]
    for name in [
        "user_email",
        "user_username",
        "applicant_email",
        "admin_email",
        "cluster_coordinator_email",
        "organization_id",
        "organization_type_id",
        "organization_request_id",
        "consent_id",
        "coordinator_application_id",
        "location_id",
        "document_file_id",
        "supporting_file_id",
        "membership_id",
        "assignment_id",
        "user_id",
        "verification_id",
        "email_job_id",
    ]:
        variables.append({"name": name, "value": ""})
    for name in [
        "user_password",
        "applicant_password",
        "admin_password",
        "cluster_coordinator_password",
        "volunteer_token",
        "user_token",
        "admin_token",
        "cluster_coordinator_token",
        "unrelated_coordinator_token",
        "verification_token",
    ]:
        variables.append({"name": name, "secret": True})
    write_yaml(
        Path("vmis-api-docs/environments/onboarding local.yml"),
        {"name": "onboarding local", "variables": variables},
    )
    collection_path = Path("postman/VMIS_Files.postman_collection.json")
    existing = json.loads(collection_path.read_text(encoding="utf-8"))
    existing["item"] = [f for f in existing["item"] if f.get("name") != "Onboarding"]
    existing["item"].append(
        {
            "name": "Onboarding",
            "description": guide,
            "item": [
                {"name": name, "item": items} for name, items in postman_folders.items()
            ],
        }
    )
    keys = {v["key"] for v in existing.get("variable", [])}
    existing.setdefault("variable", []).extend(
        {"key": v["name"], "value": v.get("value", "")}
        for v in variables
        if v["name"] not in keys
    )
    collection_path.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
    env_path = Path("postman/VMIS_Files.postman_environment.json")
    env = json.loads(env_path.read_text(encoding="utf-8"))
    keys = {v["key"] for v in env["values"]}
    env["values"].extend(
        {
            "key": v["name"],
            "value": v.get("value", ""),
            "type": "secret" if v.get("secret") else "default",
            "enabled": True,
        }
        for v in variables
        if v["name"] not in keys
    )
    env_path.write_text(json.dumps(env, indent=2) + "\n", encoding="utf-8")
    print(
        f"Generated {len(entries)} onboarding requests in existing Bruno/Postman collections"
    )


if __name__ == "__main__":
    main()
