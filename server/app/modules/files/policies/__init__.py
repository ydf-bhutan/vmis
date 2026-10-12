"""Server-controlled upload policies; clients cannot supply their own policy."""

from dataclasses import dataclass

from fastapi import HTTPException

from app.core.config import Settings
from app.modules.files.constants import GENERAL_PRIVATE_DOCUMENT, GENERAL_PRIVATE_IMAGE


@dataclass(frozen=True)
class UploadPolicy:
    purpose: str
    max_size_bytes: int
    allowed_mime_types: frozenset[str]
    extensions: dict[str, frozenset[str]]
    allow_multipart: bool = True
    download_disposition: str = "attachment"


class UploadPolicyRegistry:
    def __init__(self, settings: Settings):
        images = frozenset({"image/jpeg", "image/png"})
        extensions = {
            "image/jpeg": frozenset({"jpg", "jpeg"}),
            "image/png": frozenset({"png"}),
            "application/pdf": frozenset({"pdf"}),
        }
        self._policies = {
            "BADGE_ARTWORK": UploadPolicy(
                "BADGE_ARTWORK",
                min(10 * 1024**2, settings.file_max_upload_size_bytes),
                frozenset({"image/png", "image/svg+xml"}),
                {"image/png": frozenset({"png"}), "image/svg+xml": frozenset({"svg"})},
                download_disposition="inline",
            ),
            "USER_AVATAR": UploadPolicy(
                "USER_AVATAR",
                min(
                    5 * 1024**2,
                    settings.file_image_max_size_bytes,
                    settings.file_max_upload_size_bytes,
                ),
                images,
                extensions,
                allow_multipart=False,
                download_disposition="inline",
            ),
            GENERAL_PRIVATE_DOCUMENT: UploadPolicy(
                GENERAL_PRIVATE_DOCUMENT,
                min(
                    settings.file_document_max_size_bytes,
                    settings.file_max_upload_size_bytes,
                ),
                images | {"application/pdf"},
                extensions,
            ),
            GENERAL_PRIVATE_IMAGE: UploadPolicy(
                GENERAL_PRIVATE_IMAGE,
                min(
                    settings.file_image_max_size_bytes,
                    settings.file_max_upload_size_bytes,
                ),
                images,
                extensions,
                allow_multipart=False,
            ),
        }
        for purpose in (
            "ANNOUNCEMENT_ATTACHMENT",
            "GUARDIAN_CONSENT",
            "ORGANIZATION_DOCUMENT",
            "COORDINATOR_DOCUMENT",
        ):
            self._policies[purpose] = UploadPolicy(
                purpose,
                min(10 * 1024**2, settings.file_max_upload_size_bytes),
                images | {"application/pdf"},
                extensions,
            )
        media_extensions = {
            "application/pdf": extensions["application/pdf"],
            "audio/mpeg": frozenset({"mp3"}),
            "audio/mp4": frozenset({"m4a"}),
            "audio/ogg": frozenset({"ogg"}),
            "video/mp4": frozenset({"mp4"}),
            "video/quicktime": frozenset({"mov"}),
            "video/webm": frozenset({"webm"}),
        }
        self._policies["RESOURCE_ATTACHMENT"] = UploadPolicy(
            "RESOURCE_ATTACHMENT",
            min(10 * 1024**2, settings.file_max_upload_size_bytes),
            frozenset(media_extensions),
            media_extensions,
        )

    def register(self, policy: UploadPolicy) -> None:
        """Internal startup extension point; not exposed to clients."""
        if policy.purpose in self._policies:
            raise ValueError("Upload policy already registered")
        self._policies[policy.purpose] = policy

    def get(self, purpose: str) -> UploadPolicy:
        try:
            return self._policies[purpose]
        except KeyError:
            raise HTTPException(422, "Unsupported file purpose") from None
