from typing import Protocol

from app.integrations.object_storage.base import ObjectStorageBackend
from app.modules.files.constants import ScanStatus
from app.modules.files.models import File


class FileScanner(Protocol):
    async def scan(
        self, file: File, storage: ObjectStorageBackend, object_key: str
    ) -> ScanStatus: ...


class UnconfiguredScanner:
    async def scan(
        self, file: File, storage: ObjectStorageBackend, object_key: str
    ) -> ScanStatus:
        # Explicitly not an antivirus implementation. Signature checks do not scan malware.
        return ScanStatus.NOT_CONFIGURED
