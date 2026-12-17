"""S3 protocol adapter. All SDK I/O, including presigning, runs in worker threads."""

import hashlib
import logging
from functools import partial
from typing import Any

import anyio
import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import Settings
from app.integrations.object_storage.base import (
    MultipartObject,
    ObjectInfo,
    UploadedPart,
)
from app.integrations.object_storage.exceptions import (
    MultipartUploadFailed,
    ObjectChanged,
    ObjectDeleteFailed,
    ObjectNotFound,
    ObjectStorageError,
    ObjectStorageUnavailable,
    PresignFailed,
)

logger = logging.getLogger(__name__)


class S3ObjectStorageBackend:
    def __init__(
        self,
        settings: Settings,
        *,
        internal_client: Any = None,
        public_client: Any = None,
    ):
        self.settings = settings
        config = Config(
            signature_version="s3v4",
            connect_timeout=settings.s3_connect_timeout_seconds,
            read_timeout=settings.s3_read_timeout_seconds,
            max_pool_connections=settings.s3_max_pool_connections,
            retries={
                "total_max_attempts": settings.s3_retry_max_attempts,
                "mode": "standard",
            },
            s3={"addressing_style": settings.s3_addressing_style},
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        )
        kwargs: dict[str, Any] = {
            "region_name": settings.s3_region,
            "config": config,
            "aws_access_key_id": settings.s3_access_key_id.get_secret_value()
            if settings.s3_access_key_id
            else "",
            "aws_secret_access_key": settings.s3_secret_access_key.get_secret_value()
            if settings.s3_secret_access_key
            else "",
        }
        self.internal = internal_client or boto3.client(
            "s3", endpoint_url=settings.s3_internal_endpoint_url, **kwargs
        )
        self.public = public_client or boto3.client(
            "s3", endpoint_url=settings.s3_public_endpoint_url, **kwargs
        )
        self.limiter = anyio.CapacityLimiter(settings.s3_max_pool_connections)

    async def _call(self, operation: str, fn: Any, **kwargs: Any) -> Any:
        try:
            return await anyio.to_thread.run_sync(
                partial(fn, **kwargs), limiter=self.limiter
            )
        except ClientError as exc:
            code = str(exc.response.get("Error", {}).get("Code", ""))
            logger.warning(
                "storage_operation_failed",
                extra={"operation": operation, "provider_code": code},
            )
            if (
                code in {"NoSuchKey", "NotFound", "404", "NoSuchUpload"}
                and operation != "health"
            ):
                raise ObjectNotFound(
                    "Storage object or multipart upload does not exist"
                ) from None
            if code in {"PreconditionFailed", "412", "ConditionalRequestConflict"}:
                raise ObjectChanged(
                    "Object changed during verification; upload again"
                ) from None
            if code in {"InvalidPart", "InvalidPartOrder", "EntityTooSmall"}:
                raise MultipartUploadFailed(
                    "Multipart parts are incomplete or invalid"
                ) from None
            raise ObjectStorageUnavailable("Object storage operation failed") from None
        except (BotoCoreError, OSError, ValueError):
            logger.warning("storage_operation_failed", extra={"operation": operation})
            raise ObjectStorageUnavailable("Object storage is unavailable") from None

    def _encryption(self) -> dict[str, str]:
        return (
            {"ServerSideEncryption": self.settings.s3_server_side_encryption}
            if self.settings.s3_server_side_encryption
            else {}
        )

    async def health_check(self, bucket: str) -> None:
        await self._call("health", self.internal.head_bucket, Bucket=bucket)

    async def create_development_bucket(self, bucket: str) -> None:
        if (
            not self.settings.storage_auto_create_buckets
            or self.settings.app_env != "development"
        ):
            raise ObjectStorageUnavailable("Automatic bucket creation is disabled")
        location = (
            {}
            if self.settings.s3_region == "us-east-1"
            else {
                "CreateBucketConfiguration": {
                    "LocationConstraint": self.settings.s3_region
                }
            }
        )
        await self._call(
            "create_bucket", self.internal.create_bucket, Bucket=bucket, **location
        )

    async def head_object(self, bucket: str, key: str) -> ObjectInfo:
        r = await self._call("head", self.internal.head_object, Bucket=bucket, Key=key)
        # Metadata comes from case-insensitive x-amz-meta-* HTTP headers. RustFS
        # may title-case their names; the domain contract uses lowercase keys.
        metadata: dict[str, str] = {}
        for name, value in r.get("Metadata", {}).items():
            canonical = name.lower()
            if canonical in metadata:
                raise ObjectChanged("Storage returned ambiguous object metadata")
            metadata[canonical] = value
        return ObjectInfo(
            r["ContentLength"],
            r.get("ContentType", "application/octet-stream"),
            r["ETag"],
            metadata,
            r.get("VersionId"),
        )

    async def get_object_range(
        self, bucket: str, key: str, size: int, *, etag: str, offset: int = 0
    ) -> bytes:
        def read() -> bytes:
            result = self.internal.get_object(
                Bucket=bucket,
                Key=key,
                Range=f"bytes={offset}-{offset + size - 1}",
                IfMatch=etag,
            )
            body = result["Body"]
            try:
                return body.read(size)
            finally:
                body.close()

        return await self._call("range", read)

    async def checksum_sha256(
        self, bucket: str, key: str, *, etag: str, max_bytes: int
    ) -> str:
        def read() -> str:
            result = self.internal.get_object(Bucket=bucket, Key=key, IfMatch=etag)
            body = result["Body"]
            try:
                count = 0
                checksum = hashlib.sha256()
                while chunk := body.read(64 * 1024):
                    count += len(chunk)
                    if count > max_bytes:
                        raise ObjectChanged(
                            "Object exceeds checksum verification limit"
                        )
                    checksum.update(chunk)
                return checksum.hexdigest()
            finally:
                body.close()

        return await self._call("checksum", read)

    async def _presign(
        self, method: str, parameters: dict[str, Any], ttl: int, http_method: str
    ) -> str:
        try:
            return await self._call(
                "presign",
                self.public.generate_presigned_url,
                ClientMethod=method,
                Params=parameters,
                ExpiresIn=ttl,
                HttpMethod=http_method,
            )
        except ObjectStorageError:
            raise PresignFailed("Unable to generate a storage URL") from None

    async def generate_presigned_put_url(
        self,
        bucket: str,
        key: str,
        content_type: str,
        metadata: dict[str, str],
        ttl: int,
    ) -> str:
        return await self._presign(
            "put_object",
            dict(
                Bucket=bucket,
                Key=key,
                ContentType=content_type,
                Metadata=metadata,
                **self._encryption(),
            ),
            ttl,
            "PUT",
        )

    async def generate_presigned_get_url(
        self,
        bucket: str,
        key: str,
        disposition: str,
        ttl: int,
        *,
        version_id: str | None = None,
        response_content_type: str = "application/octet-stream",
    ) -> str:
        if response_content_type not in {
            "application/octet-stream",
            "application/pdf",
            "image/jpeg",
            "image/png",
            "image/svg+xml",
            "image/webp",
        }:
            raise ValueError("Unsupported download response type")
        params: dict[str, Any] = {
            "Bucket": bucket,
            "Key": key,
            "ResponseContentDisposition": disposition,
            "ResponseContentType": response_content_type,
        }
        if version_id:
            params["VersionId"] = version_id
        return await self._presign("get_object", params, ttl, "GET")

    async def copy_object(
        self, bucket: str, source: str, destination: str, *, etag: str
    ) -> None:
        await self._call(
            "copy",
            self.internal.copy_object,
            Bucket=bucket,
            Key=destination,
            CopySource={"Bucket": bucket, "Key": source},
            CopySourceIfMatch=etag,
            MetadataDirective="COPY",
            **self._encryption(),
        )

    async def put_object(
        self,
        bucket: str,
        key: str,
        body: bytes,
        *,
        content_type: str,
        metadata: dict[str, str],
    ) -> ObjectInfo:
        """Server-generated objects only (e.g. image variants); never client bytes."""
        r = await self._call(
            "put",
            self.internal.put_object,
            Bucket=bucket,
            Key=key,
            Body=body,
            ContentType=content_type,
            ContentLength=len(body),
            Metadata=metadata,
            **self._encryption(),
        )
        return ObjectInfo(
            len(body),
            content_type,
            r["ETag"],
            {name.lower(): value for name, value in metadata.items()},
            r.get("VersionId"),
        )

    async def delete_object(
        self, bucket: str, key: str, *, version_id: str | None = None
    ) -> None:
        params: dict[str, Any] = {"Bucket": bucket, "Key": key}
        if version_id:
            params["VersionId"] = version_id
        try:
            await self._call("delete", self.internal.delete_object, **params)
        except ObjectNotFound:
            return
        except ObjectStorageError:
            raise ObjectDeleteFailed(
                "Unable to remove storage object; retry cleanup"
            ) from None

    async def initiate_multipart_upload(
        self, bucket: str, key: str, content_type: str, metadata: dict[str, str]
    ) -> str:
        r = await self._call(
            "multipart_create",
            self.internal.create_multipart_upload,
            Bucket=bucket,
            Key=key,
            ContentType=content_type,
            Metadata=metadata,
            **self._encryption(),
        )
        return str(r["UploadId"])

    async def generate_presigned_upload_part_url(
        self, bucket: str, key: str, upload_id: str, part_number: int, ttl: int
    ) -> str:
        return await self._presign(
            "upload_part",
            {
                "Bucket": bucket,
                "Key": key,
                "UploadId": upload_id,
                "PartNumber": part_number,
            },
            ttl,
            "PUT",
        )

    async def list_multipart_parts(
        self, bucket: str, key: str, upload_id: str
    ) -> list[UploadedPart]:
        parts: list[UploadedPart] = []
        marker = 0
        while True:
            result = await self._call(
                "multipart_parts",
                self.internal.list_parts,
                Bucket=bucket,
                Key=key,
                UploadId=upload_id,
                PartNumberMarker=marker,
                MaxParts=1000,
            )
            parts.extend(
                UploadedPart(p["PartNumber"], p["ETag"], p["Size"])
                for p in result.get("Parts", [])
            )
            if len(parts) > self.settings.multipart_max_parts:
                raise MultipartUploadFailed("Too many uploaded parts")
            if not result.get("IsTruncated"):
                return parts
            next_marker = int(result["NextPartNumberMarker"])
            if next_marker <= marker:
                raise MultipartUploadFailed("Invalid multipart listing response")
            marker = next_marker

    async def complete_multipart_upload(
        self, bucket: str, key: str, upload_id: str, parts: list[UploadedPart]
    ) -> None:
        await self._call(
            "multipart_complete",
            self.internal.complete_multipart_upload,
            Bucket=bucket,
            Key=key,
            UploadId=upload_id,
            MultipartUpload={
                "Parts": [{"PartNumber": p.part_number, "ETag": p.etag} for p in parts]
            },
        )

    async def abort_multipart_upload(
        self, bucket: str, key: str, upload_id: str
    ) -> None:
        try:
            await self._call(
                "multipart_abort",
                self.internal.abort_multipart_upload,
                Bucket=bucket,
                Key=key,
                UploadId=upload_id,
            )
        except ObjectNotFound:
            return

    async def list_multipart_uploads(
        self, bucket: str, prefix: str, *, limit: int
    ) -> list[MultipartObject]:
        r = await self._call(
            "multipart_list",
            self.internal.list_multipart_uploads,
            Bucket=bucket,
            Prefix=prefix,
            MaxUploads=min(limit, 1000),
        )
        return [MultipartObject(p["Key"], p["UploadId"]) for p in r.get("Uploads", [])]

    async def close(self) -> None:
        await anyio.to_thread.run_sync(self.internal.close)
        await anyio.to_thread.run_sync(self.public.close)
