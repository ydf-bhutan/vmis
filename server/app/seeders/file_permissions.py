FILE_PERMISSIONS = {
    "files.upload": (
        "Upload files",
        "Create and complete own private upload sessions.",
    ),
    "files.view_own": (
        "View own files",
        "Read metadata and download own private files.",
    ),
    "files.delete_own": (
        "Delete own temporary files",
        "Soft delete own unattached temporary files.",
    ),
    "files.view_all": (
        "View all files",
        "Access any user's private files with an audit event.",
    ),
    "files.manage": (
        "Manage files",
        "Manage upload sessions, purge deleted files and inspect storage health.",
    ),
}

OWN_FILE_PERMISSIONS = {"files.upload", "files.view_own", "files.delete_own"}
