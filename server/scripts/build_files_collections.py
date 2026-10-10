"""Regenerate Files-only native Bruno and Postman documentation; preserve Locations assets."""

import argparse
import json
import re
from pathlib import Path

import yaml

from app.main import app
from scripts.prepare_file_upload_samples import sample_pdf

ROOT = Path("vmis-api-docs")
SPEC = app.openapi()
SINGLE = {
    "filename": "sample.pdf",
    "content_type": "application/pdf",
    "size_bytes": "{{single_size_bytes}}",
    "purpose": "GENERAL_PRIVATE_DOCUMENT",
}
MULTI = {
    **SINGLE,
    "filename": "multipart.pdf",
    "size_bytes": "{{multipart_size_bytes}}",
}
PARTS = {
    "parts": [
        {"part_number": 1, "etag": "{{part_1_etag}}"},
        {"part_number": 2, "etag": "{{part_2_etag}}"},
    ]
}
entries = []


def add(
    folder,
    name,
    method,
    path,
    *,
    expected=200,
    body=None,
    save=None,
    raw=False,
    bearer="access_token",
    file=None,
    intro="",
    before="",
    after="",
):
    entries.append(
        {
            "folder": folder,
            "name": name,
            "method": method,
            "path": path,
            "expected": expected,
            "body": body,
            "save": save or {},
            "raw": raw,
            "bearer": bearer,
            "file": file,
            "intro": intro,
            "before": before,
            "after": after,
        }
    )


add(
    "01 Authentication and Health",
    "Login",
    "POST",
    "/auth/login",
    body={"email": "{{admin_email}}", "password": "{{admin_password}}"},
    bearer=None,
    save={"access_token": "data.access_token"},
    intro="Set administrator credentials in the Files environment. Capture access_token; refresh remains in the native client's cookie jar.",
)
add(
    "01 Authentication and Health",
    "Current user and permissions",
    "GET",
    "/auth/me",
    intro="ADMIN needs all file permissions for the full workflow; own-file operations can also be used by VOLUNTEER/COORDINATOR after seeding.",
)
add(
    "01 Authentication and Health",
    "Refresh using cookie jar",
    "POST",
    "/auth/refresh",
    bearer=None,
    save={"access_token": "data.access_token"},
    intro="Rotate the opaque refresh cookie and update the runtime access JWT. Reuse this before completing long uploads when the access token expires.",
)
add(
    "01 Authentication and Health",
    "Storage health",
    "GET",
    "/files/storage/health",
    intro="Requires files.manage. HeadBucket checks the configured private bucket without revealing its name or credentials.",
)
add(
    "01 Authentication and Health",
    "Application readiness",
    "GET",
    "../health/ready",
    bearer=None,
    intro="Checks PostgreSQL and configured storage. Unavailable required dependencies return 503; disabled storage is explicit.",
)
add(
    "02 Single Upload",
    "Create single upload",
    "POST",
    "/files/uploads",
    expected=201,
    body=SINGLE,
    save={
        "file_id": "data.file_id",
        "upload_session_id": "data.upload_session_id",
        "upload_url": "data.upload_url",
        "single_required_headers": "data.required_headers",
    },
    intro="Default sample is below the multipart threshold. Returns a PRIVATE temporary pending file and signed staging PUT. Large requests automatically return MULTIPART instead.",
)
add(
    "02 Single Upload",
    "PUT binary directly to storage",
    "PUT",
    "{{upload_url}}",
    raw=True,
    bearer=None,
    file="single_file_path",
    before="const headers = bru.getVar('single_required_headers');\nif (!headers) throw new Error('Create the single upload first.');\nfor (const [name, value] of Object.entries(headers)) req.setHeader(name, value);\n",
    intro="Select the original PDF as the binary body. Before-request code sends every required signed header. No VMIS bearer auth or cookie is sent to storage. This request bypasses FastAPI.",
)
add(
    "02 Single Upload",
    "Complete single upload",
    "POST",
    "/files/uploads/{{upload_session_id}}/complete",
    intro="Requires files.upload and session ownership (or manage authority). HEAD and signature/size checks precede conditional publication to an immutable final key.",
)
add(
    "02 Single Upload",
    "Repeat completion safely",
    "POST",
    "/files/uploads/{{upload_session_id}}/complete",
    intro="Idempotency example: returns existing READY metadata without copying the object twice.",
)
add(
    "02 Single Upload",
    "Read file metadata",
    "GET",
    "/files/{{file_id}}",
    intro="Requires files.view_own for the owner, or explicit files.view_all/files.manage for another user. Storage credentials, bucket and key are omitted.",
)
add(
    "02 Single Upload",
    "List own files",
    "GET",
    "/files?page=1&page_size=20",
    intro="Requires files.view_own. Page defaults 1/20, maximum page_size=100; undeleted owned records only.",
)
add(
    "02 Single Upload",
    "Create download URL",
    "POST",
    "/files/{{file_id}}/download-url",
    save={"download_url": "data.download_url"},
    intro="READY, unexpired file and authorized actor required. HEAD verifies integrity; attachment GET expires after the configured short TTL.",
)
add(
    "02 Single Upload",
    "GET binary directly from storage",
    "GET",
    "{{download_url}}",
    raw=True,
    bearer=None,
    intro="Download directly without VMIS Authorization. The signed response forces an attachment and application/octet-stream; do not log the URL.",
)
add(
    "03 Multipart Upload",
    "Initiate multipart",
    "POST",
    "/files/multipart/initiate",
    expected=201,
    body=MULTI,
    save={
        "multipart_file_id": "data.file_id",
        "multipart_session_id": "data.upload_session_id",
        "expected_part_size": "data.part_size_bytes",
        "expected_total_parts": "data.total_parts",
    },
    intro="The generated default sample is 9 MiB and explicitly uses two parts of 8 MiB + 1 MiB. Match the sample generator to your configured part size. Provider upload IDs stay private.",
)
for number in (1, 2):
    add(
        "03 Multipart Upload",
        f"Presign part {number}",
        "POST",
        f"/files/multipart/{{{{multipart_session_id}}}}/parts/{number}/presign",
        save={f"part_{number}_url": "data.upload_url"},
        intro=f"Presign expected part {number} on demand. Part size is returned; sessions must be active, unexpired and authorized.",
    )
    add(
        "03 Multipart Upload",
        f"PUT part {number} directly",
        "PUT",
        f"{{{{part_{number}_url}}}}",
        raw=True,
        bearer=None,
        file=f"part_{number}_file_path",
        after=f"""const tag = res.getHeader('etag');
if (res.getStatus() === 200 && typeof tag === 'string' && tag.length) {{
  bru.setVar('part_{number}_etag', tag.replace(/^"|"$/g, ''));
}} else {{ throw new Error('Part upload failed or ETag is missing. Check RustFS CORS/header exposure.'); }}
""",
        intro="Upload the exact generated binary slice. Capture ETag for completion. No VMIS Authorization, file identity or ACL header is sent.",
    )
