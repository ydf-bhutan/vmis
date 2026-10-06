"""Regenerate the committed Postman v2.1 collection and empty-secret environment."""

import json
from pathlib import Path

DESTINATION = Path("postman")
DESTINATION.mkdir(exist_ok=True)
PREFIX = "/api/v1/admin/locations"
PUBLIC = "/api/v1/locations"


def request(
    name,
    method,
    path,
    *,
    body=None,
    expected=200,
    save=None,
    script=None,
    public=False,
    token=None,
):
    checks = [
        f'pm.test("Expected HTTP {expected}", () => pm.response.to.have.status({expected}));'
    ]
    if expected < 400:
        checks.append(
            'pm.test("VMIS response envelope", () => { const body = pm.response.json(); pm.expect(body.success).to.eql(true); pm.expect(body).to.have.property("data"); });'
        )
    if save:
        checks.append(
            f'if (pm.response.code === {expected}) pm.collectionVariables.set("{save}", pm.response.json().data.id);'
        )
    if script:
        checks.append(script)
    req = {"method": method, "header": [], "url": "{{base_url}}" + path}
    if public:
        req["auth"] = {"type": "noauth"}
    if token:
        req["auth"] = {
            "type": "bearer",
            "bearer": [
                {"key": "token", "value": "{{" + token + "}}", "type": "string"}
            ],
        }
    if body is not None:
        req["header"] = [{"key": "Content-Type", "value": "application/json"}]
        req["body"] = {
            "mode": "raw",
            "raw": json.dumps(body, indent=2),
            "options": {"raw": {"language": "json"}},
        }
    if path in {"/api/v1/auth/login", "/api/v1/auth/refresh"}:
        req["header"].append({"key": "Origin", "value": "{{base_url}}"})
    return {
        "name": name,
        "request": req,
        "event": [
            {"listen": "test", "script": {"type": "text/javascript", "exec": checks}}
        ],
    }


def group(name, requests):
    return {"name": name, "item": requests}


