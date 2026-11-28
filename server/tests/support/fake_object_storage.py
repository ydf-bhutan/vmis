"""Storage Protocol test double; no provider SDK monkeypatching in domain tests."""

import hashlib
import uuid
from dataclasses import dataclass

from app.integrations.object_storage.base import (
    MultipartObject,
    ObjectInfo,
    UploadedPart,
)
from app.integrations.object_storage.exceptions import (
    ObjectChanged,
    ObjectNotFound,
    ObjectStorageUnavailable,
)


@dataclass
class Stored:
    body: bytes
    content_type: str
    metadata: dict[str, str]

    @property
    def etag(self):
        return '"' + hashlib.md5(self.body, usedforsecurity=False).hexdigest() + '"'


class FakeObjectStorage:
    def __init__(self):
        self.objects: dict[tuple[str, str], Stored] = {}
        self.multipart: dict[str, tuple[str, str, str, dict[str, str]]] = {}
        self.parts: dict[str, dict[int, bytes]] = {}
        self.available = True
        self.fail_delete = False
        self.fail_copy = False
        self.copy_count = 0

    async def health_check(self, bucket):
        if not self.available:
            raise ObjectStorageUnavailable("Object storage is unavailable")

    def put(self, bucket, key, body, content_type, metadata):
        self.objects[(bucket, key)] = Stored(body, content_type, metadata)

    async def head_object(self, bucket, key):
        await self.health_check(bucket)
        try:
            value = self.objects[(bucket, key)]
        except KeyError:
            raise ObjectNotFound("Object not found") from None
        return ObjectInfo(
            len(value.body), value.content_type, value.etag, value.metadata
        )

    async def get_object_range(self, bucket, key, size, *, etag, offset=0):
        info = await self.head_object(bucket, key)
        if info.etag != etag:
            raise ObjectChanged("Object changed")
        return self.objects[(bucket, key)].body[offset : offset + size]

    async def checksum_sha256(self, bucket, key, *, etag, max_bytes):
        content = await self.get_object_range(bucket, key, max_bytes + 1, etag=etag)
        if len(content) > max_bytes:
            raise ObjectChanged("Checksum limit exceeded")
        return hashlib.sha256(content).hexdigest()

    async def generate_presigned_put_url(
        self, bucket, key, content_type, metadata, ttl
    ):
        await self.health_check(bucket)
        return (
            f"https://storage.test/{bucket}/{key}?X-Amz-Signature=test-secret-signature"
        )

    async def generate_presigned_get_url(
        self,
        bucket,
        key,
        disposition,
        ttl,
        *,
        version_id=None,
        response_content_type="application/octet-stream",
    ):
        await self.health_check(bucket)
        return (
            f"https://storage.test/{bucket}/{key}?X-Amz-Signature=test-secret-signature"
        )

    async def copy_object(self, bucket, source, destination, *, etag):
        if self.fail_copy:
            raise ObjectStorageUnavailable("Copy failed")
        info = await self.head_object(bucket, source)
        if info.etag != etag:
            raise ObjectChanged("Object changed")
        value = self.objects[(bucket, source)]
        self.put(
            bucket, destination, value.body, value.content_type, value.metadata.copy()
        )
        self.copy_count += 1

    async def delete_object(self, bucket, key, *, version_id=None):
        await self.health_check(bucket)
        if self.fail_delete:
            raise ObjectStorageUnavailable("Delete failed")
        self.objects.pop((bucket, key), None)

    async def initiate_multipart_upload(self, bucket, key, content_type, metadata):
        await self.health_check(bucket)
        upload_id = str(uuid.uuid4())
        self.multipart[upload_id] = bucket, key, content_type, metadata.copy()
        self.parts[upload_id] = {}
        return upload_id

    async def generate_presigned_upload_part_url(
        self, bucket, key, upload_id, part_number, ttl
    ):
        return f"https://storage.test/{bucket}/{key}?uploadId={upload_id}&partNumber={part_number}&X-Amz-Signature=test-secret-signature"

    async def list_multipart_parts(self, bucket, key, upload_id):
        if upload_id not in self.parts:
            raise ObjectNotFound("Multipart not found")
        return [
            UploadedPart(number, Stored(body, "", {}).etag, len(body))
            for number, body in sorted(self.parts[upload_id].items())
        ]

    async def complete_multipart_upload(self, bucket, key, upload_id, parts):
        _, _, mime, metadata = self.multipart[upload_id]
        body = b"".join(self.parts[upload_id][p.part_number] for p in parts)
        self.put(bucket, key, body, mime, metadata)
        del self.multipart[upload_id]
        del self.parts[upload_id]

    async def abort_multipart_upload(self, bucket, key, upload_id):
        await self.health_check(bucket)
        self.multipart.pop(upload_id, None)
        self.parts.pop(upload_id, None)

    async def list_multipart_uploads(self, bucket, prefix, *, limit):
        return [
            MultipartObject(key, uid)
            for uid, (b, key, _, _) in self.multipart.items()
            if bucket == b and key.startswith(prefix)
        ][:limit]

    async def close(self):
        pass