add(
    "03 Multipart Upload",
    "Invalid part number rejected",
    "POST",
    "/files/multipart/{{multipart_session_id}}/parts/3/presign",
    expected=422,
    intro="Default fixture has exactly two expected parts. Part 3 is rejected while the session is active.",
)
add(
    "03 Multipart Upload",
    "Complete multipart",
    "POST",
    "/files/multipart/{{multipart_session_id}}/complete",
    body=PARTS,
    intro="Submit all expected parts in ascending order. Actual RustFS part count, sizes and ETags are checked before assembly, content verification and final publication.",
)
add(
    "03 Multipart Upload",
    "Repeat multipart completion",
    "POST",
    "/files/multipart/{{multipart_session_id}}/complete",
    body=PARTS,
    intro="Returns existing completed metadata without repeating the provider complete/copy operation.",
)
add(
    "03 Multipart Upload",
    "Multipart download URL",
    "POST",
    "/files/{{multipart_file_id}}/download-url",
    save={"multipart_download_url": "data.download_url"},
    intro="Same private access/integrity checks as a single file.",
)
add(
    "03 Multipart Upload",
    "GET completed multipart binary",
    "GET",
    "{{multipart_download_url}}",
    raw=True,
    bearer=None,
    intro="Direct attachment download from the signed public endpoint.",
)
add(
    "04 Abort",
    "Initiate upload to abort",
    "POST",
    "/files/multipart/initiate",
    expected=201,
    body=MULTI,
    save={
        "abort_file_id": "data.file_id",
        "abort_session_id": "data.upload_session_id",
    },
    intro="Creates a separate test session; does not abort the previously completed file.",
)
for name in ("Abort multipart", "Repeat abort safely"):
    add(
        "04 Abort",
        name,
        "POST",
        "/files/multipart/{{abort_session_id}}/abort",
        intro="Requires files.upload and authorized session access. Provider abort is idempotent; session becomes ABORTED and file FAILED.",
    )