def main():
    countries = PREFIX + "/countries"
    types = PREFIX + "/types"
    rules = PREFIX + "/parent-rules"
    country = "{{country_id}}"
    root = "{{root_location_id}}"
    child = "{{child_location_id}}"
    root_type = "{{location_type_id}}"
    child_type = "{{child_type_id}}"
    root_body = {
        "country_id": country,
        "location_type_id": root_type,
        "name": "VMIS TEST ROOT",
    }
    child_body = {
        "country_id": country,
        "location_type_id": child_type,
        "parent_id": root,
        "name": "VMIS TEST CHILD",
    }
    items = [
        group(
            "Auth",
            [
                request(
                    "Admin Login",
                    "POST",
                    "/api/v1/auth/login",
                    body={"email": "{{admin_email}}", "password": "{{admin_password}}"},
                    public=True,
                    script='if (pm.response.code === 200) pm.collectionVariables.set("access_token", pm.response.json().data.access_token);',
                ),
                request("Me", "GET", "/api/v1/auth/me"),
                request(
                    "Refresh using cookie jar",
                    "POST",
                    "/api/v1/auth/refresh",
                    public=True,
                    script='if (pm.response.code === 200) pm.collectionVariables.set("access_token", pm.response.json().data.access_token);',
                ),
            ],
        ),
        group(
            "Public Locations",
            [
                request(
                    "List Countries and discover Bhutan",
                    "GET",
                    PUBLIC + "/countries?search=Bhutan",
                    public=True,
                    script='const bt = pm.response.json().data.find(c => c.iso2 === "BT"); if (bt) pm.collectionVariables.set("bt_country_id", bt.id);',
                ),
                request(
                    "Get Country",
                    "GET",
                    PUBLIC + "/countries/{{bt_country_id}}",
                    public=True,
                ),
                request(
                    "Country Types",
                    "GET",
                    PUBLIC + "/countries/{{bt_country_id}}/types",
                    public=True,
                ),
                request(
                    "Country Hierarchy",
                    "GET",
                    PUBLIC + "/countries/{{bt_country_id}}/hierarchy",
                    public=True,
                ),
                request(
                    "Root Locations and discover Thimphu",
                    "GET",
                    PUBLIC + "/roots?country_id={{bt_country_id}}&page_size=100",
                    public=True,
                    script='const rows = pm.response.json().data; pm.test("20 Dzongkhags", () => pm.expect(rows.length).to.eql(20)); const root = rows.find(r => r.name === "Thimphu"); if (root) pm.collectionVariables.set("bt_root_id", root.id);',
                ),
                request(
                    "Thimphu Children (may be empty)",
                    "GET",
                    PUBLIC + "/{{bt_root_id}}/children",
                    public=True,
                ),
                request(
                    "Thimphu Location Path",
                    "GET",
                    PUBLIC + "/{{bt_root_id}}/path",
                    public=True,
                ),
                request(
                    "Search Locations",
                    "GET",
                    PUBLIC + "/search?q=thim&country_id={{bt_country_id}}&limit=20",
                    public=True,
                ),
            ],
        ),
        group(
            "Admin Countries",
            [
                request("List", "GET", countries + "?page_size=20"),
                request(
                    "Create QA-only Country",
                    "POST",
                    countries,
                    body={
                        "iso2": "ZZ",
                        "iso3": "ZZZ",
                        "name": "VMIS TEST COUNTRY",
                        "structured_locations_enabled": True,
                    },
                    expected=201,
                    save="country_id",
                ),
                request("Get", "GET", countries + "/" + country),
                request(
                    "Update",
                    "PATCH",
                    countries + "/" + country,
                    body={"official_name": "VMIS TEST COUNTRY - QA ONLY"},
                ),
                request(
                    "Deactivate before creating nodes",
                    "POST",
                    countries + "/" + country + "/deactivate",
                ),
                request("Activate", "POST", countries + "/" + country + "/activate"),
            ],
        ),
        group(
            "Admin Location Types",
            [
                request("List", "GET", types + "?country_id=" + country),
                request(
                    "Create Root Type",
                    "POST",
                    types,
                    body={
                        "country_id": country,
                        "code": "REGION",
                        "name": "Test Region",
                        "category": "ADMINISTRATIVE",
                        "level_order": 10,
                    },
                    expected=201,
                    save="location_type_id",
                ),
                request(
                    "Create Child Type",
                    "POST",
                    types,
                    body={
                        "country_id": country,
                        "code": "LOCALITY",
                        "name": "Test Locality",
                        "category": "LOCALITY",
                        "level_order": 20,
                    },
                    expected=201,
                    save="child_type_id",
                ),
                request("Get Root Type", "GET", types + "/" + root_type),
                request(
                    "Update",
                    "PATCH",
                    types + "/" + root_type,
                    body={"name": "VMIS TEST REGION"},
                ),
                request(
                    "Deactivate before creating nodes",
                    "POST",
                    types + "/" + root_type + "/deactivate",
                ),
                request("Activate", "POST", types + "/" + root_type + "/activate"),
            ],
        ),
        group(
            "Admin Parent Rules",
            [
                request("List", "GET", rules + "?country_id=" + country),
                request(
                    "Create",
                    "POST",
                    rules,
                    body={"parent_type_id": root_type, "child_type_id": child_type},
                    expected=201,
                ),
                request(
                    "Remove unused rule",
                    "DELETE",
                    rules + "/" + root_type + "/" + child_type,
                ),
                request(
                    "Restore before creating nodes",
                    "POST",
                    rules,
                    body={"parent_type_id": root_type, "child_type_id": child_type},
                    expected=201,
                ),
            ],
        ),
        group(
            "Admin Locations",
            [
                request("List", "GET", PREFIX + "?country_id=" + country),
                request(
                    "Create Root",
                    "POST",
                    PREFIX,
                    body=root_body,
                    expected=201,
                    save="root_location_id",
                ),
                request(
                    "Create Child",
                    "POST",
                    PREFIX,
                    body=child_body,
                    expected=201,
                    save="child_location_id",
                ),
                request("Get", "GET", PREFIX + "/" + child),
                request(
                    "Update",
                    "PATCH",
                    PREFIX + "/" + child,
                    body={"local_name": "VMIS TEST LOCAL NAME"},
                ),
                request(
                    "Move to same valid parent",
                    "POST",
                    PREFIX + "/" + child + "/move",
                    body={"parent_id": root},
                ),
                request(
                    "Children",
                    "GET",
                    PREFIX + "/" + root + "/children?include_inactive=true",
                ),
                request(
                    "Tree",
                    "GET",
                    PREFIX + "/tree?country_id=" + country + "&max_depth=2",
                ),
                request(
                    "Descendants",
                    "GET",
                    PREFIX + "/" + root + "/descendants?max_depth=2",
                ),
                request(
                    "Deactivate leaf", "POST", PREFIX + "/" + child + "/deactivate"
                ),
                request("Activate leaf", "POST", PREFIX + "/" + child + "/activate"),
            ],
        ),
        group(
            "Validation and authorization",
            [
                request(
                    "Anonymous mutation rejected",
                    "POST",
                    PREFIX,
                    body=child_body,
                    expected=401,
                    public=True,
                ),
                request(
                    "User without permission rejected",
                    "POST",
                    PREFIX,
                    body=child_body,
                    expected=403,
                    token="unprivileged_access_token",
                ),
                request(
                    "Invalid coordinates rejected",
                    "POST",
                    PREFIX,
                    body=child_body | {"latitude": 91},
                    expected=422,
                ),
                request(
                    "Duplicate sibling rejected",
                    "POST",
                    PREFIX,
                    body=child_body | {"name": " vmis test child "},
                    expected=409,
                ),
                request(
                    "Cross-country parent rejected",
                    "POST",
                    PREFIX,
                    body=child_body | {"parent_id": "{{bt_root_id}}"},
                    expected=409,
                ),
                request(
                    "Invalid hierarchy rejected",
                    "POST",
                    PREFIX,
                    body=root_body | {"parent_id": root, "name": "VMIS TEST INVALID"},
                    expected=409,
                ),
                request(
                    "Cycle rejected",
                    "POST",
                    PREFIX + "/" + root + "/move",
                    body={"parent_id": child},
                    expected=409,
                ),
                request(
                    "Parent deactivation blocked",
                    "POST",
                    PREFIX + "/" + root + "/deactivate",
                    expected=409,
                ),
                request(
                    "Used rule removal blocked",
                    "DELETE",
                    rules + "/" + root_type + "/" + child_type,
                    expected=409,
                ),
                request(
                    "Excessive tree depth rejected",
                    "GET",
                    PREFIX + "/tree?country_id=" + country + "&max_depth=11",
                    expected=422,
                ),
            ],
        ),
        group(
            "Deactivate QA records",
            [
                request(
                    "Cascade deactivate QA root",
                    "POST",
                    PREFIX + "/" + root + "/deactivate?cascade=true",
                ),
                request(
                    "Deactivate QA country",
                    "POST",
                    countries + "/" + country + "/deactivate",
                ),
            ],
        ),
    ]
    variable_names = [
        "base_url",
        "admin_email",
        "admin_password",
        "access_token",
        "unprivileged_access_token",
        "country_id",
        "location_type_id",
        "child_type_id",
        "root_location_id",
        "child_location_id",
        "bt_country_id",
        "bt_root_id",
    ]
    collection = {
        "info": {
            "name": "VMIS Locations",
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
            "description": "Run on a disposable QA database. Seed Bhutan first. Configure base_url, admin_email/admin_password and a nonprivileged user's bearer token. Login keeps refresh tokens in Postman's cookie jar. ZZ/ZZZ records are QA placeholders and are never seeded as real geography. See server/docs/locations.md.",
        },
        "auth": {
            "type": "bearer",
            "bearer": [{"key": "token", "value": "{{access_token}}", "type": "string"}],
        },
        "variable": [
            {"key": key, "value": "http://localhost:8000" if key == "base_url" else ""}
            for key in variable_names
        ],
        "item": items,
    }
    environment = {
        "name": "VMIS Locations - local QA",
        "values": [
            {
                "key": key,
                "value": "http://localhost:8000" if key == "base_url" else "",
                "enabled": True,
                "type": "secret"
                if key in {"admin_password", "unprivileged_access_token"}
                else "default",
            }
            for key in [
                "base_url",
                "admin_email",
                "admin_password",
                "unprivileged_access_token",
            ]
        ],
        "_postman_variable_scope": "environment",
    }
    for name, content in [
        ("VMIS_Locations.postman_collection.json", collection),
        ("VMIS_Locations.postman_environment.json", environment),
    ]:
        DESTINATION.joinpath(name).write_text(
            json.dumps(content, indent=2) + "\n", encoding="utf-8"
        )
    print(
        "Postman collection generated:",
        sum(len(group["item"]) for group in items),
        "requests",
    )


if __name__ == "__main__":
    main()
