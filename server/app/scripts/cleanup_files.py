import argparse
import asyncio
import json
import sys
from dataclasses import asdict

from app.core.config import get_settings
from app.db.session import get_session_factory
from app.integrations.object_storage import get_object_storage
from app.integrations.object_storage.exceptions import ObjectStorageError
from app.modules.files.services.cleanup import FileCleanupService
from app.modules.files.services.logging import configure_file_logging


async def cleanup(limit: int) -> None:
    storage = get_object_storage()
    try:
        async with get_session_factory()() as db:
            summary = await FileCleanupService(db, get_settings(), storage).run(
                limit=limit
            )
        print(json.dumps(asdict(summary)))
        if summary.failed:
            raise SystemExit(1)
    finally:
        await storage.close()


def main() -> None:
    configure_file_logging()
    parser = argparse.ArgumentParser(
        description="Clean bounded expired uploads and deleted files; never hard-delete DB records"
    )
    parser.add_argument("--limit", type=int, default=100)
    args = parser.parse_args()
    if not 1 <= args.limit <= 1000:
        parser.error("limit must be 1..1000")
    try:
        asyncio.run(cleanup(args.limit))
    except ObjectStorageError:
        print(
            json.dumps(
                {
                    "error": "Object storage is unavailable or unconfigured; cleanup can be retried"
                }
            ),
            file=sys.stderr,
        )
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