add(
    "04 Abort",
    "Aborted session cannot presign",
    "POST",
    "/files/multipart/{{abort_session_id}}/parts/1/presign",
    expected=409,
    intro="ABORTED sessions cannot issue more upload URLs.",
)
add(
    "04 Abort",
    "Aborted session cannot complete",
    "POST",
    "/files/multipart/{{abort_session_id}}/complete",
    body=PARTS,
    expected=409,
    intro="ABORTED sessions cannot become READY.",
)
add(
    "05 Validation and Access",
    "Anonymous upload rejected",
    "POST",
    "/files/uploads",
    body=SINGLE,
    expected=401,
    bearer=None,
    intro="No authentication is sent; uploads are never unrestricted anonymous storage.",
)
add(
    "05 Validation and Access",
    "SVG content type rejected",
    "POST",
    "/files/uploads",
    body={**SINGLE, "filename": "unsafe.svg", "content_type": "image/svg+xml"},
    expected=422,
    intro="SVG is outside the initial allowlist; signature checking alone cannot sanitize SVG scripts.",
)
add(
    "05 Validation and Access",
    "Oversized upload rejected",
    "POST",
    "/files/uploads",
    body={**SINGLE, "size_bytes": 1073741825},
    expected=413,
    intro="Uses default 1 GiB maximum + one byte. Adjust this value if the deployment changes its maximum.",
)
add(
    "05 Validation and Access",
    "Client cannot choose public storage",
    "POST",
    "/files/uploads",
    body={
        **SINGLE,
        "visibility": "PUBLIC",
        "bucket": "other",
        "object_key": "client-key",
    },
    expected=422,
    intro="Extra body fields are forbidden. Policy, private bucket, owner and object keys are server-controlled.",
)
add(
    "05 Validation and Access",
    "Create pending upload without bytes",
    "POST",
    "/files/uploads",
    body=SINGLE,
    expected=201,
    save={
        "pending_file_id": "data.file_id",
        "pending_session_id": "data.upload_session_id",
    },
    intro="Creates a separate missing-object test record. Its URL is deliberately not used.",
)
add(
    "05 Validation and Access",
    "Complete before PUT rejected",
    "POST",
    "/files/uploads/{{pending_session_id}}/complete",
    expected=409,
    intro="A client claiming upload success is insufficient: HEAD must find the staged object. The session remains retryable until expiry.",
)
add(
    "05 Validation and Access",
    "Other user metadata denied",
    "GET",
    "/files/{{file_id}}",
    expected=404,
    bearer="other_access_token",
    intro="Set a valid active different-user JWT without files.view_all/manage. An expired token gives 401 and does not prove owner isolation.",
)
add(
    "05 Validation and Access",
    "Other user download denied",
    "POST",
    "/files/{{file_id}}/download-url",
    expected=404,
    bearer="other_access_token",
    intro="Same cross-user denial; no filename or signed URL is disclosed.",
)
add(
    "05 Validation and Access",
    "Duplicate part numbers rejected",
    "POST",
    "/files/multipart/{{multipart_session_id}}/complete",
    body={
        "parts": [{"part_number": 1, "etag": "abc"}, {"part_number": 1, "etag": "abc"}]
    },
    expected=422,
    intro="Schema validation rejects duplicates before checking lifecycle or calling S3.",
)
for variable, label in (
    ("file_id", "single"),
    ("multipart_file_id", "multipart"),
    ("abort_file_id", "aborted"),
    ("pending_file_id", "pending"),
):
    add(
        "06 Cleanup",
        f"Soft delete {label} test file",
        "DELETE",
        "/files/{{" + variable + "}}",
        intro="Logical deletion preserves database and storage records. These demo uploads are temporary/unattached; ordinary users cannot delete promoted files.",
    )
    add(
        "06 Cleanup",
        f"Purge {label} test file as administrator",
        "POST",
        "/files/{{" + variable + "}}/purge",
        intro="Requires files.manage and prior soft deletion. Physically removes the verified object; staging cleanup waits for issued PUT URLs to expire plus grace. DB records remain.",
    )
add(
    "06 Cleanup",
    "Logout",
    "POST",
    "/auth/logout",
    bearer=None,
    after="bru.deleteVar('access_token');\n",
    intro="Revoke the refresh session and clear its cookie. Already issued access JWTs expire naturally; remove the runtime token locally.",
)
add(
    "99 Manual Expiration",
    "Expired session cannot complete",
    "POST",
    "/files/uploads/{{expired_upload_session_id}}/complete",
    expected=409,
    intro="Manual-only prerequisite: create a separate single session, do not PUT, wait past its session_expires_at, and set expired_upload_session_id. Do not substitute the ordinary pending ID before it expires; that tests missing-object handling instead. Exclude this folder from automatic happy-path runs.",
)


class Dumper(yaml.SafeDumper):
    def increase_indent(self, flow=False, indentless=False):
        return super().increase_indent(flow, False)


def scalar(d, value):
    return d.represent_scalar(
        "tag:yaml.org,2002:str", value, style="|" if "\n" in value else None
    )


Dumper.add_representer(str, scalar)


def write_yaml(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.dump(
            content, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=100
        ),
        encoding="utf-8",
    )


def slug(value):
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def dump_body(body):
    data = json.dumps(body, indent=2)
    for name in ("single_size_bytes", "multipart_size_bytes"):
        data = data.replace('"{{' + name + '}}"', "{{" + name + "}}")
    return data


def contract(entry):
    path = entry["path"].split("?")[0]
    if entry["raw"] or path.startswith(".."):
        return None
    path = "/api/v1" + re.sub(r"\{\{([^}]+)\}\}", r"{\1}", path)
    for template, operations in SPEC["paths"].items():
        pattern = re.sub(r"\{[^}]+\}", r"[^/]+", template)
        if re.fullmatch(pattern, path) and entry["method"].lower() in operations:
            return template, operations[entry["method"].lower()]
    raise ValueError(path)


def resolve(schema):
    return (
        SPEC["components"]["schemas"][schema["$ref"].rsplit("/", 1)[1]]
        if "$ref" in schema
        else schema
    )


def describe(schema):
    schema = resolve(schema)
    if "anyOf" in schema:
        return " or ".join(describe(s) for s in schema["anyOf"])
    result = schema.get("format", schema.get("type", "object"))
    if "enum" in schema:
        result = ", ".join(str(v) for v in schema["enum"])
    for key, label in [
        ("minLength", "min length"),
        ("maxLength", "max length"),
        ("minimum", "min"),
        ("maximum", "max"),
        ("exclusiveMinimum", "greater than"),
        ("minItems", "min items"),
        ("maxItems", "max items"),
        ("pattern", "pattern"),
    ]:
        if key in schema:
            value = schema[key]
            if isinstance(value, float) and value.is_integer():
                value = int(value)
            result += f"; {label} {value}"
    if "default" in schema:
        result += "; default " + json.dumps(schema["default"])
    return result


