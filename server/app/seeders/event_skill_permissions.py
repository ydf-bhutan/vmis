"""Permissions shared by the catalog migration and idempotent RBAC seeder."""

EVENT_SKILL_PERMISSIONS = {
    f"{resource}.{action}": (f"{label} {title}", f"{description} {title}.")
    for resource, title in (("event_types", "event types"), ("skills", "skills"))
    for action, label, description in (
        ("read", "View", "Read the catalog of"),
        ("create", "Create", "Add new"),
        ("update", "Edit", "Change names and descriptions of"),
        ("deactivate", "Activate or deactivate", "Change availability of"),
        ("delete", "Delete", "Permanently delete unused"),
    )
}
