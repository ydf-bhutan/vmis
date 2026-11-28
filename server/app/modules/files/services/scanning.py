import asyncio
import struct
from contextlib import suppress
from typing import Protocol

from fastapi import HTTPException

from app.integrations.object_storage.base import ObjectInfo, ObjectStorageBackend
from app.modules.files.constants import ScanStatus
from app.modules.files.models import File


class FileScanner(Protocol):
    async def scan(
        self,
        file: File,
        storage: ObjectStorageBackend,
        object_key: str,
        info: ObjectInfo,
    ) -> ScanStatus: ...


class UnconfiguredScanner:
    async def scan(
        self,
        file: File,
        storage: ObjectStorageBackend,
        object_key: str,
        info: ObjectInfo,
    ) -> ScanStatus:
        # Explicitly not an antivirus implementation. Signature checks do not scan malware.
        return ScanStatus.NOT_CONFIGURED


class ClamAVScanner:
    def __init__(self, host: str, port: int, timeout_seconds: int):
        self.host = host
        self.port = port
        self.timeout_seconds = timeout_seconds

    async def healthy(self) -> bool:
        try:
            async with asyncio.timeout(2):
                reader, writer = await asyncio.open_connection(
                    self.host, self.port, limit=4096
                )
                try:
                    writer.write(b"zPING\0")
                    await writer.drain()
                    return await reader.readuntil(b"\0") == b"PONG\0"
                finally:
                    writer.close()
                    with suppress(OSError):
                        await writer.wait_closed()
        except (OSError, EOFError, asyncio.LimitOverrunError):
            return False

    async def scan(
        self,
        file: File,
        storage: ObjectStorageBackend,
        object_key: str,
        info: ObjectInfo,
    ) -> ScanStatus:
        try:
            async with asyncio.timeout(self.timeout_seconds):
                reader, writer = await asyncio.open_connection(
                    self.host, self.port, limit=4096
                )
                try:
                    writer.write(b"zINSTREAM\0")
                    chunk_size = 1024 * 1024
                    for offset in range(0, info.size_bytes, chunk_size):
                        size = min(chunk_size, info.size_bytes - offset)
                        chunk = await storage.get_object_range(
                            file.bucket, object_key, size, etag=info.etag, offset=offset
                        )
                        if len(chunk) != size:
                            return ScanStatus.ERROR
                        writer.write(struct.pack("!I", size))
                        writer.write(chunk)
                        await writer.drain()
                    writer.write(b"\0" * 4)
                    await writer.drain()
                    response = await reader.readuntil(b"\0")
                finally:
                    writer.close()
                    with suppress(OSError):
                        await writer.wait_closed()
        except (OSError, EOFError, asyncio.LimitOverrunError):
            return ScanStatus.ERROR
        if response == b"stream: OK\0":
            return ScanStatus.CLEAN
        if response.startswith(b"stream: ") and response.endswith(b" FOUND\0"):
            return ScanStatus.INFECTED
        return ScanStatus.ERROR


def require_approved_scan(status: ScanStatus, *, allow_unconfigured: bool) -> None:
    if status == ScanStatus.CLEAN or (
        allow_unconfigured and status == ScanStatus.NOT_CONFIGURED
    ):
        return
    raise HTTPException(
        422 if status == ScanStatus.INFECTED else 503,
        "File scanner did not approve this object",
    )
