from dataclasses import dataclass
from email.message import EmailMessage
from typing import Protocol


@dataclass
class EmailDeliveryError(Exception):
    code: str
    retryable: bool = True


class EmailTransport(Protocol):
    async def send(self, message: EmailMessage) -> None: ...
    async def close(self) -> None: ...
