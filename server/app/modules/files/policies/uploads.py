from dataclasses import dataclass

from fastapi import HTTPException

from app.core.config import Settings
from app.modules.files.constants import GENERAL_PRIVATE_DOCUMENT, GENERAL_PRIVATE_IMAGE

BADGE_ARTWORK_EXTENSIONS = {
    "image/png": frozenset({"png"}),
    "image/svg+xml": frozenset({"svg"}),
    "image/webp": frozenset({"webp"}),
}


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
                frozenset(BADGE_ARTWORK_EXTENSIONS),
                BADGE_ARTWORK_EXTENSIONS,
                download_disposition="inline",
            ),
            "ORGANIZATION_LOGO": UploadPolicy(
                "ORGANIZATION_LOGO",
                min(
                    2 * 1024**2,
                    settings.file_image_max_size_bytes,
                    settings.file_max_upload_size_bytes,
                ),
                images,
                extensions,
                allow_multipart=False,
                download_disposition="inline",
            ),
            "COORDINATOR_PUBLIC_PORTRAIT": UploadPolicy(
                "COORDINATOR_PUBLIC_PORTRAIT",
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
        self._policies["ORGANIZATION_REGISTRATION_CERTIFICATE"] = UploadPolicy(
            "ORGANIZATION_REGISTRATION_CERTIFICATE",
            min(10 * 1024**2, settings.file_max_upload_size_bytes),
            frozenset({"application/pdf"}),
            {"application/pdf": frozenset({"pdf"})},
        )
        self._policies["PORTFOLIO_EVIDENCE"] = UploadPolicy(
            "PORTFOLIO_EVIDENCE",
            min(10 * 1024**2, settings.file_max_upload_size_bytes),
            frozenset({"application/pdf"}),
            {"application/pdf": frozenset({"pdf"})},
        )
        self._policies["PROGRAMME_REPORT_PDF"] = UploadPolicy(
            "PROGRAMME_REPORT_PDF",
            min(10 * 1024**2, settings.file_max_upload_size_bytes),
            frozenset({"application/pdf"}),
            {"application/pdf": frozenset({"pdf"})},
        )
        self._policies["RESOURCE_ATTACHMENT"] = UploadPolicy(
            "RESOURCE_ATTACHMENT",
            min(10 * 1024**2, settings.file_max_upload_size_bytes),
            frozenset(
                {
                    "application/pdf",
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                }
            ),
            {
                "application/pdf": frozenset({"pdf"}),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document": frozenset(
                    {"docx"}
                ),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": frozenset(
                    {"xlsx"}
                ),
                "application/vnd.openxmlformats-officedocument.presentationml.presentation": frozenset(
                    {"pptx"}
                ),
            },
        )
        word = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        self._policies["KNOWLEDGE_DOCUMENT"] = UploadPolicy(
            "KNOWLEDGE_DOCUMENT",
            min(20 * 1024**2, settings.file_max_upload_size_bytes),
            frozenset({"application/pdf", "text/markdown", word}),
            {
                "application/pdf": frozenset({"pdf"}),
                "text/markdown": frozenset({"md", "markdown", "txt"}),
                word: frozenset({"docx"}),
            },
            allow_multipart=False,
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