def authorization(entry):
    path, method = entry["path"], entry["method"]
    if entry["raw"]:
        return "No VMIS Authorization header. The signed URL grants only the requested storage operation until its expiry."
    if path.startswith("../health/"):
        return "Public health endpoint; no login or file permission is required."
    if path.startswith("/auth/"):
        return (
            "Bearer access token for an active user; no file permission is required."
            if method == "GET"
            else "No bearer token: login uses email/password; refresh/logout use the HttpOnly `vmis_refresh` cookie in Bruno's cookie jar. Send `Origin: {{api_origin}}`."
        )
    if path == "/files/storage/health" or path.endswith("/purge"):
        return (
            "Requires `files.manage`. Purge additionally requires a soft-deleted temporary file; promoted files require future domain retention authorization."
            if path.endswith("/purge")
            else "Requires `files.manage`. Performs HeadBucket; infrastructure identifiers are omitted."
        )
    if path.startswith(("/files/uploads", "/files/multipart")):
        return "Requires `files.upload`. Existing sessions must belong to the current user; a caller with `files.manage` may manage another user's session, but still needs `files.upload`."
    if path.startswith("/files?"):
        return "Requires `files.view_own`. This endpoint lists only the current user's undeleted records; it is not an all-users catalog."
    if method == "DELETE":
        return "Own temporary file: `files.delete_own` or `files.manage`. Another user's file: `files.manage`. Promoted files are rejected even for ADMIN."
    return "Owner: `files.view_own`, `files.view_all` or `files.manage`. Another user's private file: `files.view_all` or `files.manage`. Unauthorized foreign records are hidden with HTTP 404."


def response_example(entry):
    """Illustrative values, never real credentials or generated signed URLs."""
    path = entry["path"]
    if entry["expected"] >= 400:
        messages = {
            "Anonymous upload rejected": "Missing bearer token",
            "SVG content type rejected": "Unsupported content type for this purpose",
            "Oversized upload rejected": "File exceeds the allowed upload size",
            "Complete before PUT rejected": "Upload object is missing; PUT the file before completing",
            "Other user metadata denied": "File not found",
            "Other user download denied": "File not found",
            "Invalid part number rejected": "Part number is outside the expected range",
            "Aborted session cannot presign": "Upload session is no longer active",
            "Aborted session cannot complete": "Upload session is no longer active",
            "Expired session cannot complete": "Upload session has expired",
        }
        if entry["name"] == "Client cannot choose public storage":
            return {
                "detail": [
                    {
                        "type": "extra_forbidden",
                        "loc": ["body", "visibility"],
                        "msg": "Extra inputs are not permitted",
                        "input": "PUBLIC",
                    }
                ]
            }
        if entry["name"] == "Duplicate part numbers rejected":
            return {
                "detail": [
                    {
                        "type": "value_error",
                        "loc": ["body", "parts"],
                        "msg": "Value error, Part numbers must be unique and in ascending order",
                    }
                ]
            }
        return {"detail": messages[entry["name"]]}
    if entry["raw"]:
        return None
    fid = "11111111-1111-4111-8111-111111111111"
    sid = "22222222-2222-4222-8222-222222222222"
    created = "2026-10-05T09:00:00Z"
    verified = "2026-10-05T09:00:01Z"
    if path in {"/auth/login", "/auth/refresh"}:
        data = {
            "access_token": "<access JWT saved at runtime>",
            "token_type": "bearer",
            "expires_in": 900,
        }
    elif path == "/auth/me":
        data = {
            "id": fid,
            "email": "admin@example.com",
            "username": "admin",
            "status": "ACTIVE",
            "permissions": [
                "files.upload",
                "files.view_own",
                "files.delete_own",
                "files.view_all",
                "files.manage",
            ],
        }
    elif path == "/auth/logout":
        data = None
    elif path.startswith("../health/"):
        data = {"database": "healthy", "storage": "healthy", "files_enabled": True}
    elif path == "/files/storage/health":
        data = {
            "status": "healthy",
            "provider": "s3",
            "malware_scanning": "NOT_CONFIGURED",
        }
    elif path in {"/files/uploads", "/files/multipart/initiate"}:
        multipart = path.endswith("initiate")
        data = {
            "file_id": fid,
            "upload_session_id": sid,
            "upload_type": "MULTIPART" if multipart else "SINGLE",
            "upload_method": None if multipart else "PUT",
            "upload_url": None
            if multipart
            else "https://storage.example.bt/vmis-private/staging-object?<signed-query>",
            "required_headers": {}
            if multipart
            else {"Content-Type": "application/pdf", "x-amz-meta-file-id": fid},
            "expires_at": "2026-10-05T10:00:00Z"
            if multipart
            else "2026-10-05T09:15:00Z",
            "session_expires_at": "2026-10-05T10:00:00Z",
            "max_size_bytes": 1073741824,
            "part_size_bytes": 8388608 if multipart else None,
            "total_parts": 2 if multipart else None,
        }
    elif path.endswith("/presign"):
        number = 2 if "/parts/2/" in path else 1
        data = {
            "upload_session_id": sid,
            "part_number": number,
            "size_bytes": 1048576 if number == 2 else 8388608,
            "upload_url": "https://storage.example.bt/vmis-private/staging-object?<signed-part-query>",
            "upload_method": "PUT",
            "required_headers": {},
            "expires_at": "2026-10-05T09:15:00Z",
        }
    elif path.endswith("/download-url"):
        data = {
            "file_id": fid,
            "download_url": "https://storage.example.bt/vmis-private/verified-object?<signed-query>",
            "expires_at": "2026-10-05T09:05:00Z",
        }
    else:
        aborted = "abort" in entry["name"].lower()
        pending = "pending" in entry["name"].lower()
        deleted = entry["method"] == "DELETE" or path.endswith("/purge")
        multipart = "multipart" in entry["name"].lower()
        ready = not aborted and not pending
        data = {
            "id": fid,
            "original_filename": "multipart.pdf" if multipart else "sample.pdf",
            "mime_type": "application/pdf",
            "detected_mime_type": "application/pdf" if ready else None,
            "size_bytes": (9437184 if multipart else 608) if ready else None,
            "checksum_sha256": None,
            "visibility": "PRIVATE",
            "status": "DELETED" if deleted else ("READY" if ready else "FAILED"),
            "scan_status": "NOT_CONFIGURED",
            "purpose": "GENERAL_PRIVATE_DOCUMENT",
            "is_temporary": True,
            "expires_at": "2026-10-06T09:00:01Z",
            "verified_at": verified if ready else None,
            "created_at": created,
            "updated_at": verified,
            "deleted_at": verified if deleted else None,
            "purged_at": verified if path.endswith("/purge") else None,
        }
    message = {
        "/auth/login": "Login successful",
        "/auth/refresh": "Token refreshed successfully",
        "/auth/me": "Current user retrieved successfully",
        "/auth/logout": "Logout successful",
    }.get(path)
    result = {"success": True, "message": message, "data": data}
    if path.startswith("/files?"):
        result["data"] = [data]
        result["meta"] = {
            "page": 1,
            "page_size": 20,
            "total_items": 1,
            "total_pages": 1,
            "has_next": False,
            "has_previous": False,
        }
    return result


