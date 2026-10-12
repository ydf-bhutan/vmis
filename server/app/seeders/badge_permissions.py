BADGE_PERMISSIONS = {
    f"badge_rules.{action}": (
        f"{label} badge and milestone rules",
        f"{description} recognition rule definitions.",
    )
    for action, label, description in (
        ("read", "View", "Read"),
        ("create", "Create", "Create"),
        ("update", "Edit", "Edit"),
        ("deactivate", "Activate or deactivate", "Change availability of"),
        ("delete", "Delete", "Delete unused"),
    )
}
