import json
from pathlib import Path

from scripts.build_onboarding_collections import write_yaml


def main():
    root = Path("vmis-api-docs/emails")
    guide = Path("docs/email.md").read_text(encoding="utf-8")
    write_yaml(
        root / "folder.yml",
        {"info": {"name": "Emails", "type": "folder", "seq": 6}, "docs": guide},
    )
    requests = []
    for seq, (name, method, path, permission, prerequisite) in enumerate(
        [
            (
                "List delivery jobs",
                "GET",
                "/admin/emails?status=PENDING&page=1&page_size=20",
                "emails.read",
                "Lists bounded metadata. Set status to SENT/FAILED/PROCESSING/CANCELLED to inspect those states.",
            ),
            (
                "Queue statistics",
                "GET",
                "/admin/emails/stats",
                "emails.read",
                "Inspect counts, oldest timestamps and email_enabled. This does not connect to SMTP.",
            ),
            (
                "Retry failed delivery",
                "POST",
                "/admin/emails/{{email_job_id}}/retry",
                "emails.manage",
                "Set email_job_id from a FAILED job. Resets attempts/backoff; the worker rechecks token validity and reviewer scope.",
            ),
            (
                "Cancel queued delivery",
                "POST",
                "/admin/emails/{{email_job_id}}/cancel",
                "emails.manage",
                "Set email_job_id from a PENDING or FAILED job. PROCESSING or SENT cannot be recalled and return 409.",
            ),
        ],
        1,
    ):
        url = "{{base_url}}" + path
        docs = f"# {name}\n\n`{method} /api/v1{path}`\n\n## Authorization and prerequisites\n\nRequires ACTIVE account, bearer `admin_token` and `{permission}`. Use the existing Onboarding Admin login. {prerequisite}\n\n## Request\n\nbase_url includes /api/v1. GET jobs accepts validated status and page/page_size (maximum 100). POST actions take no JSON body. email_job_id is a UUID, not a workflow event or challenge ID.\n\n## Response\n\nExpected HTTP 200 with VMIS success/data envelope; list also has meta. Job metadata: id, recipient_email, recipient_user_id, workflow_event_id, template_name, status, attempts, available_at, sent_at, last_error_code and timestamps. Stats: counts, oldest_pending_at, outbox_counts, oldest_undispatched_at, email_enabled. No message context/body/token or SMTP credentials are exposed.\n\n## Security and errors\n\n401 missing auth; 403 missing permission; 404 missing job; 409 invalid retry/cancel state; 422 invalid status/pagination/UUID. Responses are private/no-store. SENT means SMTP accepted the message; inbox placement is not guaranteed. See server/docs/email.md for Google app password configuration, worker deployment, quotas and delivery semantics.\n"
        before = (
            "for (const name of "
            + json.dumps(
                ["admin_token", "email_job_id"] if method == "POST" else ["admin_token"]
            )
            + ') { if (!(bru.getVar(name) ?? bru.getEnvVar(name))) throw new Error("Missing " + name); }\n'
        )
        tests = 'test("Expected success", () => { expect(res.getStatus()).to.equal(200); expect(res.getBody().success).to.equal(true); expect(res.getBody()).to.have.property("data"); });\n'
        write_yaml(
            root / (name.lower().replace(" ", "-") + ".yml"),
            {
                "info": {"name": name, "type": "http", "seq": seq},
                "http": {
                    "method": method,
                    "url": url,
                    "auth": {"type": "bearer", "token": "{{admin_token}}"},
                },
                "runtime": {
                    "scripts": [
                        {"type": "before-request", "code": before},
                        {"type": "tests", "code": tests},
                    ]
                },
                "settings": {
                    "encodeUrl": True,
                    "timeout": 30000,
                    "followRedirects": False,
                    "forwardAuthorizationHeader": False,
                },
                "docs": docs,
            },
        )
        js = (
            tests.replace("test(", "pm.test(")
            .replace("expect(", "pm.expect(")
            .replace("res.getStatus()", "pm.response.code")
            .replace("res.getBody()", "pm.response.json()")
        )
        requests.append(
            {
                "name": name,
                "request": {
                    "method": method,
                    "url": url,
                    "auth": {
                        "type": "bearer",
                        "bearer": [
                            {
                                "key": "token",
                                "value": "{{admin_token}}",
                                "type": "string",
                            }
                        ],
                    },
                    "description": docs,
                },
                "event": [
                    {
                        "listen": "test",
                        "script": {"type": "text/javascript", "exec": js.splitlines()},
                    }
                ],
            }
        )
    path = Path("postman/VMIS_Files.postman_collection.json")
    collection = json.loads(path.read_text())
    collection["item"] = [f for f in collection["item"] if f["name"] != "Emails"]
    collection["item"].append(
        {"name": "Emails", "description": guide, "item": requests}
    )
    path.write_text(json.dumps(collection, indent=2) + "\n", encoding="utf-8")
    print(
        "Added 4 Email administration requests to existing native Bruno and Postman collections"
    )


if __name__ == "__main__":
    main()
