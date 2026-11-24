"""Record the VMIS data that an answer may depend on."""

import uuid
from dataclasses import dataclass, field


@dataclass
class Evidence:
    user_lookup: bool = False
    users: set[uuid.UUID] = field(default_factory=set)
    guides: dict[str, int] = field(default_factory=dict)

    def inherit(self, recorded: dict) -> bool:
        users = self.users | {
            uuid.UUID(user_id) for user_id in recorded.get("users", [])
        }
        if len(users) > 80:
            return False
        self.users = users
        self.user_lookup |= bool(recorded.get("user_lookup"))
        self.guides.update(recorded.get("guides", {}))
        return True

    def snapshot(self) -> dict | None:
        if self.user_lookup or self.users or self.guides:
            return {
                "user_lookup": self.user_lookup,
                "users": sorted(str(user_id) for user_id in self.users),
                "guides": self.guides,
            }
        return None