def docs(entry):
    lines = [
        f"# {entry['name']}",
        "",
        "`"
        + entry["method"]
        + " "
        + (
            entry["path"]
            if entry["raw"]
            else (
                entry["path"][2:]
                if entry["path"].startswith("../")
                else "/api/v1" + entry["path"]
            )
        )
        + "`",
        "",
        entry["intro"],
        "",
        "## Authorization and prerequisites",
        "",
    ]
    lines += [authorization(entry)]
    if entry["bearer"]:
        lines += [
            f"Send `Authorization: Bearer {{{{{entry['bearer']}}}}}`. Run Login first; refresh uses the cookie jar."
        ]
    values = set(
        re.findall(r"\{\{([^}]+)\}\}", entry["path"] + json.dumps(entry["body"]))
    )
    if entry["file"]:
        values.add(entry["file"])
    if entry["bearer"]:
        values.add(entry["bearer"])
    if values:
        lines += [
            "Prerequisite variables: "
            + ", ".join("`" + v + "`" for v in sorted(values))
            + "."
        ]
    if entry["save"]:
        lines += [
            "Captures runtime variables: "
            + ", ".join("`" + v + "`" for v in entry["save"])
            + ". Saved values are cleared on failure; signed URLs are not environment-file credentials."
        ]
    lines += ["", "## Request headers", ""]
    if entry["raw"]:
        lines += [
            "Single PUT: send every `required_headers` value returned by Create Upload (Content-Type, x-amz-meta-file-id and encryption header if returned). Multipart part PUT: use the exact binary slice; normally no additional signed headers. Direct GET: use the captured signed URL unchanged. Do not add VMIS bearer authentication, re-encode the URL, or follow redirects."
        ]
    else:
        lines += [
            "JSON bodies use `Content-Type: application/json`. Bodyless completion, abort, download-url, DELETE and purge requests require no JSON payload. Files API responses use `Cache-Control: no-store` and `X-Content-Type-Options: nosniff`."
        ]
        if entry["path"].startswith("/auth/") and entry["method"] == "POST":
            lines += [
                "Use `Origin: {{api_origin}}` (origin only, without /api/v1); keep the cookie jar enabled for refresh/logout."
            ]
    result = contract(entry)
    if result:
        _template, operation = result
        params = operation.get("parameters", [])
        if params:
            lines += [
                "",
                "## Parameters",
                "",
                "| Name | Location | Required | Type and limits |",
                "| --- | --- | --- | --- |",
            ]
            for p in params:
                lines += [
                    f"| `{p['name']}` | {p['in']} | {'yes' if p.get('required') else 'no'} | {describe(p['schema'])} |"
                ]
        if "requestBody" in operation:
            model = resolve(
                operation["requestBody"]["content"]["application/json"]["schema"]
            )
            lines += [
                "",
                "## JSON fields",
                "",
                "| Field | Required | Type and limits |",
                "| --- | --- | --- |",
            ]
            for k, v in model["properties"].items():
                lines += [
                    f"| `{k}` | {'yes' if k in model.get('required', []) else 'no'} | {describe(v)} |"
                ]
            if "parts" in model["properties"]:
                lines += [
                    "",
                    "Each part has integer part_number (1..10000) and a quoted/unquoted hexadecimal S3 ETag. Numbers must be unique and ascending; the service also validates actual expected count and sizes.",
                ]
            lines += [
                "",
                "The Files input schemas reject extra fields. Clients cannot set bucket/key/owner/status/visibility.",
            ]
        code = str(entry["expected"])
        if (
            entry["expected"] < 400
            and code in operation["responses"]
            and "content" in operation["responses"][code]
        ):
            shape = resolve(
                operation["responses"][code]["content"]["application/json"]["schema"]
            )
            lines += [
                "",
                "## Response",
                "",
                "Expected **HTTP "
                + code
                + "**. VMIS success envelope: success=true, message (normally null), data; paginated lists additionally return meta.",
            ]
            data = resolve(shape["properties"]["data"])
            if data.get("type") == "object":
                lines += ["", "| data field | Type |", "| --- | --- |"]
                for k, v in data.get("properties", {}).items():
                    lines += [f"| `{k}` | {describe(v)} |"]
            elif data.get("type") == "array":
                lines += [
                    "",
                    "data is an array of safe file metadata. meta contains page, page_size, total_items, total_pages, has_next and has_previous.",
                ]
        else:
            lines += [
                "",
                "## Response",
                "",
                "Expected **HTTP "
                + code
                + "**, with FastAPI detail. This is a deliberate negative example.",
            ]
    elif entry["path"].startswith("../health/"):
        lines += [
            "",
            "## Response",
            "",
            "Expected HTTP 200 with the VMIS JSON envelope. data contains database, storage and files_enabled. A required dependency outage returns HTTP 503 with dependency status in detail; disabled storage is explicitly reported as disabled.",
        ]
    else:
        lines += [
            "",
            "## Response",
            "",
            "Expected **HTTP "
            + str(entry["expected"])
            + "**. Direct storage responses are binary or empty, not the VMIS JSON envelope.",
        ]
    if entry["body"] is not None:
        lines += [
            "",
            "Configured Bruno body (variables are interpolated before sending):",
            "",
            "```json",
            dump_body(entry["body"]),
            "```",
        ]
    example = response_example(entry)
    if example is not None:
        lines += [
            "",
            "### Example response",
            "",
            "Illustrative values; IDs, timestamps, limits and permissions depend on the server. URL/JWT placeholders are not usable credentials.",
            "",
            "```json",
            json.dumps(example, indent=2),
            "```",
        ]
        if entry["name"] == "Client cannot choose public storage":
            lines += [
                "The example shows one validation entry; a request with several forbidden fields returns several entries."
            ]
    else:
        lines += [
            "",
            "Direct S3 responses do not use the JSON envelope. Successful PUT is normally empty and includes ETag; successful GET returns raw file bytes with attachment disposition. The part scripts capture ETags automatically.",
        ]
    lines += [
        "",
        "## Security and errors",
        "",
        "Signed URLs are temporary bearer credentials: do not log, persist or share them. Downloads use attachment/octet-stream; uploaded objects are private. Malware scanning is NOT_CONFIGURED; signature validation is not an antivirus scan.",
        "",
        "401: authentication; 403: permission/Origin denial; 404: missing or unauthorized private record; 409: lifecycle or object consistency; 413: size/part-count limit; 422: input/content validation; 503: storage unavailable. API failures use detail (validation errors may be an array). Direct S3 failures may be XML; inspect the status without exposing the signed URL.",
        "",
        "See the Files folder Docs and server/docs/storage.md for setup, policies, multipart rules, temporary expiry, cleanup and deployment requirements.",
    ]
    return "\n".join(lines) + "\n"


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument(
    "--bruno-only",
    action="store_true",
    help="Update Bruno assets without writing existing Postman files",
)
args = parser.parse_args()
folders = {}
post_folders = {}
for entry in entries:
    folder = entry["folder"]
    folders.setdefault(folder, [])
    post_folders.setdefault(folder, [])
    seq = len(folders[folder]) + 1
    url = (
        entry["path"]
        if entry["raw"]
        else (
            "{{api_origin}}" + entry["path"][2:]
            if entry["path"].startswith("../")
            else "{{base_url}}" + entry["path"]
        )
    )
    http = {"method": entry["method"], "url": url, "headers": []}
    if entry["bearer"]:
        http["auth"] = {"type": "bearer", "token": "{{" + entry["bearer"] + "}}"}
    if entry["body"] is not None:
        http["headers"].append({"name": "Content-Type", "value": "application/json"})
        http["body"] = {"type": "json", "data": dump_body(entry["body"])}
    if "/auth/" in url and entry["method"] == "POST":
        http["headers"].append({"name": "Origin", "value": "{{api_origin}}"})
    if entry["file"]:
        http["body"] = {
            "type": "file",
            "data": [
                {
                    "filePath": "{{" + entry["file"] + "}}",
                    "contentType": "application/pdf"
                    if entry["name"].startswith("PUT binary")
                    else "application/octet-stream",
                    "selected": True,
                }
            ],
        }
    if entry["raw"] and entry["name"].startswith("PUT binary"):
        http["headers"] = [
            {"name": "Content-Type", "value": "application/pdf"},
            {"name": "x-amz-meta-file-id", "value": "{{file_id}}"},
        ]
    required = set(
        re.findall(
            r"\{\{([^}]+)\}\}",
            url
            + json.dumps(entry["body"])
            + (entry["bearer"] and "{{" + entry["bearer"] + "}}" or ""),
        )
    ) - {"base_url", "api_origin"}
    if entry["file"]:
        required.add(entry["file"])
    before = ""
    for variable in entry["save"]:
        before += f'bru.deleteVar("{variable}");\n'
    if required:
        before += (
            "const required = "
            + json.dumps(sorted(required))
            + ';\nfor (const name of required) {\n const value=bru.getVar(name) ?? bru.getEnvVar(name);\n if (value === undefined || value === null || String(value).trim() === "") throw new Error("Missing " + name + "; configure Files environment or run the preceding request.");\n}\n'
        )
    if entry["name"] == "Login":
        before += 'req.setBody({email:bru.getVar("admin_email") ?? bru.getEnvVar("admin_email"),password:bru.getVar("admin_password") ?? bru.getEnvVar("admin_password")});\n'
    before += entry["before"]
    after = ""
    for variable, expr in entry["save"].items():
        after += f'if (res.getStatus() === {entry["expected"]}) {{\n const value=res.getBody()?.{expr};\n if (value === undefined || value === null) {{ bru.deleteVar("{variable}"); throw new Error("Missing captured {variable}"); }}\n bru.setVar("{variable}",value);\n}} else {{ bru.deleteVar("{variable}"); }}\n'
    after += entry["after"]
    tests = f'test("Expected HTTP {entry["expected"]}", function () {{ expect(res.getStatus()).to.equal({entry["expected"]}); }});\n'
    if not entry["raw"]:
        tests += (
            'test("VMIS success envelope", function () { expect(res.getBody().success).to.equal(true); expect(res.getBody()).to.have.property("data"); });\n'
            if entry["expected"] < 400
            else 'test("Error detail", function () { expect(res.getBody()).to.have.property("detail"); });\n'
        )
    if entry["name"] == "Expired session cannot complete":
        tests += 'test("Expiry, not missing bytes", function () { expect(res.getBody().detail.toLowerCase()).to.include("expired"); });\n'
    scripts = (
        ([{"type": "before-request", "code": before}] if before else [])
        + ([{"type": "after-response", "code": after}] if after else [])
        + [{"type": "tests", "code": tests}]
    )
    item = {
        "info": {"name": entry["name"], "type": "http", "seq": seq},
        "http": http,
        "runtime": {"scripts": scripts},
        "settings": {
            "encodeUrl": not entry["raw"],
            "timeout": 60000,
            "followRedirects": False,
            "maxRedirects": 5,
            "forwardAuthorizationHeader": False,
        },
        "docs": docs(entry),
    }
    folders[folder].append(item)
    write_yaml(ROOT / "files" / slug(folder) / (slug(entry["name"]) + ".yml"), item)
    # Postman mirrors the same request definitions, without modifying the existing Locations collection.
    request = {
        "method": entry["method"],
        "url": url,
        "header": [{"key": h["name"], "value": h["value"]} for h in http["headers"]],
        "description": item["docs"],
        "auth": {
            "type": "bearer",
            "bearer": [
                {
                    "key": "token",
                    "value": "{{" + entry["bearer"] + "}}",
                    "type": "string",
                }
            ],
        }
        if entry["bearer"]
        else {"type": "noauth"},
    }
    if entry["body"] is not None:
        request["body"] = {
            "mode": "raw",
            "raw": dump_body(entry["body"]),
            "options": {"raw": {"language": "json"}},
        }
    if entry["file"]:
        request["body"] = {"mode": "file", "file": {"src": "{{" + entry["file"] + "}}"}}
    pre = ""
    if entry["name"] == "Login":
        pre = 'pm.request.body.update(JSON.stringify({email:pm.environment.get("admin_email"),password:pm.environment.get("admin_password")}));\n'
    if entry["name"] == "PUT binary directly to storage":
        pre += 'const h=pm.collectionVariables.get("single_required_headers"); if(!h) throw new Error("Create upload first"); for(const [key,value] of Object.entries(JSON.parse(h))) pm.request.headers.upsert({key,value});\n'
    post = f'pm.test("Expected HTTP {entry["expected"]}", () => pm.response.to.have.status({entry["expected"]}));\n'
    if not entry["raw"]:
        post += (
            'pm.test("Success envelope",()=>pm.expect(pm.response.json().success).to.eql(true));\n'
            if entry["expected"] < 400
            else 'pm.test("Error detail",()=>pm.expect(pm.response.json()).to.have.property("detail"));\n'
        )
    for variable, expr in entry["save"].items():
        post += (
            f'if(pm.response.code==={entry["expected"]}) pm.collectionVariables.set("{variable}", '
            + ("JSON.stringify(" if variable == "single_required_headers" else "")
            + f"pm.response.json().{expr}"
            + (")" if variable == "single_required_headers" else "")
            + f'); else pm.collectionVariables.unset("{variable}");\n'
        )
    if entry["raw"] and entry["name"].startswith("PUT part"):
        n = re.search(r"part (\d)", entry["name"])[1]
        post += f'if(pm.response.code===200) pm.collectionVariables.set("part_{n}_etag",pm.response.headers.get("ETag").replace(/^"|"$/g,""));\n'
    if entry["name"] == "Logout":
        post += 'pm.collectionVariables.unset("access_token");\n'
    if entry["name"] == "Expired session cannot complete":
        post += 'pm.test("Session is expired",()=>pm.expect(pm.response.json().detail.toLowerCase()).to.include("expired"));\n'
    events = (
        [
            {
                "listen": "prerequest",
                "script": {"type": "text/javascript", "exec": pre.splitlines()},
            }
        ]
        if pre
        else []
    ) + [
        {
            "listen": "test",
            "script": {"type": "text/javascript", "exec": post.splitlines()},
        }
    ]
    post_folders[folder].append(
        {
            "name": entry["name"],
            "request": request,
            "event": events,
            "protocolProfileBehavior": {
                "disableUrlEncoding": entry["raw"],
                "followRedirects": False,
            },
        }
    )

