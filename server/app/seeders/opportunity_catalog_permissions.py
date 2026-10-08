"""RBAC permissions for GNH, SDG, and focus-area catalog management."""


def catalog_permissions(resource: str, title: str) -> dict[str, tuple[str, str]]:
    return {
        f"{resource}.{action}": (f"{label} {title}", f"{description} {title}.")
        for action, label, description in (
            ("read", "View", "Read the catalog of"),
            ("create", "Create", "Add new"),
            ("update", "Edit", "Change names and descriptions of"),
            ("deactivate", "Activate or deactivate", "Change availability of"),
            ("delete", "Delete", "Permanently delete unused"),
        )
    }


OPPORTUNITY_CATALOG_PERMISSIONS = {
    **catalog_permissions("gnh_pillars", "GNH pillars"),
    **catalog_permissions("sdgs", "SDGs"),
    **catalog_permissions("focus_areas", "focus areas"),
}
