from typing import Literal

Recipient = Literal["VOLUNTEER", "COORDINATOR", "BOTH"]
Measurement = Literal[
    "VERIFIED_VOLUNTEER_HOURS", "COORDINATOR_SERVICE_YEARS", "VERIFIED_ACHIEVEMENT"
]
AwardMethod = Literal["AUTOMATIC", "MANUAL"]
