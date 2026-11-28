import asyncio
import struct
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from app.integrations.object_storage.base import ObjectInfo
from app.modules.files.constants import ScanStatus
from app.modules.files.services.scanning import ClamAVScanner


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        (b"stream: OK\0", ScanStatus.CLEAN),
        (b"stream: Test FOUND\0", ScanStatus.INFECTED),
        (b"INSTREAM size limit exceeded. ERROR\0", ScanStatus.ERROR),
    ],
)
async def test_scanner_streams_etag_bound_chunks_and_interprets_verdict(
    monkeypatch, reply, expected
):
    writer = Mock(drain=AsyncMock(), wait_closed=AsyncMock())
    reader = Mock(readuntil=AsyncMock(return_value=reply))
    monkeypatch.setattr(
        asyncio, "open_connection", AsyncMock(return_value=(reader, writer))
    )
    chunk_size = 1024 * 1024
    storage = Mock(get_object_range=AsyncMock(side_effect=[b"a" * chunk_size, b"b"]))
    info = ObjectInfo(chunk_size + 1, "application/pdf", "etag", {})

    result = await ClamAVScanner("scanner", 3310, 5).scan(
        SimpleNamespace(bucket="private"), storage, "verified-object", info
    )

    assert result == expected
    assert [call.kwargs for call in storage.get_object_range.await_args_list] == [
        {"etag": "etag", "offset": 0},
        {"etag": "etag", "offset": chunk_size},
    ]
    writes = [call.args[0] for call in writer.write.call_args_list]
    assert writes[:2] == [b"zINSTREAM\0", struct.pack("!I", chunk_size)]
    assert writes[-3:] == [struct.pack("!I", 1), b"b", b"\0" * 4]
    writer.wait_closed.assert_awaited_once()


@pytest.mark.asyncio
async def test_unavailable_scanner_returns_error(monkeypatch):
    monkeypatch.setattr(asyncio, "open_connection", AsyncMock(side_effect=OSError))
    scanner = ClamAVScanner("scanner", 3310, 5)
    info = ObjectInfo(1, "application/pdf", "etag", {})
    assert await scanner.scan(Mock(), Mock(), "object", info) == ScanStatus.ERROR
