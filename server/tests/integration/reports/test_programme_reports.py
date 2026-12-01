from tests.support import onboarding as fixture_support

pytestmark = fixture_support.pytestmark

from tests.support.onboarding import (
    approve_coordinator,
    call,
    organization,
    ready_document,
)


async def test_programme_evidence_uses_live_reporting_scope_without_saved_report(
    workflow,
):
    w = workflow
    school = await organization(w)
    other_school = await organization(w, name="Other School")
    await approve_coordinator(w, school["id"])
    await approve_coordinator(w, as_user="other_applicant", area=True)
    endpoint = "/programme-reports/evidence?date_from=2026-01-01&date_to=2026-01-31"
    path = f"{endpoint}&organization_id={school['id']}"

    for actor in ("admin", "applicant", "other_applicant"):
        analytics = await call(
            w,
            "GET",
            f"/programme-reports/analytics?date_from=2026-01-01&date_to=2026-01-31&organization_id={school['id']}&page=1",
            as_user=actor,
        )
        assert analytics["total_events"] == analytics["completed_events"] == 0
        assert [row["month"] for row in analytics["trend"]] == ["2026-01-01"]
        evidence = await call(w, "GET", path, as_user=actor)
        assert evidence["organization"] == school["name"]
        assert evidence["activities"] == []
        assert evidence["missing_reports"] == 0

    await call(
        w,
        "GET",
        f"{endpoint}&organization_id={other_school['id']}",
        as_user="applicant",
        expected=404,
    )
    await call(
        w,
        "GET",
        f"/programme-reports/analytics?date_from=2026-01-01&date_to=2026-01-31&organization_id={other_school['id']}",
        as_user="applicant",
        expected=404,
    )


async def test_programme_report_routes_and_private_pdf_access(workflow, monkeypatch):
    w = workflow
    school = await organization(w)
    await approve_coordinator(w, school["id"])
    await approve_coordinator(w, as_user="other_applicant", area=True)
    base = "/programme-reports"

    async def submit(kind, author, scope_id, sources=()):
        return await call(
            w,
            "POST",
            base,
            {
                "kind": kind,
                "scope_id": scope_id,
                "title": "Programme evidence",
                "date_from": "2026-01-01",
                "date_to": "2026-01-31",
                "file_id": await ready_document(w, author, "PROGRAMME_REPORT_PDF"),
                "source_ids": list(sources),
            },
            as_user=author,
            expected=201,
        )

    options = await call(w, "GET", f"{base}/options", as_user="applicant")
    assert options["organizations"][0]["id"] == school["id"]
    assert not options["dzongkhags"]
    first = await submit("YVIA_PROGRESS", "applicant", school["id"])
    second = await submit("UPSHIFT_CHECK_IN", "applicant", school["id"])
    assert first["status"] == "WITH_DZONGKHAG"
    assert not await call(w, "GET", f"{base}?view=admin")
    await call(w, "GET", f"{base}?view=admin", as_user="applicant", expected=403)
    await call(w, "GET", f"{base}/{first['id']}/download?view=admin", expected=404)
    await call(
        w, "GET", f"{base}/{first['id']}/download?view=admin&preview=true", expected=404
    )
    await call(
        w,
        "GET",
        f"{base}/{first['id']}/download?view=district",
        as_user="other_applicant",
    )
    await call(
        w, "GET", f"{base}/{first['id']}/download?view=mine", as_user="applicant"
    )
    signed = w["storage"].generate_presigned_get_url
    dispositions = []

    async def record_disposition(bucket, key, disposition, ttl, **kwargs):
        dispositions.append(disposition)
        return await signed(bucket, key, disposition, ttl, **kwargs)

    monkeypatch.setattr(w["storage"], "generate_presigned_get_url", record_disposition)
    await call(
        w,
        "GET",
        f"{base}/{first['id']}/download?view=mine&preview=true",
        as_user="applicant",
    )
    assert dispositions[0].startswith("inline;")
    await call(
        w, "POST", f"{base}/{first['id']}/forward", as_user="applicant", expected=403
    )
    response = await w["client"].post(
        f"/api/v1{base}/{first['id']}/forward", headers=w["headers"]["other_applicant"]
    )
    assert response.status_code == 204, response.text

    summary = await submit(
        "DISTRICT_SUMMARY", "other_applicant", w["area"], [second["id"]]
    )
    inbox = await call(w, "GET", f"{base}?view=admin")
    assert {row["id"] for row in inbox} == {first["id"], second["id"], summary["id"]}
    filtered = await call(
        w, "GET", f"{base}?view=admin&kind=YVIA_PROGRESS&search=programme"
    )
    assert [row["id"] for row in filtered] == [first["id"]]
    assert not await call(w, "GET", f"{base}?view=admin&search=%25")
    assert (
        next(row for row in inbox if row["id"] == second["id"])["forwarded_in_id"]
        == summary["id"]
    )

    routing = await call(w, "GET", f"{base}/routing")
    updated = await call(
        w,
        "PUT",
        f"{base}/routing",
        {"version": routing["version"], "mode": "DIRECT_TO_ADMIN"},
    )
    assert updated["mode"] == "DIRECT_TO_ADMIN"
    direct = await submit("UPSHIFT_PROGRESS", "applicant", school["id"])
    awp = await submit("ANNUAL_WORK_PLAN", "other_applicant", w["area"])
    assert direct["status"] == awp["status"] == "WITH_ADMIN"
    district = await call(w, "GET", f"{base}?view=district", as_user="other_applicant")
    assert {row["id"] for row in district} == {first["id"], second["id"]}
