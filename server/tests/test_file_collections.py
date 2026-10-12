import asyncio
import json
import os
import re
import subprocess
import uuid
from datetime import timedelta
from pathlib import Path

import httpx
import pytest
import test_files_integration as file_tests
import yaml
from fake_object_storage import Stored

from app.core.config import get_settings
from app.main import app
from app.modules.files.models import FileUploadSession
from app.modules.files.services.validation import utcnow
from scripts.prepare_file_upload_samples import sample_pdf

api = file_tests.api
files_api = file_tests.files_api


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


@pytest.mark.asyncio
@pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL") or not os.environ.get("BRUNO_NODE_MODULES"),
    reason="Requires disposable PostgreSQL and installed Bruno converter/Chai packages",
)
async def test_native_bruno_requests_and_actual_scripts_against_api(
    files_api, tmp_path
):
    ctx = files_api
    process = await asyncio.to_thread(
        subprocess.Popen,
        ["node", "scripts/validate_files_bruno.cjs"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    async def js(message):
        process.stdin.write((json.dumps(message) + "\n").encode())
        process.stdin.flush()
        reply = json.loads(
            await asyncio.wait_for(asyncio.to_thread(process.stdout.readline), 30)
        )
        assert "error" not in reply, reply.get("error")
        return reply

    try:
        assert (await js({"mode": "validate"})) == {"requests": 47, "postman": 47}
        small = sample_pdf()
        padding = 9 * 1024**2 - len(small)
        for _ in range(5):
            large = sample_pdf(padding)
            padding += 9 * 1024**2 - len(large)
            if len(large) == 9 * 1024**2:
                break
        for name, data in [
            ("sample.pdf", small),
            ("part-1.bin", large[: 8 * 1024**2]),
            ("part-2.bin", large[8 * 1024**2 :]),
        ]:
            (tmp_path / name).write_bytes(data)
        environment = {
            "base_url": "http://testserver/api/v1",
            "api_origin": "http://testserver",
            "admin_email": "location-admin@example.com",
            "admin_password": "location-test-password-123",
            "single_size_bytes": str(len(small)),
            "multipart_size_bytes": str(len(large)),
            "single_file_path": str(tmp_path / "sample.pdf"),
            "part_1_file_path": str(tmp_path / "part-1.bin"),
            "part_2_file_path": str(tmp_path / "part-2.bin"),
            "other_access_token": ctx[5]["Authorization"].removeprefix("Bearer "),
        }
        app.dependency_overrides[get_settings] = lambda: ctx[3].settings.model_copy(
            update={"refresh_cookie_secure": False}
        )
        variables = {}
        count = assertions = 0

        def interpolate(value):
            return re.sub(
                r"\{\{([^}]+)\}\}",
                lambda m: str(
                    variables.get(m[1], environment.get(m[1], "{{" + m[1] + "}}"))
                ),
                value,
            )

        def storage_request(request):
            assert "authorization" not in request.headers
            parts = request.url.path.lstrip("/").split("/", 1)
            bucket, key = parts
            if request.method == "PUT":
                if "uploadId" in request.url.params:
                    ctx[2].parts[request.url.params["uploadId"]][
                        int(request.url.params["partNumber"])
                    ] = request.content
                else:
                    metadata = {
                        h.removeprefix("x-amz-meta-"): v
                        for h, v in request.headers.items()
                        if h.startswith("x-amz-meta-")
                    }
                    ctx[2].put(
                        bucket,
                        key,
                        request.content,
                        request.headers["content-type"],
                        metadata,
                    )
                return httpx.Response(
                    200, headers={"etag": Stored(request.content, "", {}).etag}
                )
            stored = ctx[2].objects[(bucket, key)]
            return httpx.Response(
                200,
                content=stored.body,
                headers={
                    "Content-Type": "application/octet-stream",
                    "Content-Disposition": "attachment",
                },
            )

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(storage_request)
        ) as direct:
            root = Path("vmis-api-docs/files")
            folders = sorted(
                (p for p in root.iterdir() if p.is_dir()),
                key=lambda p: yaml.safe_load((p / "folder.yml").read_text())["info"][
                    "seq"
                ],
            )
            for folder in folders:
                requests = sorted(
                    (p for p in folder.glob("*.yml") if p.name != "folder.yml"),
                    key=lambda p: yaml.safe_load(p.read_text())["info"]["seq"],
                )
                for path in requests:
                    item = yaml.safe_load(path.read_text(encoding="utf-8"))
                    name = item["info"]["name"]
                    if name == "Expired session cannot complete":
                        # Establish an ACTUALLY expired independent session after cleanup/logout.
                        login = await ctx[0].post(
                            "/api/v1/auth/login",
                            json={
                                "email": environment["admin_email"],
                                "password": environment["admin_password"],
                            },
                            headers={"Origin": environment["api_origin"]},
                        )
                        variables["access_token"] = login.json()["data"]["access_token"]
                        pending = await ctx[0].post(
                            "/api/v1/files/uploads",
                            json={
                                "filename": "expired.pdf",
                                "content_type": "application/pdf",
                                "size_bytes": len(small),
                                "purpose": "GENERAL_PRIVATE_DOCUMENT",
                            },
                            headers={
                                "Authorization": "Bearer " + variables["access_token"]
                            },
                        )
                        sid = pending.json()["data"]["upload_session_id"]
                        session = await ctx[1].get(FileUploadSession, uuid.UUID(sid))
                        session.created_at = utcnow() - timedelta(hours=3)
                        session.expires_at = utcnow() - timedelta(hours=2)
                        await ctx[1].commit()
                        environment["expired_upload_session_id"] = sid
                    http = item["http"]
                    scripts = item["runtime"]["scripts"]
                    result = await js(
                        {
                            "scripts": [
                                s["code"]
                                for s in scripts
                                if s["type"] == "before-request"
                            ],
                            "variables": variables,
                            "environment": environment,
                            "body": http.get("body", {}).get("data")
                            if http.get("body", {}).get("type") == "json"
                            else None,
                            "headers": {
                                h["name"]: interpolate(h["value"])
                                for h in http.get("headers", [])
                            },
                        }
                    )
                    variables = result["variables"]
                    headers = result["headers"]
                    if "auth" in http:
                        headers["Authorization"] = "Bearer " + interpolate(
                            http["auth"]["token"]
                        )
                    url = interpolate(http["url"])
                    body = result.get("body")
                    if isinstance(body, dict):
                        body = json.dumps(body)
                    if isinstance(body, str):
                        body = interpolate(body)
                    if http.get("body", {}).get("type") == "file":
                        body = Path(
                            interpolate(http["body"]["data"][0]["filePath"])
                        ).read_bytes()
                    response = await (
                        direct if url.startswith("https://storage.test/") else ctx[0]
                    ).request(http["method"], url, headers=headers, content=body)
                    payload = (
                        response.json()
                        if "application/json"
                        in response.headers.get("content-type", "")
                        else None
                    )
                    reply = await js(
                        {
                            "scripts": [
                                s["code"]
                                for s in scripts
                                if s["type"] != "before-request"
                            ],
                            "variables": variables,
                            "environment": environment,
                            "status": response.status_code,
                            "response": payload,
                            "response_headers": dict(response.headers),
                        }
                    )
                    variables = reply["variables"]
                    assertions += reply["assertions"]
                    count += 1
        assert count == 47 and assertions >= 85
        print(
            f"Native Bruno/Postman conversion accepted 47 requests; replayed {count} Bruno requests and {assertions} JavaScript assertions against PostgreSQL/API and a storage fake."
        )
    finally:
        process.stdin.close()
        await asyncio.wait_for(asyncio.to_thread(process.wait), 30)
