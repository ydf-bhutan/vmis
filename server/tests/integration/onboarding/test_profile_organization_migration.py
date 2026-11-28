"""Remove only redundant profile-organization filters, preserving draft work."""

import importlib.util
import json
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from tests.support import onboarding as flows

pytestmark = flows.pytestmark


async def test_migration_cleans_drafts_preserving_personal_address_and_affiliation(
    workflow,
):
    w = workflow
    path = (
        Path(__file__).resolve().parents[3]
        / "alembic/versions/20261031_0057_profile_organization_without_geography.py"
    )
    spec = importlib.util.spec_from_file_location(
        "profile_organization_migration", path
    )
    assert spec and spec.loader
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    def exercise(db):
        connection = db.connection()
        data = {
            "personal": {
                "country": "personal-country",
                "locationId": "personal-location",
            },
            "organization": {
                "country": "filter-country",
                "countryCode": "BT",
                "dzongkhag": "district",
                "gewog": "gewog",
                "chiwog": "chiwog",
                "organizationId": "selected-organization",
                "organizationName": "Draft name",
            },
        }
        params = {"owner": w["users"]["applicant"], "data": json.dumps(data)}
        with Operations.context(MigrationContext.configure(connection)):
            migration.downgrade()
            connection.execute(
                text(
                    "INSERT INTO profile_setup_drafts (id,user_id,version,step,data) VALUES (gen_random_uuid(),:owner,4,'organization',CAST(:data AS jsonb))"
                ),
                params,
            )
            migration.upgrade()
            version, stored = connection.execute(
                text(
                    "SELECT version,data FROM profile_setup_drafts WHERE user_id=:owner"
                ),
                params,
            ).one()
            assert version == 5
            assert stored["personal"] == data["personal"]
            assert stored["organization"] == {
                "organizationId": "selected-organization",
                "organizationName": "Draft name",
            }
            # The database itself forbids restoring the removed geography keys.
            with pytest.raises(IntegrityError), connection.begin_nested():
                connection.execute(
                    text(
                        "UPDATE profile_setup_drafts SET data=CAST(:data AS jsonb) WHERE user_id=:owner"
                    ),
                    params,
                )
            assert (
                connection.scalar(
                    text(
                        "SELECT count(*) FROM profile_setup_drafts WHERE user_id=:owner"
                    ),
                    params,
                )
                == 1
            )
            with pytest.raises(IntegrityError), connection.begin_nested():
                connection.execute(
                    text(
                        'UPDATE profile_setup_drafts SET data=jsonb_set(data, \'{organization}\', \'{"mode":"existing","requestLocation":{}}\'::jsonb) WHERE user_id=:owner'
                    ),
                    params,
                )

    await w["db"].run_sync(exercise)
