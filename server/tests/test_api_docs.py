from pathlib import Path

DOCS_ROOT = Path(__file__).parents[1] / "vmis-api-docs"


def test_api_collection_uses_login_access_token_for_bearer_auth() -> None:
    request_files = list(DOCS_ROOT.glob("Admin*/*.yml"))

    assert request_files
    for request_file in request_files:
        content = request_file.read_text()
        if "type: http" not in content:
            continue
        assert 'token: "{{access_token}}"' in content, request_file
        assert "admin_token" not in content, request_file


def test_local_environment_declares_access_token() -> None:
    environment = (DOCS_ROOT / "environments" / "local dev.yml").read_text()

    assert "name: access_token" in environment
    assert "admin_token" not in environment


def test_collection_captures_resource_ids_instead_of_using_stale_ids() -> None:
    audit_list = (DOCS_ROOT / "Admin - Audit Logs" / "Get Audit Logs.yml").read_text()
    focus_list = (
        DOCS_ROOT / "Admin - Focus Area" / "Get Focus Areas.yml"
    ).read_text()
    pillar_list = (
        DOCS_ROOT / "Admin - GNH Pillars" / "Get GNH Pillars.yml"
    ).read_text()
    environment = (DOCS_ROOT / "environments" / "local dev.yml").read_text()

    assert 'bru.setVar("audit_log_id", auditLogId)' in audit_list
    assert 'bru.setVar("focus_area_id", focusAreaId)' in focus_list
    assert 'bru.setVar("gnh_pillar_id", pillarId)' in pillar_list
    assert "679fcc6c-6c9e-452f-a368-608238024908" not in environment
    assert "0cbaf65a-fda5-4168-8103-ba1338fb5dd0" not in environment
    assert "d7130954-0d19-4e2b-b0f9-888d210b7812" not in environment
