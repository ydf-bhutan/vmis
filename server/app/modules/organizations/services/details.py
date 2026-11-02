"""Registration declarations and private certificate evidence."""

import uuid

from fastapi import HTTPException
from pydantic import ValidationError

from app.modules.files.services import FileService
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.organizations.models import (
    Organization,
    OrganizationRegistrationRequest,
)
from app.modules.organizations.schemas.details import (
    DETAIL_FIELDS,
    OrganizationDetailsInput,
)


def validate_details(
    row: Organization | OrganizationRegistrationRequest, *, require_status: bool = False
) -> None:
    if require_status and row.registration_status is None:
        raise HTTPException(
            422,
            [
                {
                    "loc": ["body", "registration_status"],
                    "msg": "Select the Organization / Institution registration status.",
                    "type": "value_error",
                }
            ],
        )
    try:
        OrganizationDetailsInput.model_validate(
            {
                name: getattr(row, name)
                for name in (*DETAIL_FIELDS, "registration_number")
            }
        )
    except ValidationError as error:
        raise HTTPException(
            422,
            [
                {
                    "loc": ["body", *issue["loc"]],
                    "msg": issue["msg"],
                    "type": issue["type"],
                }
                for issue in error.errors(
                    include_input=False, include_context=False, include_url=False
                )
            ],
        ) from error


async def attach_certificate(
    files: FileService, actor: WorkflowActor, identifier: uuid.UUID | None
) -> None:
    if identifier is not None:
        file = await files.promote_file(
            actor,
            identifier,
            allowed_purposes={"ORGANIZATION_REGISTRATION_CERTIFICATE"},
        )
        if (
            file.detected_mime_type != "application/pdf"
            or not file.size_bytes
            or file.size_bytes > 10 * 1024**2
        ):
            raise HTTPException(
                422,
                [
                    {
                        "loc": ["body", "registration_certificate_file_id"],
                        "msg": "Choose a verified PDF registration certificate up to 10 MB.",
                        "type": "value_error",
                    }
                ],
            )
