import uuid
from dataclasses import dataclass

from fastapi import HTTPException

from app.modules.files.models import File


@dataclass(frozen=True)
class FileActor:
    user_id: uuid.UUID
    permissions: frozenset[str]

    def require(self, permission: str) -> None:
        if permission not in self.permissions:
            raise HTTPException(403, "Insufficient file permissions")


def require_file_access(
    actor: FileActor, file: File, *, operation: str = "view"
) -> None:
    owned = file.uploaded_by_user_id == actor.user_id
    if operation == "manage":
        actor.require("files.manage")
    elif operation == "upload":
        actor.require("files.upload")
        if not owned and "files.manage" not in actor.permissions:
            raise HTTPException(404, "File not found")
    elif operation == "delete":
        if owned:
            if (
                "files.delete_own" not in actor.permissions
                and "files.manage" not in actor.permissions
            ):
                raise HTTPException(403, "Insufficient file permissions")
        elif "files.manage" not in actor.permissions:
            raise HTTPException(404, "File not found")
    elif owned:
        if "files.view_own" not in actor.permissions and not actor.permissions & {
            "files.view_all",
            "files.manage",
        }:
            raise HTTPException(403, "Insufficient file permissions")
    elif not actor.permissions & {"files.view_all", "files.manage"}:
        # Avoid disclosing that another user's private file exists.
        raise HTTPException(404, "File not found")
