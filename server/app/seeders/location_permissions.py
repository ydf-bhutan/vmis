"""Use the existing resource.action convention, including read/read_inactive."""

LOCATION_PERMISSIONS = {
    "locations.read": ("Read locations", "View location master data."),
    "locations.read_inactive": ("Read inactive locations", "View inactive geography."),
    **{
        f"locations.{resource}.{action}": (
            f"{action.title()} {resource}",
            f"{action.title()} location {resource}.",
        )
        for resource in ("countries", "types", "areas")
        for action in ("create", "update", "activate", "deactivate", "delete")
    },
    "locations.parent_rules.manage": (
        "Manage parent rules",
        "Configure country hierarchy rules.",
    ),
    "locations.areas.move": (
        "Move locations",
        "Move a location within its country hierarchy.",
    ),
    "locations.areas.bulk_manage": (
        "Bulk manage locations",
        "Reserved for controlled geography imports.",
    ),
}
