"""Private files: own-file rights never reach another person's file."""

import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.modules.files.policies.access import FileActor, require_file_access

ME = uuid.uuid4()


def outcome(operation, owned, *permissions):
    file = SimpleNamespace(uploaded_by_user_id=ME if owned else uuid.uuid4())
    try:
        require_file_access(
            FileActor(ME, frozenset(permissions)), file, operation=operation
        )
    except HTTPException as error:
        return error.status_code
    return 200


@pytest.mark.parametrize(
    "operation, permission",
    [
        ("view", "files.view_own"),
        ("upload", "files.upload"),
        ("delete", "files.delete_own"),
    ],
)
def test_own_file_rights_cover_only_own_files(operation, permission):
    assert outcome(operation, True, permission) == 200
    assert outcome(operation, True) == 403
    # 404 avoids revealing that another person's file exists.
    assert outcome(operation, False, permission) == 404


def test_administrative_rights_are_not_interchangeable():
    assert outcome("view", False, "files.view_all") == 200
    assert outcome("delete", False, "files.view_all") == 404
    assert outcome("manage", False, "files.view_all") == 403
    assert outcome("delete", False, "files.manage") == 200