guide = (
    (ROOT / "files/README.md").read_text(encoding="utf-8")
    if (ROOT / "files/README.md").exists()
    else Path("docs/storage.md").read_text(encoding="utf-8")
)
write_yaml(
    ROOT / "files/folder.yml",
    {"info": {"name": "Files", "type": "folder", "seq": 4}, "docs": guide},
)
for seq, (folder, items) in enumerate(folders.items(), 1):
    write_yaml(
        ROOT / "files" / slug(folder) / "folder.yml",
        {
            "info": {"name": folder, "type": "folder", "seq": seq},
            "docs": f"# {folder}\n\nRun requests in order. All sample objects/records are synthetic test uploads. The Validation folder needs a different-user token; Manual Expiration requires a separate expired session and is excluded from normal runs. Refer to Files folder Docs for setup.\n",
        },
    )
variables = [
    {"name": "base_url", "value": "http://localhost:8000/api/v1"},
    {"name": "api_origin", "value": "http://localhost:8000"},
    {"name": "admin_email", "value": ""},
    {"name": "admin_password", "secret": True},
    {"name": "other_access_token", "secret": True},
    {"name": "single_size_bytes", "value": str(len(sample_pdf()))},
    {"name": "multipart_size_bytes", "value": str(9 * 1024**2)},
    {"name": "single_file_path", "value": "../tmp/files-samples/sample.pdf"},
    {"name": "part_1_file_path", "value": "../tmp/files-samples/part-1.bin"},
    {"name": "part_2_file_path", "value": "../tmp/files-samples/part-2.bin"},
    {"name": "expired_upload_session_id", "value": ""},
]
descriptions = {
    "base_url": "API prefix including /api/v1; no trailing slash.",
    "api_origin": "API origin without /api/v1; used by login/refresh/logout and health.",
    "admin_email": "Active administrator email; full workflow needs health/purge permissions.",
    "admin_password": "Set locally in Bruno secret storage; not stored in this file.",
    "other_access_token": "Different active user's JWT without view_all/manage; two ownership-denial examples only.",
    "single_size_bytes": "Exact byte length of the single PDF; generated default is 608.",
    "multipart_size_bytes": "Exact byte length of the full multipart PDF; generated default is 9 MiB.",
    "single_file_path": "Binary PDF path relative to collection root, or choose the generated absolute path.",
    "part_1_file_path": "First exact part slice (8 MiB for default server settings).",
    "part_2_file_path": "Final exact part slice (1 MiB for default sample).",
    "expired_upload_session_id": "Manual-only UUID of a single session after session_expires_at, not an ordinary missing upload.",
}
for variable in variables:
    variable["description"] = descriptions[variable["name"]]
