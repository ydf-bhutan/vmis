from enum import StrEnum


class FileStatus(StrEnum):
    PENDING_UPLOAD = "PENDING_UPLOAD"
    UPLOADED = "UPLOADED"
    VALIDATING = "VALIDATING"
    READY = "READY"
    REJECTED = "REJECTED"
    FAILED = "FAILED"
    DELETED = "DELETED"


class FileVisibility(StrEnum):
    PRIVATE = "PRIVATE"
    INTERNAL = "INTERNAL"
    PUBLIC = "PUBLIC"


class UploadType(StrEnum):
    SINGLE = "SINGLE"
    MULTIPART = "MULTIPART"


class UploadStatus(StrEnum):
    INITIATED = "INITIATED"
    UPLOADING = "UPLOADING"
    COMPLETED = "COMPLETED"
    ABORTED = "ABORTED"
    EXPIRED = "EXPIRED"
    FAILED = "FAILED"


class ScanStatus(StrEnum):
    NOT_CONFIGURED = "NOT_CONFIGURED"
    PENDING = "PENDING"
    CLEAN = "CLEAN"
    INFECTED = "INFECTED"
    ERROR = "ERROR"


GENERAL_PRIVATE_DOCUMENT = "GENERAL_PRIVATE_DOCUMENT"
GENERAL_PRIVATE_IMAGE = "GENERAL_PRIVATE_IMAGE"


class ImageVariantStatus(StrEnum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    READY = "READY"
    SKIPPED = "SKIPPED"
    FAILED = "FAILED"


# Inline raster images get one background-generated WebP display variant.
# Values are the longest edge in pixels: roughly 2x the largest rendered size.
IMAGE_VARIANT_MAX_DIMENSION = {
    "BADGE_ARTWORK": 640,
    "USER_AVATAR": 512,
    "ORGANIZATION_LOGO": 512,
    "COORDINATOR_PUBLIC_PORTRAIT": 1200,
}
IMAGE_VARIANT_SOURCE_TYPES = frozenset({"image/jpeg", "image/png", "image/webp"})
IMAGE_VARIANT_MIME_TYPE = "image/webp"
