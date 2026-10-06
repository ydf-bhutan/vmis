import json
import logging
from datetime import UTC, datetime


class EmailLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        data = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "event": record.msg,
        }
        for name in ["job_id", "status", "error_code"]:
            if hasattr(record, name):
                data[name] = getattr(record, name)
        return json.dumps(data)


def configure_email_logging() -> None:
    logger = logging.getLogger("vmis.email")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(EmailLogFormatter())
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