write_yaml(
    ROOT / "environments/files local.yml",
    {"name": "files local", "variables": variables},
)
postman = {
    "info": {
        "name": "VMIS Files",
        "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        "description": guide,
    },
    "item": [{"name": f, "item": items} for f, items in post_folders.items()],
    "variable": [],
}
for v in variables:
    if v.get("secret"):
        continue
    postman["variable"].append({"key": v["name"], "value": v.get("value", "")})
env = {
    "name": "VMIS Files - local",
    "values": [
        {
            "key": v["name"],
            "value": v.get("value", ""),
            "type": "secret" if v.get("secret") else "default",
            "enabled": True,
        }
        for v in variables
    ],
    "_postman_variable_scope": "environment",
}
for filename, data in [
    ("VMIS_Files.postman_collection.json", postman),
    ("VMIS_Files.postman_environment.json", env),
]:
    if not args.bruno_only:
        target = Path("postman", filename)
        if target.exists():
            existing = json.loads(target.read_text(encoding="utf-8"))
            if filename.endswith("collection.json"):
                data["item"].extend(
                    f
                    for f in existing.get("item", [])
                    if f.get("name") in {"Onboarding", "Emails"}
                )
                keys = {v["key"] for v in data["variable"]}
                data["variable"].extend(
                    v for v in existing.get("variable", []) if v["key"] not in keys
                )
            else:
                keys = {v["key"] for v in data["values"]}
                data["values"].extend(
                    v for v in existing.get("values", []) if v["key"] not in keys
                )
        Path("postman", filename).write_text(
            json.dumps(data, indent=2) + "\n", encoding="utf-8"
        )
print(
    "Generated Bruno Files requests:"
    if args.bruno_only
    else "Generated Bruno and Postman Files requests:",
    len(entries),
)
