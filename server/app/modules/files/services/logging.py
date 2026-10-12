"""Safe JSON events for external log collection; not a database audit ledger."""

import json
import logging
from datetime import UTC, datetime

FIELDS = (
    "operation",
    "file_id",
    "actor_id",
    "upload_session_id",
    "upload_type",
    "scan_status",
)


class FileEventFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        result = {
            "timestamp": datetime.now(UTC).isoformat(),
            "event": "file_event",
            "level": record.levelname,
        }
        for field in FIELDS:
            if hasattr(record, field):
                result[field] = getattr(record, field)
        return json.dumps(result)


def configure_file_logging() -> None:
    logger = logging.getLogger("vmis.files")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(FileEventFormatter())
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    # These libraries can include signed URLs or Authorization in debug/INFO logs.
    for name in ("boto3", "botocore", "urllib3", "httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)
