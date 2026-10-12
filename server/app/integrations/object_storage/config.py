from functools import lru_cache

from app.core.config import get_settings
from app.integrations.object_storage.exceptions import ObjectStorageUnavailable
from app.integrations.object_storage.s3 import S3ObjectStorageBackend


@lru_cache
def get_object_storage() -> S3ObjectStorageBackend:
    settings = get_settings()
    if not settings.storage_enabled:
        raise ObjectStorageUnavailable("Object storage is not configured")
    return S3ObjectStorageBackend(settings)
