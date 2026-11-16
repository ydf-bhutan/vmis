"""Organization deletion against an explicitly configured disposable database."""

from sqlalchemy import select

from app.main import app
from app.modules.onboarding.models import AuditLog
from app.modules.onboarding.services.common import WorkflowActor, get_actor
from app.modules.organizations.models import (
    Organization,
    OrganizationMembership,
    OrganizationType,
)
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


async def synthetic_organization(files_api):
    client, db, _, _, _, _, admin_id, _ = files_api
    app.dependency_overrides[get_actor] = lambda: WorkflowActor(
        admin_id, frozenset({"organizations.delete"}), frozenset(), True
    )
    kind = OrganizationType(code="DELETE_TEST", name="Delete test type")
    db.add(kind)
    await db.flush()
    organization = Organization(
        name="Synthetic deletion test",
        organization_type_id=kind.id,
        registration_status="NOT_REGISTERED",
    )
    db.add(organization)
    await db.flush()
    return client, db, organization.id


async def test_delete_unused_organization_retains_audit_history(files_api):
    client, db, organization_id = await synthetic_organization(files_api)
    await db.commit()
    response = await client.delete(f"/api/v1/admin/organizations/{organization_id}")
    assert response.status_code == 200, response.text
    assert response.json()["data"] is None
    assert await db.get(Organization, organization_id) is None
    audit = await db.scalar(
        select(AuditLog).where(
            AuditLog.entity_type == "organization",
            AuditLog.entity_id == organization_id,
            AuditLog.action == "DELETED",
        )
    )
    assert audit is not None


async def test_referenced_organization_cannot_be_deleted(files_api):
    client, db, organization_id = await synthetic_organization(files_api)
    membership = OrganizationMembership(
        user_id=files_api[7],
        organization_id=organization_id,
        status="LEFT",
        is_primary=False,
    )
    db.add(membership)
    await db.flush()
    membership_id = membership.id
    await db.commit()
    response = await client.delete(f"/api/v1/admin/organizations/{organization_id}")
    assert response.status_code == 409, response.text
    assert "related records" in response.json()["detail"]
    assert await db.get(Organization, organization_id) is not None
    assert await db.get(OrganizationMembership, membership_id) is not None
