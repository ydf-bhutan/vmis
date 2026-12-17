from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ObjectInfo:
    """Provider-independent object facts; metadata keys are canonical lowercase."""

    size_bytes: int
    content_type: str
    etag: str
    metadata: dict[str, str]
    version_id: str | None = None


@dataclass(frozen=True)
class UploadedPart:
    part_number: int
    etag: str
    size_bytes: int


@dataclass(frozen=True)
class MultipartObject:
    key: str
    upload_id: str


class ObjectStorageBackend(Protocol):
    async def health_check(self, bucket: str) -> None: ...
    async def head_object(self, bucket: str, key: str) -> ObjectInfo: ...
    async def get_object_range(
        self, bucket: str, key: str, size: int, *, etag: str, offset: int = 0
    ) -> bytes: ...
    async def checksum_sha256(
        self, bucket: str, key: str, *, etag: str, max_bytes: int
    ) -> str: ...
    async def generate_presigned_put_url(
        self,
        bucket: str,
        key: str,
        content_type: str,
        metadata: dict[str, str],
        ttl: int,
    ) -> str: ...
    async def generate_presigned_get_url(
        self,
        bucket: str,
        key: str,
        disposition: str,
        ttl: int,
        *,
        version_id: str | None = None,
        response_content_type: str = "application/octet-stream",
    ) -> str: ...
    async def copy_object(
        self, bucket: str, source: str, destination: str, *, etag: str
    ) -> None: ...
    async def put_object(
        self,
        bucket: str,
        key: str,
        body: bytes,
        *,
        content_type: str,
        metadata: dict[str, str],
    ) -> ObjectInfo: ...
    async def delete_object(
        self, bucket: str, key: str, *, version_id: str | None = None
    ) -> None: ...
    async def initiate_multipart_upload(
        self, bucket: str, key: str, content_type: str, metadata: dict[str, str]
    ) -> str: ...
    async def generate_presigned_upload_part_url(
        self, bucket: str, key: str, upload_id: str, part_number: int, ttl: int
    ) -> str: ...
    async def list_multipart_parts(
        self, bucket: str, key: str, upload_id: str
    ) -> list[UploadedPart]: ...
    async def complete_multipart_upload(
        self, bucket: str, key: str, upload_id: str, parts: list[UploadedPart]
    ) -> None: ...
    async def abort_multipart_upload(
        self, bucket: str, key: str, upload_id: str
    ) -> None: ...
    async def list_multipart_uploads(
        self, bucket: str, prefix: str, *, limit: int
    ) -> list[MultipartObject]: ...
    async def close(self) -> None: ...
