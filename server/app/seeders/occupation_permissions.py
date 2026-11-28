"""Occupation catalog management permissions for the idempotent RBAC seeder."""

OCCUPATION_PERMISSIONS = {
    f"occupations.{action}": (f"{label} occupations", f"{description} occupations.")
    for action, label, description in (
        ("read", "View", "Read the catalog of"),
        ("create", "Create", "Add new"),
        ("update", "Edit", "Change names and descriptions of"),
        ("deactivate", "Activate or deactivate", "Change availability of"),
        ("delete", "Delete", "Permanently delete unused"),
    )
}
